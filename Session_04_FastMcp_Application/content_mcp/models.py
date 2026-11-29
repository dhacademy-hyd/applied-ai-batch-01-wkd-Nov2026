"""The same output contract is used by MCP tools and FastAPI responses."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ContentKind = Literal["article", "newsletter", "qa"]
TOOL_NAMES = {
    "article": "generate_article",
    "newsletter": "generate_newsletter",
    "qa": "generate_top10_qa",
}


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title


class QuestionAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Text
    answer: Text


class QuestionSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questions: list[QuestionAnswer] = Field(min_length=10, max_length=10)


class GeneratedContent(BaseModel):
    title: Title
    kind: ContentKind
    content: Text
    questions: list[QuestionAnswer] | None = None
    model: str
    usage: dict = Field(default_factory=dict)

