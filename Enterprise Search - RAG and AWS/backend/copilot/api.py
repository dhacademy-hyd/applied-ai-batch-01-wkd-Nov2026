import logging
import os
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import config as c
from .cloud import record, step
from .guardrails import Checks, Stopped
from .vectors import STORE
from fastapi.staticfiles import StaticFiles
from .index import snapshot, lock
from .pipeline import Query, run
from .run_evaluation import EvaluationStore

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
app = FastAPI(title="Enterprise Search Copilot")
evaluations = EvaluationStore()
origins = os.getenv(
    "COPILOT_CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.strip() for s in origins.split(",")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/api/workspace")
def workspace():
    questions = c.questions()
    docs = c.documents()
    with lock():
        try:
            chunks = len(snapshot())
        except RuntimeError:
            chunks = 0
    return dict(
        provider=c.PROVIDER,
        guardrails=bool(os.getenv("COPILOT_GUARDRAIL_ID")),
        store=STORE,
        chunk_count=chunks,
        document_count=len(docs),
        model=c.CHAT if c.PROVIDER == "openrouter" else "Extractive test model",
        questions=[
            {k: q[k] for k in ("question_id", "question_type", "question")}
            for q in questions
        ],
        opening_evidence=questions[0]["expected_doc_ids"],
        sources=[
            {k: v for k, v in d.items() if k not in {"text", "timestamps"}}
            for d in docs
        ],
        commit=c.read_json(c.DATA / "manifest.json")["commit"],
    )


@app.post("/api/query")
def query(payload: Query):
    if payload.rerank and payload.ranker == "mistral" and c.PROVIDER != "openrouter":
        raise HTTPException(400, detail="Mistral ranking requires OpenRouter.")
    rid = uuid.uuid4().hex
    checks = Checks(rid) if payload.guardrails else None
    try:
        if checks:
            step(rid, "request", "Checking question before retrieval")
            cleaned = checks.inspect("Question", payload.question)
            payload = payload.model_copy(update={"question": cleaned})
        result = run(payload, request_id=rid, checks=checks)
        if checks and result["answer"]:
            evidence = (
                "\n\n".join(result["ordered_context"])
                if result["status"] in ("answered", "partial")
                else None
            )
            checks.inspect("Answer", result["answer"], payload.question, evidence)
        result["guardrails"] = checks.events if checks else []
        result["evaluation"] = evaluations.register(result)
        record(result)
        return result
    except Stopped:
        last = checks.events[-1]
        return dict(
            request_id=rid,
            guardrails=checks.events,
            status="blocked",
            mode=payload.mode,
            strategy=payload.strategy,
            ranker=payload.ranker if payload.rerank else "original",
            top_k=payload.top_k,
            question="Protected request",
            provider=c.PROVIDER,
            chunks=[],
            selected=[],
            candidates={},
            answer=last["reason"],
        )
    except Exception as exc:
        step(
            rid,
            "failed",
            f"Query failed: {type(exc).__name__}",
            status="error",
            mode=payload.mode,
            strategy=payload.strategy,
        )
        logging.getLogger("copilot").warning(
            "request=%s unavailable=%s", rid, type(exc).__name__
        )
        hint = (
            str(exc)
            if type(exc) is RuntimeError
            and str(exc).startswith(("Set OPENROUTER_API_KEY", "Run python -m"))
            else "Mistral ranking failed. Check model availability and credits or try MiniLM."
            if payload.rerank and payload.ranker == "mistral"
            else "Retrieval failed. Check the provider settings and index."
        )
        raise HTTPException(503, detail=f"{hint} Request {rid}") from None


def evaluation_report(request_id, **options):
    report = evaluations.get(request_id, **options)
    if report is None:
        raise HTTPException(
            404, "This run expired or the backend restarted. Run the query again."
        )
    return report


@app.get("/api/evaluations/{request_id}")
def read_evaluation(request_id: str):
    return evaluation_report(request_id)


@app.post("/api/evaluations/{request_id}")
def start_evaluation(request_id: str, retry: bool = False):
    """Only score a server-held run. The browser cannot supply a judge prompt."""
    return evaluation_report(request_id, start=True, retry=retry)


if (c.ROOT / "frontend/dist/index.html").exists():
    app.mount("/", StaticFiles(directory=c.ROOT / "frontend/dist", html=True))
