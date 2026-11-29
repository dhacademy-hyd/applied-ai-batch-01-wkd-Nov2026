from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

DEMO_TICKET = "I reset my password, but I still can’t sign in. My shift starts in 10 minutes."
MAX_TICKET_LENGTH = 4000
TicketText = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=4000)
]


class Category(StrEnum):
    login = "login"
    software_install = "software_install"
    other = "other"


class Priority(StrEnum):
    low = "low"
    normal = "normal"
    high = "high"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TicketRequest(Contract):
    text: TicketText = Field(examples=[DEMO_TICKET])


class Classification(Contract):
    category: Category
    priority: Priority


class TriageResult(Classification):
    review_required: bool = Field(strict=True)


class ReplyRequest(TicketRequest):
    triage: TriageResult


class ReplyResponse(Contract):
    draft: str
    policy_id: str
    review_required: bool
    draft_only: bool = True


class HealthResponse(Contract):
    status: str = "ok"
    mode: str


class ErrorResponse(Contract):
    detail: str


class SessionResponse(Contract):
    role: Literal["agent", "viewer"]
    permissions: list[str]
    auth_scheme: Literal["Bearer"] = "Bearer"
