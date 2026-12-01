"""The canonical Job record (I2): what every source adapter returns before it is stored."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, HttpUrl


class ATS(StrEnum):
    greenhouse = "greenhouse"
    lever = "lever"
    ashby = "ashby"
    workable = "workable"
    smartrecruiters = "smartrecruiters"
    recruitee = "recruitee"


# How each ATS is named to a person: in an Applied email, an error, the Settings form tests.
LABELS: dict[str, str] = {
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "ashby": "Ashby",
    "workable": "Workable",
    "smartrecruiters": "SmartRecruiters",
    "recruitee": "Recruitee",
}


def supported() -> str:
    """'Greenhouse, Lever, ... or Recruitee', for the messages that list every ATS."""
    names = list(LABELS.values())
    return f"{', '.join(names[:-1])} or {names[-1]}"


class Salary(BaseModel):
    min: float | None = None
    max: float | None = None
    currency: str | None = None
    period: str | None = None  # year, month, hour


class Job(BaseModel):
    source: ATS
    external_id: str
    company_name: str
    title: str
    locations: list[str]
    department: str | None
    employment_type: str | None
    posted_at: datetime | None
    posting_url: HttpUrl
    apply_url: HttpUrl
    requisition_id: str | None
    description_html: str
    raw_payload: dict[str, Any]
    salary: Salary | None = None  # Ashby compensation, when returned
