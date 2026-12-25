"""Paired offline evaluation on an isolated copy of the versioned document set."""

import argparse
import asyncio
import hashlib
import json
import math
import statistics
import sys
from datetime import datetime, timezone

from . import config as c
from .index import ingest
from .pipeline import Query, SYSTEM, run


def configure_cli_loop():
    # RAGAS 0.2 patches asyncio. A selector loop closes cleanly on Windows.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def document_metrics(chunk_docs, expected, k):
    ranked = list(dict.fromkeys(chunk_docs))[:k]
    if not expected:
        return ranked, {}
    hits = len(set(ranked) & set(expected))
    return ranked, dict(
        hit_rate=int(hits > 0),
        precision_at_k=hits / k,
        recall_at_k=hits / len(set(expected)),
    )


def judges(full=False):
    from .metrics import build_metrics

    return build_metrics(full=full)


async def score_metric(metric, sample):
    score = float(await metric.single_turn_ascore(sample, timeout=180))
    if not math.isfinite(score):
        raise ValueError("Unscorable")
    return score


async def grade(sample, metrics, row):
    for name, metric in metrics.items():
        try:
            row["scores"][name] = await score_metric(metric, sample)
        except Exception as exc:
            row["errors"].append(dict(stage=name, type=type(exc).__name__))


async def evaluate(k, output, score_metrics=None, *, full=False):
    from ragas import SingleTurnSample

    questions = c.questions()
    metrics = (
        score_metrics
        if score_metrics is not None
        else (judges(full=full) if c.PROVIDER == "openrouter" else {})
    )
    settings = dict(
        provider=c.PROVIDER,
        generator=c.CHAT if c.PROVIDER == "openrouter" else "extractive-test",
        embedding=c.EMBED_ID,
        judge=c.JUDGE if metrics else None,
        temperature=0,
        max_tokens=1800,
        prompt=SYSTEM,
        user_template="Question\n{question}\n\nOrdered evidence\n{context}",
        judge_temperature=1e-8 if metrics else None,
        judge_metrics=list(metrics),
        top_k=k,
        fusion_constant=60,
        ragas="0.2.15",
        benchmark_commit=c.read_json(c.DATA / "manifest.json")["commit"],
        corpus_sha256=hashlib.sha256(
            (c.DATA / "corpus/documents.jsonl").read_bytes()
        ).hexdigest(),
    )
    rows = []
    for q in questions:
        for strategy in ("semantic", "hybrid"):
            row = dict(
                question_id=q["question_id"],
                question=q["question"],
                strategy=strategy,
                settings=settings,
                expected_doc_ids=q["expected_doc_ids"],
                reference_answer=q["gold_answer"],
                retrieved_document_ids=[],
                retrieved_chunk_ids=[],
                ordered_context=[],
                generated_answer=None,
                citations=[],
                scores={},
                errors=[],
                expected_abstention=q["question_type"] == "info_not_found",
            )
            rows.append(row)
            try:
                result = run(Query(question=q["question"], strategy=strategy, top_k=k))
            except Exception as exc:
                row["errors"].append(dict(stage="retrieval", type=type(exc).__name__))
                continue
            docs, scores = document_metrics(
                [r["doc_id"] for r in result["chunks"]], q["expected_doc_ids"], k
            )
            row.update(
                request_id=result["request_id"],
                retrieved_document_ids=docs,
                retrieved_chunk_ids=result["selected"],
                ordered_context=result["ordered_context"],
                generated_answer=result["answer"],
                citations=result["citations"],
                status=result["status"],
                scores=scores,
                candidates=result["candidates"],
                timings_ms=result["timings_ms"],
            )
            if result["error"]:
                row["errors"].append(result["error"])
                continue
            if row["expected_abstention"]:
                scores["abstention"] = int(
                    result["status"] in {"insufficient", "partial"}
                )
            sample = SingleTurnSample(
                user_input=q["question"],
                reference=q["gold_answer"],
                response=result["answer"],
                retrieved_contexts=result["ordered_context"],
            )
            eligible = {
                name: metric
                for name, metric in metrics.items()
                if not row["expected_abstention"]
                or name in ("faithfulness", "answer_relevancy")
            }
            await grade(sample, eligible, row)
    report = dict(
        subset_size=len(questions),
        labeled_questions=sum(bool(q["expected_doc_ids"]) for q in questions),
        excluded_from_label_metrics=sum(not q["expected_doc_ids"] for q in questions),
        missing_information_questions=sum(
            q["question_type"] == "info_not_found" for q in questions
        ),
        settings=settings,
        ragas_status="enabled" if metrics else "skipped in mock mode",
        strategies={},
    )
    all_errors = []
    for strategy in ("semantic", "hybrid"):
        group = [r for r in rows if r["strategy"] == strategy]
        names = (
            "hit_rate",
            "precision_at_k",
            "recall_at_k",
            "context_recall",
            "faithfulness",
            "context_precision",
            "answer_relevancy",
            "answer_correctness",
            "abstention",
        )
        summary = {}
        for name in names:
            values = [r["scores"][name] for r in group if name in r["scores"]]
            summary[name] = dict(
                mean=statistics.mean(values) if values else None, n=len(values)
            )
        report["strategies"][strategy] = summary
        all_errors.extend(
            dict(question_id=r["question_id"], strategy=strategy, **e)
            for r in group
            for e in r["errors"]
        )
    report["error_count"] = len(all_errors)
    output.mkdir(parents=True, exist_ok=True)
    for filename, value in (
        ("per-question.json", rows),
        ("aggregate.json", report),
        ("errors.json", all_errors),
    ):
        c.atomic_text(
            output / filename, json.dumps(value, indent=2, ensure_ascii=False) + "\n"
        )
    return report


if __name__ == "__main__":
    from pathlib import Path

    configure_cli_loop()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, choices=range(1, 21), default=6)
    parser.add_argument(
        "--full", action="store_true", help="Run all five RAGAS metrics with OpenRouter"
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    c.INDEX = c.RUNTIME / "evaluation-index" / c.PROVIDER / c.INDEX.name
    ingest()
    out = args.out or c.RUNTIME / "evaluations" / stamp
    report = asyncio.run(evaluate(args.top_k, out, full=args.full))
    print(
        f"{report['subset_size']} questions x 2 strategies, {report['error_count']} errors. {out.resolve()}"
    )
    raise SystemExit(1 if report["error_count"] else 0)
