"""On-demand grading of the immutable inputs of one studio run."""

import asyncio
import logging
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
from threading import Lock

from . import config as c
from .cloud import step
from .evaluate import document_metrics, judges, score_metric
from .pipeline import assemble

log = logging.getLogger("copilot")
METRICS = (
    "faithfulness",
    "context_recall",
    "answer_relevancy",
    "answer_correctness",
    "context_precision",
)


@dataclass
class Run:
    sample: dict
    report: dict


def prepare(result):
    # Do not attach a reference by fuzzy matching a student's new question.
    question = result["question"].strip()
    q = next((q for q in c.questions() if q["question"].strip() == question), None)
    missing = bool(q and q["question_type"] == "info_not_found")
    expected = q["expected_doc_ids"] if q else []
    reference = q["gold_answer"] if q and not missing else None
    search = result["mode"] == "search"
    retrieval = result["mode"] != "llm"
    answer = result["answer"] if not result["error"] and not search else None
    # Search has no prompt. Assemble the very same passages in their ranked order.
    contexts = assemble(result["chunks"]) if search else result["ordered_context"]
    docs, scores = document_metrics(
        [r["doc_id"] for r in result["chunks"]],
        expected if retrieval else [],
        result["top_k"],
    )
    if missing and answer and result["mode"] == "rag":
        scores["abstention"] = int(result["status"] in ("partial", "insufficient"))

    skipped = {}
    if not reference:
        reason = "Expected abstention" if missing else "No benchmark reference"
        for metric in ("context_recall", "context_precision", "answer_correctness"):
            skipped[metric] = reason
    if not contexts:
        for metric in ("faithfulness", "context_recall", "context_precision"):
            skipped[metric] = "No retrieved passages"
    if not answer:
        for metric in ("faithfulness", "answer_relevancy", "answer_correctness"):
            skipped[metric] = "No generated answer"
    if result["provider"] != "openrouter":
        skipped = dict.fromkeys(METRICS, "Offline mode")

    available = [m for m in METRICS if m not in skipped]
    report = dict(
        request_id=result["request_id"],
        benchmark_id=q["question_id"] if q else None,
        reference=reference,
        expected_abstention=missing,
        expected_doc_ids=expected,
        hit_count=len(set(docs) & set(expected)),
        unique_documents=len(docs),
        scores=scores,
        skipped=skipped,
        available=available,
        details={},
        errors={},
        current=None,
        judge=c.JUDGE if available else None,
        state="ready" if available else "unavailable",
        duration_ms=0,
    )
    return Run(
        dict(
            user_input=question,
            retrieved_contexts=contexts,
            response=answer,
            reference=reference,
        ),
        report,
    )


def error_message(exc):
    # Never return the provider's response body, request headers or prompt.
    if isinstance(exc, ImportError):
        return "RAGAS could not load a server dependency. Check the backend installation before retrying."
    status = getattr(exc, "status_code", None)
    if status in (401, 403):
        return "Check the server’s OpenRouter key and model access."
    if status == 402:
        return "OpenRouter needs more credits."
    if status == 429:
        return "OpenRouter rate limit reached. Try again later."
    if isinstance(exc, TimeoutError) or "Timeout" in type(exc).__name__:
        return "The judge timed out. Retry this metric."
    if isinstance(exc, ValueError) and str(exc) == "Unscorable":
        return "The judge returned no scorable statements."
    return (
        f"Could not score ({type(exc).__name__}). Check the judge model and connection."
    )


class EvaluationStore:
    """Single-process classroom store. No prompts or results written to disk."""

    def __init__(self, limit=64):
        self.limit = limit
        self.runs = OrderedDict()
        self.lock = Lock()
        # Bound provider concurrency and avoid blocking the API's event loop.
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ragas")

    def register(self, result):
        run = prepare(result)
        with self.lock:
            if len(self.runs) >= self.limit:
                oldest = next(
                    (
                        key
                        for key, item in self.runs.items()
                        if item.report["state"] not in ("running", "queued")
                    ),
                    None,
                )
                if oldest is None:
                    raise RuntimeError("Evaluation cache full")
                del self.runs[oldest]
            self.runs[result["request_id"]] = run
            return deepcopy(run.report)

    def get(self, request_id, *, start=False, retry=False):
        with self.lock:
            run = self.runs.get(request_id)
            if run is None:
                return None
            report = run.report
            if start and (
                report["state"] == "ready"
                or (retry and report["state"] in ("partial", "failed"))
            ):
                pending = [m for m in report["available"] if m not in report["scores"]]
                report.update(state="queued", errors={})
                self.worker.submit(self._execute, run, pending)
            return deepcopy(report)

    def _execute(self, run, pending):
        started = time.monotonic()
        report = run.report
        rid = report["request_id"]
        step(
            rid, "evaluation", f"RAGAS started: {len(pending)} metrics using {c.JUDGE}"
        )
        with self.lock:
            report["state"] = "running"
        try:
            asyncio.run(self._grade(run, pending))
        except Exception as exc:
            step(rid, "evaluation_error", f"RAGAS stopped: {type(exc).__name__}")
            log.warning(
                "evaluation=%s setup=%s", report["request_id"], type(exc).__name__
            )
            with self.lock:
                for name in pending:
                    if name not in report["scores"]:
                        report["errors"][name] = error_message(exc)
        finally:
            with self.lock:
                passed = sum(m in report["scores"] for m in report["available"])
                report["current"] = None
                report["duration_ms"] += round(1000 * (time.monotonic() - started))
                report["state"] = (
                    "complete"
                    if passed == len(report["available"])
                    else "partial"
                    if passed
                    else "failed"
                )
                step(
                    rid,
                    "evaluation_done",
                    f"RAGAS {report['state']}: {passed}/{len(report['available'])} scored",
                )

    async def _grade(self, run, pending):
        from ragas import SingleTurnSample

        sample = SingleTurnSample(**run.sample)
        metrics = judges(full=True)
        report = run.report
        for name in pending:
            metric = metrics[name]
            with self.lock:
                report["current"] = name
            try:
                value = await score_metric(metric, sample)
                step(report["request_id"], "metric", f"RAGAS {name}: {value:.1%}")
                with self.lock:
                    report["scores"][name] = value
                    if hasattr(metric, "details"):
                        report["details"][name] = metric.details
            except Exception as exc:
                step(
                    report["request_id"],
                    "metric_error",
                    f"RAGAS {name} failed: {type(exc).__name__}",
                )
                log.warning(
                    "evaluation=%s metric=%s error=%s",
                    report["request_id"],
                    name,
                    type(exc).__name__,
                )
                with self.lock:
                    report["errors"][name] = error_message(exc)
                if getattr(exc, "status_code", None) in (401, 402, 403, 429):
                    raise
