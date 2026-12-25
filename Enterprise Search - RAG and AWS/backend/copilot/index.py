"""Synchronize stable chunks in the vector store. Readers see a completed sync."""

import hashlib
import json
from collections import defaultdict

import time
from . import vectors, rerank as scoring
from filelock import FileLock
from langchain_text_splitters import RecursiveCharacterTextSplitter
from rank_bm25 import BM25Okapi

from . import config as c
from .cloud import step
from .models import embeddings, tokens


def chunks(docs):
    splitter = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=180)
    for doc in docs:
        meta = {
            k: doc[k] or ""
            for k in (
                "doc_id",
                "title",
                "source",
                "project",
                "timestamp",
                "source_url",
                "record_url",
            )
        }
        for ordinal, passage in enumerate(splitter.split_text(doc["text"])):
            body = doc["title"] + "\n" + passage
            digest = hashlib.sha256(body.encode()).hexdigest()[:12]
            yield dict(id=f"{doc['doc_id']}.{ordinal}.{digest}", text=body, **meta)


def lock():
    c.INDEX.mkdir(parents=True, exist_ok=True)
    return FileLock(str(c.INDEX / "sync.lock"), timeout=180)


def ingest():
    with lock():
        docs = c.documents()
        rows = list(chunks(docs))
        if not rows:
            raise ValueError("Import a nonempty benchmark subset first.")
        previous = vectors.existing()
        wanted = {row["id"] for row in rows}
        dirty = c.INDEX / "sync.pending"
        dirty.touch()
        missing = [r for r in rows if r["id"] not in previous]

        new = {}
        if missing:
            model = embeddings()
            for offset in range(0, len(missing), 32):
                batch = missing[offset : offset + 32]
                new.update(
                    zip(
                        [r["id"] for r in batch],
                        model.embed_documents([r["text"] for r in batch]),
                        strict=True,
                    )
                )
        obsolete = sorted(previous - wanted)
        vectors.sync(rows, new, obsolete)
        bm25 = BM25Okapi([tokens(row["text"]) for row in rows])
        postings = {
            r["id"]: dict(tf=tf, length=length)
            for r, tf, length in zip(rows, bm25.doc_freqs, bm25.doc_len)
        }
        c.atomic_text(
            c.INDEX / "bm25.json",
            json.dumps(
                dict(
                    postings=postings,
                    idf=bm25.idf,
                    average_length=bm25.avgdl,
                    k1=bm25.k1,
                    b=bm25.b,
                )
            ),
        )
        c.atomic_text(c.INDEX / "chunks.json", json.dumps(rows, ensure_ascii=False))
        dirty.unlink()
        return dict(
            documents=len(docs),
            chunks=len(rows),
            embedded=len(missing),
            removed=len(obsolete),
        )


def snapshot():
    if (
        (c.INDEX / "sync.pending").exists()
        or not (c.INDEX / "bm25.json").is_file()
        or not (c.INDEX / "chunks.json").is_file()
    ):
        raise RuntimeError(
            "Run python -m copilot.index to finish indexing this provider."
        )
    return c.read_json(c.INDEX / "chunks.json")


def retrieve(
    question,
    strategy,
    top_k,
    source=None,
    project=None,
    rerank=False,
    timings=None,
    ranker="minilm",
    usage=None,
    request_id=None,
    checks=None,
):
    with lock():
        rows = [
            r
            for r in snapshot()
            if (not source or r["source"] == source)
            and (not project or r["project"] == project)
        ]
        by_id = {r["id"]: r for r in rows}
        pool = min(len(rows), max(20, 4 * top_k))
        candidates = {"vector": [], "keyword": []}
        if not pool:
            return [], candidates, []
        step(request_id, "embedding", f"Embedding question with {c.EMBED_ID}")
        embedding = embeddings().embed_query(question)
        step(
            request_id,
            "cosine",
            f"{vectors.STORE}: cosine search over {len(rows)} eligible chunks, limit {pool}",
        )
        vector = candidates["vector"] = vectors.nearest(
            embedding, by_id, pool, source, project
        )
        step(
            request_id, "vector_results", f"Cosine search returned {len(vector)} chunks"
        )

        def select(items):
            if rerank:
                model = "MiniLM" if ranker == "minilm" else "Mistral 5 Nano"
                step(
                    request_id,
                    "rerank",
                    f"Sending {len(items[:pool])} candidates to {model} for re-ranking",
                )
                start = time.perf_counter()
                if ranker == "mistral":
                    if checks:
                        checks.context([by_id[item["id"]] for item in items[:pool]])
                    items = scoring.listwise(
                        question,
                        items[:pool],
                        by_id,
                        usage if usage is not None else {},
                        top_k,
                    )
                else:
                    items = scoring.rank(question, items[:pool], by_id)
                candidates["reranked"] = items
                step(
                    request_id,
                    "ranked",
                    f"{model} finished. New #1 was originally #{items[0]['before']}"
                    if items and "before" in items[0]
                    else f"{model} finished",
                )
                if timings is not None:
                    timings["rerank"] = round((time.perf_counter() - start) * 1000, 2)
            final = [r["id"] for r in items[:top_k]]
            return [by_id[i] for i in final], candidates, final

        if strategy == "semantic":
            return select(vector)
        bm25 = c.read_json(c.INDEX / "bm25.json")
        terms = tokens(question)
        keyword = []
        for chunk_id in by_id:
            posting = bm25["postings"][chunk_id]
            tf = posting["tf"]
            matching = [term for term in terms if term in tf]
            if matching:
                k1, b = bm25["k1"], bm25["b"]
                norm = k1 * (1 - b + b * posting["length"] / bm25["average_length"])
                score = sum(
                    bm25["idf"][term] * tf[term] * (k1 + 1) / (tf[term] + norm)
                    for term in matching
                )
                keyword.append(dict(id=chunk_id, score=score))
        keyword = candidates["keyword"] = sorted(
            keyword, key=lambda item: (-item["score"], item["id"])
        )[:pool]
        fused = defaultdict(float)
        for ranking in (vector, keyword):
            for rank, item in enumerate(ranking, start=1):
                fused[item["id"]] += 1 / (60 + rank)
        candidates["fused"] = [
            dict(id=i, score=fused[i])
            for i in sorted(fused, key=lambda i: (-fused[i], i))
        ]
        step(
            request_id,
            "fusion",
            f"BM25 found {len(keyword)} chunks. Hybrid rank fusion produced {len(fused)} unique candidates",
        )
        return select(candidates["fused"])


if __name__ == "__main__":
    print(json.dumps(ingest(), indent=2))
