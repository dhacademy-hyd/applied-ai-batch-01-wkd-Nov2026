import hashlib
import math
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.providers import Classifier, ReplyGenerator
from app.workflows import HelpdeskWorkflow

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    identity: str
    role: str

    @property
    def permissions(self) -> list[str]:
        return ["triage", "draft"] if self.role == "agent" else []


def authenticate(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal:
    settings = request.app.state.settings
    provided = credentials.credentials.encode("utf-8") if credentials else b""
    expected = settings.gateway_api_key.get_secret_value().encode("utf-8")
    viewer = settings.viewer_api_key.get_secret_value().encode("utf-8")
    is_agent = bool(credentials) and secrets.compare_digest(provided, expected)
    is_viewer = bool(credentials) and bool(viewer) and secrets.compare_digest(provided, viewer)
    if not is_agent and not is_viewer:
        raise HTTPException(
            401, "Missing or invalid bearer API key.", headers={"WWW-Authenticate": "Bearer"}
        )
    # Neither the principal nor the limiter retains the raw credential.
    return Principal(hashlib.sha256(provided).hexdigest(), "agent" if is_agent else "viewer")


async def require_ticket_access(principal: Annotated[Principal, Depends(authenticate)]) -> None:
    if principal.role != "agent":
        raise HTTPException(403, "Your viewer role cannot triage tickets or generate drafts.")


class RateLimiter:
    """Sliding window in one process; synchronous updates do not yield the event loop."""

    def __init__(self, limit: int, window: int, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, identity: str) -> None:
        now = self.clock()
        hits = self.hits[identity]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            retry = max(1, math.ceil(hits[0] + self.window - now))
            raise HTTPException(
                429,
                "Classroom rate limit exceeded. Try again later.",
                headers={"Retry-After": str(retry)},
            )
        hits.append(now)


async def rate_limit(
    request: Request, principal: Annotated[Principal, Depends(authenticate)]
) -> None:
    request.app.state.limiter.check(principal.identity)


async def get_classifier(request: Request) -> Classifier:
    return request.app.state.classifier


async def get_generator(request: Request) -> ReplyGenerator:
    return request.app.state.generator


async def get_workflow(
    request: Request,
    classifier: Annotated[Classifier, Depends(get_classifier)],
    generator: Annotated[ReplyGenerator, Depends(get_generator)],
) -> HelpdeskWorkflow:
    return HelpdeskWorkflow(
        classifier, generator, request.app.state.settings.provider_timeout_seconds
    )
