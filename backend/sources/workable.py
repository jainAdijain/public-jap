"""Workable public jobs widget: apply.workable.com/api/v1/widget/accounts/{token}?details=true.

The same feed a company's careers page embeds, with no key (JOBS-9). It answers with the
company's name and every published job; details=true adds the description. A job is known
by its shortcode, the part of apply.workable.com/{token}/j/{shortcode}/ that never changes.
The feed was not checked against the live site when this was written (the build sandbox could
not reach it), so every field but title and shortcode is optional here, and a payload that
loses those two fails as SourceChanged, as on the other ATS.
"""

from datetime import UTC, datetime
from typing import Any

import httpx

from schemas.job import ATS, Job
from sources.base import Adapter, BoardInfo, SourceChanged, build, get_json

API = "https://apply.workable.com/api/v1/widget/accounts"
SITE = "https://apply.workable.com"


def _place(loc: dict[str, Any]) -> str:
    parts = [loc.get("city"), loc.get("region") or loc.get("state")]
    parts.append(loc.get("country_name") or loc.get("country"))
    out: list[str] = []
    for part in parts:
        if part and part not in out:
            out.append(str(part))
    return ", ".join(out)


def _locations(job: dict[str, Any]) -> list[str]:
    out: list[str] = []
    places = [_place(loc) for loc in job.get("locations") or [] if isinstance(loc, dict)]
    if not places:
        places = [_place(job)]
    for place in places:
        if place and place not in out:
            out.append(place)
    if job.get("telecommuting") and "Remote" not in out:
        out.append("Remote")
    return out


def _when(job: dict[str, Any]) -> datetime | None:
    value = job.get("published_on") or job.get("created_at")
    if not value:
        return None
    when = datetime.fromisoformat(value)  # published_on is a bare date
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def to_job(job: dict[str, Any], display_name: str, token: str) -> Job:
    code = str(job["shortcode"])
    page: Any = job.get("url") or job.get("shortlink") or f"{SITE}/{token}/j/{code}/"
    apply: Any = job.get("application_url") or f"{SITE}/{token}/j/{code}/apply/"
    parts = [job.get("full_description") or job.get("description") or ""]
    if not job.get("full_description"):
        parts += [job.get("requirements") or "", job.get("benefits") or ""]
    return Job(
        source=ATS.workable,
        external_id=code,
        company_name=display_name,
        title=job["title"].strip(),
        locations=_locations(job),
        department=job.get("department") or None,
        employment_type=job.get("employment_type") or None,
        posted_at=_when(job),
        posting_url=page,
        apply_url=apply,
        requisition_id=job.get("code") or None,
        description_html="\n".join(p for p in parts if p),
        raw_payload=job,
    )


async def fetch(http: httpx.AsyncClient, token: str, display_name: str) -> list[Job]:
    data = await get_json(http, f"{API}/{token}?details=true")
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise SourceChanged("Workable: no jobs list in the response")
    return [
        build("Workable", lambda j, n: to_job(j, n, token), j, display_name) for j in data["jobs"]
    ]


async def board_info(http: httpx.AsyncClient, token: str) -> BoardInfo:
    data = await get_json(http, f"{API}/{token}")
    name = data.get("name") if isinstance(data, dict) else None
    jobs = data.get("jobs") if isinstance(data, dict) else None
    return BoardInfo(name=name or None, job_count=len(jobs or []))


ADAPTER = Adapter(host="apply.workable.com", fetch=fetch, board_info=board_info)
