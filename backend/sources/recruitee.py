"""Recruitee careers site API: {token}.recruitee.com/api/offers/.

Every Recruitee careers site serves its published offers as JSON at /api/offers/, with no key
and with the description in the list (JOBS-9). The board token is the subdomain, not a path,
so base.py allows *.recruitee.com one label deep rather than a fixed host. A company that
shows its careers site on its own domain is followed by its recruitee.com address, which
Recruitee keeps for every site.

The feed was not checked against the live site when this was written (the build sandbox could
not reach it), so every field but id and title is optional here.
"""

from datetime import datetime
from typing import Any

import httpx

from schemas.job import ATS, Job, Salary
from sources.base import Adapter, BoardInfo, SourceChanged, build, get_json

DOMAIN = "recruitee.com"
EMPLOYMENT = {
    "fulltime": "Full-time",
    "parttime": "Part-time",
    "internship": "Intern",
    "contract": "Contract",
    "temporary": "Temporary",
    "freelance": "Contract",
}
PERIODS = {"year": "year", "month": "month", "week": "week", "day": "day", "hour": "hour"}


def api(token: str) -> str:
    return f"https://{token}.{DOMAIN}/api/offers/"


def _locations(job: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for loc in job.get("locations") or []:
        if isinstance(loc, dict):
            place = ", ".join(str(p) for p in (loc.get("city"), loc.get("country")) if p)
            if place and place not in out:
                out.append(place)
    if not out:
        place = job.get("location") or ", ".join(
            str(p) for p in (job.get("city"), job.get("country")) if p
        )
        if place:
            out.append(place)
    if job.get("remote") and "Remote" not in out:
        out.append("Remote")
    return out


def _employment(code: str | None) -> str | None:
    """fulltime_permanent -> Full-time; a code JAP does not know is kept as it came."""
    return EMPLOYMENT.get(code.split("_")[0], code) if code else None


def _when(value: str) -> datetime:
    """Recruitee writes 2026-11-21 08:00:00 UTC."""
    return datetime.fromisoformat(value.replace(" UTC", "+00:00"))


def salary(job: dict[str, Any]) -> Salary | None:
    pay = job.get("salary") or {}
    if not isinstance(pay, dict) or not (pay.get("min") or pay.get("max")):
        return None
    return Salary(
        min=float(pay["min"]) if pay.get("min") else None,
        max=float(pay["max"]) if pay.get("max") else None,
        currency=pay.get("currency") or None,
        period=PERIODS.get(str(pay.get("period") or "").lower()),
    )


def to_job(job: dict[str, Any], display_name: str, token: str) -> Job:
    page: Any = (
        job.get("careers_url") or f"https://{token}.{DOMAIN}/o/{job.get('slug') or job['id']}"
    )
    published = job.get("published_at") or job.get("created_at")
    parts = [job.get("description") or "", job.get("requirements") or ""]
    return Job(
        source=ATS.recruitee,
        external_id=str(job["id"]),
        company_name=job.get("company_name") or display_name,
        title=job["title"].strip(),
        locations=_locations(job),
        department=job.get("department") or None,
        employment_type=_employment(job.get("employment_type_code")),
        posted_at=_when(published) if published else None,
        posting_url=page,
        apply_url=job.get("careers_apply_url") or page,
        requisition_id=None,
        description_html="\n".join(p for p in parts if p),
        raw_payload=job,
        salary=salary(job),
    )


async def fetch(http: httpx.AsyncClient, token: str, display_name: str) -> list[Job]:
    data = await get_json(http, api(token))
    if not isinstance(data, dict) or not isinstance(data.get("offers"), list):
        raise SourceChanged("Recruitee: no offers list in the response")
    return [
        build("Recruitee", lambda j, n: to_job(j, n, token), j, display_name)
        for j in data["offers"]
    ]


async def board_info(http: httpx.AsyncClient, token: str) -> BoardInfo:
    data = await get_json(http, api(token))
    offers = data.get("offers") if isinstance(data, dict) else None
    if not isinstance(offers, list):
        raise SourceChanged("Recruitee: no offers list in the response")
    name = next((o.get("company_name") for o in offers if o.get("company_name")), None)
    return BoardInfo(name=name, job_count=len(offers))


ADAPTER = Adapter(host=DOMAIN, fetch=fetch, board_info=board_info)
