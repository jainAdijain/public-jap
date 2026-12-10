from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from schemas.job import ATS


class BoardIn(BaseModel):
    ats: ATS
    board_token: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    job_count: int | None = Field(default=None, ge=0)  # from the lookup, shown in suggestions


class BoardOut(BoardIn):
    id: UUID
    origin: str
    active: bool
    last_checked_at: datetime | None = None
    last_ok: bool | None = None


class UnfollowEffect(BaseModel):
    """What stopping following a company does (I15), counted in jobs as Jobs shows them."""

    display_name: str
    hidden: int  # Not applied jobs that leave the Jobs page
    kept: int  # jobs with an application, which stay in my history
    unread: int  # job descriptions the AI will no longer read


class DetectIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class DetectOut(BaseModel):
    ats: ATS
    board_token: str
    display_name: str
    job_count: int
    already_watched: bool


class CheckIn(BaseModel):
    """One board to ask live before following it: a suggestion that was picked (JOBS-10)."""

    ats: ATS
    board_token: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")


class SuggestionOut(BaseModel):
    """A company in Add a company's list (JOBS-10). Nothing in it is about another account."""

    ats: ATS
    board_token: str
    display_name: str
    job_count: int | None
    last_checked_at: datetime | None
    already_watched: bool
