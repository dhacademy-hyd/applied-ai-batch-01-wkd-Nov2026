import asyncio
import json
import os
from contextlib import suppress
from functools import partial
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from .articles import fetch_article
from .demo import FIXTURES, SLUGS, build_demo_chains, fetch_demo_article
from .models import GenerateRequest
from .openrouter_models import build_openrouter_chains
from .trace import RunError, RunTrace
from .workflow import generate_newsletter

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
MODE = os.getenv("NEWSLETTER_MODE", "demo").strip().lower()
ORIGINS = os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
MEDIA_TYPE = "application/x-ndjson"
app = FastAPI(title="AI Newsletter Generator", telemetry={
    "tracing": False, "metrics": False, "logs": False, "auto_configure": False,
})
app.add_middleware(CORSMiddleware, allow_origins=[origin.strip() for origin in ORIGINS.split(",") if origin.strip()],
                   allow_methods=["POST"], allow_headers=["Content-Type"], expose_headers=["X-Request-ID"])


def workflow_dependencies(request):
    if MODE == "demo":
        return partial(fetch_demo_article, fixture_base=str(request.url_for("demo_article", slug="fixture")).rsplit("/", 1)[0]), build_demo_chains()
    if MODE != "openrouter":
        raise RunError("model_configuration", "Set NEWSLETTER_MODE to demo or openrouter in backend/.env and restart FastAPI.")
    return fetch_article, build_openrouter_chains()


async def produce_events(request, body, trace):
    try:
        trace.emit("api", "received", "FastAPI received the request", mode=MODE)
        try:
            payload = GenerateRequest.model_validate_json(body)
        except ValueError:
            raise RunError("invalid_request", "Send a JSON object with a urls array containing exactly four URL strings.") from None
        fetcher, chains = workflow_dependencies(request)
        newsletter, attempt = await generate_newsletter(payload.urls, fetcher, chains, trace)
        trace.emit("api", "approved", "API sent the approved newsletter", attempt=attempt, newsletter=newsletter)
    except RunError as exc:
        extra = {"issues": exc.issues} if exc.issues is not None else {}
        trace.emit("api", "failed", str(exc), code=exc.code, article_id=exc.article_id, attempt=exc.attempt,
                   **exc.diagnostics, **extra)
    except asyncio.CancelledError:
        trace.emit("api", "cancelled", "Client disconnected")
        raise
    except Exception:
        trace.emit("api", "failed", "The server could not complete this run. Retry, then use the request ID to locate the failed stage.", code="internal_error")
    finally:
        trace.events.put_nowait(None)


async def stream_events(request, body, trace):
    task = asyncio.create_task(produce_events(request, body, trace))
    try:
        while (event := await trace.events.get()) is not None:
            yield json.dumps(event, ensure_ascii=False) + "\n"
    finally:
        if not task.done():
            task.cancel()
        with suppress(asyncio.CancelledError):
            await task


@app.post("/api/newsletter", response_class=StreamingResponse, responses={200: {"content": {MEDIA_TYPE: {}}}})
async def newsletter(request: Request):
    trace = RunTrace()
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 64_000:
            body.clear()
            break
        body.extend(chunk)
    # Each HTTP attempt gets one server-owned identifier before emitting any events.
    return StreamingResponse(stream_events(request, bytes(body), trace), media_type=MEDIA_TYPE, headers={
        "Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "X-Request-ID": trace.request_id,
    })


@app.get("/demo/articles/{slug}", include_in_schema=False)
async def demo_article(slug: str):
    if MODE != "demo" or slug not in SLUGS:
        raise HTTPException(status_code=404)
    return FileResponse(FIXTURES / f"{slug}.html", media_type="text/html")
