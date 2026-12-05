from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

SourceId = Literal["A1", "A2", "A3", "A4"]
SOURCE_IDS: tuple[SourceId, ...] = ("A1", "A2", "A3", "A4")
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
BodyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2200)]


@dataclass(frozen=True)
class Article:
    id: SourceId
    url: str
    title: str
    text: str

    def source_link(self):
        return {"id": self.id, "title": self.title, "url": self.url}


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    urls: list[str] = Field(min_length=4, max_length=4)


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heading: ShortText
    body: BodyText
    source_ids: list[SourceId] = Field(min_length=1, max_length=4)


class Newsletter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: ShortText
    introduction: BodyText
    sections: list[Section] = Field(min_length=1, max_length=8)


class ReviewIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    detail: ShortText
    source_ids: list[SourceId] = Field(max_length=4)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: Literal["pass", "revise"]
    issues: list[ReviewIssue] = Field(max_length=12)

    @model_validator(mode="after")
    def validate_verdict(self):
        if (self.verdict == "revise") != bool(self.issues):
            raise ValueError("A revision needs specific issues and a pass needs an empty list.")
        return self
