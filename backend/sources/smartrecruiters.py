"""SmartRecruiters Posting API: api.smartrecruiters.com/v1/companies/{token}/postings.

The public, documented feed behind every jobs.smartrecruiters.com/{token} page, with no key
(JOBS-9). It differs from the other ATS in three ways, each handled here:

- The list is paged (100 at a time) and carries no description, so each posting is read once
  more from .../postings/{id}, whose jobAd.sections hold the text. A board's first PAGES
  pages are read, which bounds a fetch of the very largest employers.
- An unknown company is not a 404: it answers 200 with nothing in it. So a board with no
  postings is reported as not found, or guessing a company by its name would "find" it on
  SmartRecruiters every time. A real company with nothing open can be followed later.
- The company id keeps its capitals (BoschGroup), so detect.py does not lower-case it.

The feed was not checked against the live site when this was written (the build sandbox
could not reach it), so every field but id and name is optional here.
"""

from datetime import datetime
from typing import Any

import httpx

from schemas.job import ATS, Job
from sources.base import Adapter, BoardInfo, BoardNotFound, SourceChanged, build, get_json

API = "https://api.smartrecruiters.com/v1/companies"
SITE = "https://jobs.smartrecruiters.com"
PAGE = 100
PAGES = 5
SECTIONS = ("companyDescription", "jobDescription", "qualifications", "additionalInformation")


def _label(value: Any) -> str | None:
    if isinstance(value, dict):
        return value.get("label") or None
    return None


def _locations(job: dict[str, Any]) -> list[str]:
    loc = job.get("location") or {}
    place = loc.get("fullLocation") or ", ".join(
        str(p) for p in (loc.get("city"), loc.get("region"), loc.get("country")) if p
    )
    out = [place] if place else []
    if loc.get("remote"):
        out.append("Remote")
    return out


def description_html(detail: dict[str, Any]) -> str:
    sections = (detail.get("jobAd") or {}).get("sections") or {}
    parts = []
    for key in SECTIONS:
        part = sections.get(key) or {}
        if part.get("text"):
            title = part.get("title")
            parts.append((f"<h3>{title}</h3>" if title else "") + part["text"])
    return "\n".join(parts)


def to_job(job: dict[str, Any], display_name: str, token: str) -> Job:
    posting_id = str(job["id"])
    page: Any = job.get("postingUrl") or f"{SITE}/{token}/{posting_id}"
    released = job.get("releasedDate")
    return Job(
        source=ATS.smartrecruiters,
        external_id=posting_id,
        company_name=(job.get("company") or {}).get("name") or display_name,
        title=job["name"].strip(),
        locations=_locations(job),
        department=_label(job.get("department")),
        employment_type=_label(job.get("typeOfEmployment")),
        posted_at=datetime.fromisoformat(released.replace("Z", "+00:00")) if released else None,
        posting_url=page,
        apply_url=job.get("applyUrl") or page,
        requisition_id=job.get("refNumber") or None,
        description_html=description_html(job),
        raw_payload=job,
    )


async def _list(http: httpx.AsyncClient, token: str, pages: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for page in range(pages):
        data = await get_json(http, f"{API}/{token}/postings?limit={PAGE}&offset={page * PAGE}")
        if not isinstance(data, dict) or not isinstance(data.get("content"), list):
            raise SourceChanged("SmartRecruiters: no postings list in the response")
        out += data["content"]
        if len(out) >= int(data.get("totalFound") or 0) or not data["content"]:
            break
    return out


async def fetch(http: httpx.AsyncClient, token: str, display_name: str) -> list[Job]:
    jobs = []
    for summary in await _list(http, token, PAGES):
        detail = await get_json(http, f"{API}/{token}/postings/{summary.get('id')}")
        merged = {**summary, **detail} if isinstance(detail, dict) else summary
        jobs.append(build("SmartRecruiters", lambda j, n: to_job(j, n, token), merged,
                          display_name))  # fmt: skip
    return jobs


async def board_info(http: httpx.AsyncClient, token: str) -> BoardInfo:
    data = await get_json(http, f"{API}/{token}/postings?limit=1")
    content = data.get("content") if isinstance(data, dict) else None
    total = int(data.get("totalFound") or 0) if isinstance(data, dict) else 0
    if not content or not total:
        raise BoardNotFound(f"{API}/{token}: no postings")
    name = (content[0].get("company") or {}).get("name")
    return BoardInfo(name=name or None, job_count=total)


ADAPTER = Adapter(host="api.smartrecruiters.com", fetch=fetch, board_info=board_info)
