"""Serve the teaching UI and JSON endpoints from one local FastAPI process."""

from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import BaseModel, Field, StringConstraints

from .catalog import FIXED_OVERLAP, FIXED_WORDS
from .config import BACKEND, Settings, configure_logging
from .embeddings import EmbeddingError, MissingKey, OpenRouter
from .ranking import RRF_K
from .search import DEFAULT_K, MAX_K, CatalogSearch, CatalogUnavailable
from .teaching import PRESETS, evaluate, metric_demo


STATIC = BACKEND / "static"
Strategy = Literal["fixed", "headings"]


class EvaluateRequest(BaseModel):
    strategy: Strategy
    k: int = Field(default=DEFAULT_K, ge=1, le=MAX_K, strict=True)


class SearchRequest(EvaluateRequest):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    min_vram: int | None = Field(default=None, ge=0)
    max_weight: float | None = Field(default=None, gt=0, allow_inf_nan=False)


def create_app(settings: Settings | None = None, transport: httpx.BaseTransport | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        runtime = settings or Settings.from_env_file()
        with httpx.Client(timeout=45, transport=transport) as client:
            app.state.search = CatalogSearch(runtime, OpenRouter(runtime, client).embed)
            yield

    app = FastAPI(title="Laptop Finder for Local AI", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.exception_handler(CatalogUnavailable)
    @app.exception_handler(EmbeddingError)
    async def lab_error(_: Request, exc: CatalogUnavailable | EmbeddingError):
        status = 503 if isinstance(exc, (CatalogUnavailable, MissingKey)) else 502
        return JSONResponse({"detail": str(exc)}, status_code=status)

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/lab")
    def lab(request: Request):
        return {
            "index": request.app.state.search.status(),
            "presets": PRESETS,
            "metrics": metric_demo(),
            "fixed_words": FIXED_WORDS,
            "fixed_overlap": FIXED_OVERLAP,
            "rrf_k": RRF_K,
            "default_k": DEFAULT_K,
            "max_k": MAX_K,
        }

    @app.post("/api/search")
    def search(body: SearchRequest, request: Request):
        return request.app.state.search.search(body.query, body.strategy, body.min_vram, body.max_weight, k=body.k)

    @app.post("/api/evaluate")
    def evaluation(body: EvaluateRequest, request: Request):
        return evaluate(request.app.state.search, body.strategy, k=body.k)

    return app


app = create_app()
