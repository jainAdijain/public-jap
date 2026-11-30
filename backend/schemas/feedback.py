"""Tester feedback (Phase 8: FB-1 to FB-4): what the browser sends, and what the admin reads."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

Kind = Literal["button", "moment", "checkin"]
Status = Literal["new", "read", "done"]


class TraceStep(BaseModel):
    """One thing the person did: a screen opened, a button pressed, an API call and its answer.
    Never what they typed (frontend/src/trace.ts)."""

    at: str = Field(default="", max_length=40)
    kind: Literal["view", "click", "api"]
    what: str = Field(default="", max_length=200)
    status: int | None = None
    rid: str | None = Field(default=None, max_length=64)


class FeedbackIn(BaseModel):
    kind: Kind
    prompt: str = Field(default="", max_length=40)  # the moment's key; checkin for the check-in
    skipped: bool = False
    tag: Literal["bug", "idea", "praise"] | None = None
    thumbs: Literal["up", "down"] | None = None
    score: int | None = Field(default=None, ge=0, le=10)
    message: str = Field(default="", max_length=4000)
    page: str = Field(default="", max_length=200)
    trace: list[TraceStep] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _says_something(self) -> "FeedbackIn":
        if self.kind == "button" and not self.message.strip():
            raise ValueError("Write a few words first")
        if self.kind == "moment" and not (self.skipped or self.thumbs or self.message.strip()):
            raise ValueError("Pick an answer or close the question")
        if self.kind == "checkin" and not (self.skipped or self.score is not None):
            raise ValueError("Pick a number or close the question")
        return self


class Sent(BaseModel):
    ok: bool = True


class NextPrompt(BaseModel):
    """The one pop-up due for this account now, or none."""

    kind: Literal["moment", "checkin"] | None = None
    prompt: str = ""
    question: str = ""


class FeedbackOut(BaseModel):
    id: UUID
    created_at: datetime
    user_id: UUID
    email: str
    kind: Kind
    prompt: str
    skipped: bool
    tag: str | None
    thumbs: str | None
    score: int | None
    message: str
    page: str
    app_version: str
    trace: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    status: Status


class WeekScore(BaseModel):
    """The check-in answers of one week (Monday first): how many, their average, and the
    recommend score (promoters minus detractors, as a percentage)."""

    week: str
    answers: int
    average: float
    nps: int


class FeedbackList(BaseModel):
    entries: list[FeedbackOut]
    new: int  # entries the admin has not opened yet
    weeks: list[WeekScore]


class StatusIn(BaseModel):
    status: Status
