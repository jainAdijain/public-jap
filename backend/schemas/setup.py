"""The first-time setup walkthrough (UI-2): which steps are done, and putting it away."""

from typing import Literal

from pydantic import BaseModel

Outcome = Literal["done", "skipped", "before"]


class SetupSteps(BaseModel):
    resume: bool
    skills: bool
    roles: bool
    company: bool
    search: bool


class SetupOut(BaseModel):
    show: bool  # the card is still to be shown on Jobs
    outcome: Outcome | None
    steps: SetupSteps


class SetupEnd(BaseModel):
    outcome: Literal["done", "skipped"]
