import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.config import Settings
from app.dependencies import (
    Principal,
    RateLimiter,
    authenticate,
    get_workflow,
    rate_limit,
    require_ticket_access,
)
from app.errors import ProviderFailure
from app.providers import JevClassifier, MockClassifier, MockGenerator, OpenRouterGenerator
from app.schemas import (
    ErrorResponse,
    HealthResponse,
    ReplyRequest,
    ReplyResponse,
    SessionResponse,
    TicketRequest,
    TriageResult,
)
from app.streaming import reply_event_response
from app.workflows import HelpdeskWorkflow

logger = logging.getLogger("helpdesk")


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            config = settings or Settings()
        except ValidationError:
            raise RuntimeError(
                "Invalid environment configuration; check .env field types."
            ) from None
        config.check_credentials()
        application.state.settings = config
        application.state.limiter = RateLimiter(
            config.rate_limit_requests, config.rate_limit_window_seconds
        )
        async with httpx.AsyncClient(timeout=config.provider_timeout_seconds) as client:
            if config.app_mode == "mock":
                application.state.classifier = MockClassifier()
                application.state.generator = MockGenerator()
            else:
                application.state.classifier = JevClassifier(
                    client, config.openrouter_api_key.get_secret_value(), config.jev_model
                )
                application.state.generator = OpenRouterGenerator(
                    client, config.openrouter_api_key.get_secret_value(), config.openrouter_model
                )
            logger.warning("Helpdesk starting in %s mode; drafts only.", config.app_mode)
            yield

    application = FastAPI(
        title="IT Helpdesk Ticket Triage and Reply Assistant",
        version="1.0.0",
        description="Week 3. Synthetic tickets only. Replies are drafts for review.",
        lifespan=lifespan,
    )

    @application.exception_handler(ProviderFailure)
    async def provider_error(_request: Request, exc: ProviderFailure):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @application.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        # Pydantic's default `input`/`ctx` can echo ticket text. Return only safe fields.
        details = [
            {"loc": err["loc"], "type": err["type"], "msg": "Invalid or missing value."}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @application.get("/health", response_model=HealthResponse)
    async def health(request: Request):
        return HealthResponse(mode=request.app.state.settings.app_mode)

    errors = {code: {"model": ErrorResponse} for code in (401, 403, 429, 502, 504)}
    workflow = Annotated[HelpdeskWorkflow, Depends(get_workflow)]
    protected = [Depends(rate_limit), Depends(require_ticket_access)]

    @application.get(
        "/auth/session",
        response_model=SessionResponse,
        dependencies=[Depends(rate_limit)],
        responses=errors,
    )
    async def session(principal: Annotated[Principal, Depends(authenticate)]):
        return SessionResponse(role=principal.role, permissions=principal.permissions)

    @application.post(
        "/tickets/triage", response_model=TriageResult, dependencies=protected, responses=errors
    )
    async def triage(body: TicketRequest, service: workflow):
        return await service.triage(body.text)

    @application.post(
        "/tickets/reply", response_model=ReplyResponse, dependencies=protected, responses=errors
    )
    async def reply(body: ReplyRequest, service: workflow):
        return await service.reply(body)

    @application.post(
        "/tickets/reply/stream",
        dependencies=protected,
        response_class=StreamingResponse,
        responses={
            **errors,
            200: {
                "content": {
                    "text/event-stream": {
                        "schema": {
                            "type": "string",
                            "description": "Named delta, done, error events; JSON data.",
                        }
                    }
                }
            },
        },
    )
    async def reply_stream(body: ReplyRequest, service: workflow):
        return await reply_event_response(service, body)

    frontend = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if frontend.is_dir():
        application.mount("/ui", StaticFiles(directory=frontend, html=True), name="ui")

    return application


app = create_app()
