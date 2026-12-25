"""Exercise the configured provider through the FastAPI entry points."""

from fastapi.testclient import TestClient

from . import config as c
from .api import app
from .index import ingest, snapshot
from .lesson import OPENING, OPENING_QUESTION, controlled_evidence
from .pipeline import Query, run, validate_answer


def check():
    first, again = ingest(), ingest()
    assert (first["documents"], first["chunks"]) == (
        again["documents"],
        again["chunks"],
    )
    assert again["embedded"] == again["removed"] == 0
    q = c.questions()[0]
    assert q["question_id"] == OPENING and q["question"] == OPENING_QUESTION
    full, reduced = controlled_evidence()
    assert {r["doc_id"] for r in full} == set(q["expected_doc_ids"])
    client = TestClient(app)
    catalog = client.get("/api/workspace").json()
    assert catalog["chunk_count"] == again["chunks"]
    ids = {r["id"] for r in snapshot()}
    for strategy in ("semantic", "hybrid"):
        payload = dict(
            question=q["question"], strategy=strategy, top_k=6, mode="search"
        )
        r = client.post("/api/query", json=payload)
        r.raise_for_status()
        search = r.json()
        assert len(search["selected"]) == 6 and set(search["selected"]) <= ids
        assert not search["ordered_context"] and not search["answer"]
        assert bool(search["candidates"]["keyword"]) == (strategy == "hybrid")
        filtered = client.post(
            "/api/query",
            json={**payload, "source": "jira", "project": "customer-support"},
        ).json()
        allowed = {
            r["id"]
            for r in snapshot()
            if r["source"] == "jira" and r["project"] == "customer-support"
        }
        assert filtered["selected"] and all(
            item["id"] in allowed
            for path in filtered["candidates"].values()
            for item in path
        )
    rag = client.post(
        "/api/query", json={"question": q["question"], "mode": "rag"}
    ).json()
    assert not rag["error"], rag["error"]
    assert rag["citations"] and set(rag["citations"]) <= set(rag["selected"])
    assert len(rag["ordered_context"]) == len(rag["selected"])
    bare = client.post(
        "/api/query", json={"question": q["question"], "mode": "llm"}
    ).json()
    assert (
        bare["answer"]
        and not bare["error"]
        and not bare["selected"]
        and not bare["ordered_context"]
    )
    assert (
        client.post("/api/query", json={"question": " ", "top_k": 21}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/query",
            json={"question": q["question"], "source": "absent", "mode": "search"},
        ).json()["selected"]
        == []
    )
    try:
        validate_answer(
            '{"status":"answered","claims":[{"text":"Check","sources":["E999"]}]}', full
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown citation accepted")
    for evidence in (full, reduced, full):
        result = run(Query(question=q["question"]), controlled_rows=evidence)
        assert not result["error"] and result["experiment"] == "controlled"
        assert set(result["citations"]) <= set(result["selected"])
    print(
        f"PASS ({c.PROVIDER}): {again['documents']} documents, {again['chunks']} stable chunks, both retrievers, filters, all three modes, citations and controlled runs."
    )


if __name__ == "__main__":
    check()
