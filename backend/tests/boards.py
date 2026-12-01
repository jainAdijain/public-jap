"""Board payloads shaped like the live APIs (checked 29 Oct 2026), and a fake HTTP layer."""

import copy
import html
from typing import Any

import httpx
import pytest

GH_CONTENT = html.escape(
    "<div><p>Discord is a voice, video and text platform.</p>"
    "<h3>What you'll do</h3><ul><li>Own commercial policy</li><li>Work with Legal</li></ul>"
    "<p>Remote in the US. Python and SQL a plus.</p></div>"
)
GREENHOUSE_JOB: dict[str, Any] = {
    "absolute_url": "https://job-boards.greenhouse.io/discord/jobs/8806482002",
    "internal_job_id": 6524134002,
    "location": {"name": "San Francisco Bay Area"},
    "metadata": [],
    "id": 8806482002,
    "updated_at": "2026-10-20T20:27:20-04:00",
    "requisition_id": "R-107406",
    "title": "Commercial Policy Lead",
    "company_name": "Discord",
    "first_published": "2026-09-15T12:52:11-04:00",
    "language": "en",
    "content": GH_CONTENT,
    "departments": [{"id": 4054683002, "name": "Policy", "child_ids": [], "parent_id": None}],
    "offices": [{"id": 4082816002, "name": "Remote (US)", "location": None}],
}
LEVER_JOB: dict[str, Any] = {
    "additionalPlain": "The United States base range for this position is $87,069-$124,385.",
    "additional": "<div>The United States base range for this position is $87,069-$124,385.</div>",
    "categories": {
        "commitment": "Permanent",
        "department": "Operations and Business Support",
        "location": "New York, NY",
        "team": "Platform",
        "allLocations": ["New York, NY"],
    },
    "createdAt": 1792767640768,
    "descriptionPlain": "Spotify Technology is our business-to-business software team.",
    "description": "<div><p>Spotify Technology is our B2B software team.</p></div>",
    "id": "2a55d6c9-c564-443a-be3e-a3851db5a93b",
    "lists": [{"text": "What You'll Do", "content": "<li>Find new business</li>"}],
    "text": "Account Executive - Commercial, Spotify Technology",
    "country": "US",
    "workplaceType": "hybrid",
    "hostedUrl": "https://jobs.lever.co/spotify/2a55d6c9-c564-443a-be3e-a3851db5a93b",
    "applyUrl": "https://jobs.lever.co/spotify/2a55d6c9-c564-443a-be3e-a3851db5a93b/apply",
}
ASHBY_JOB: dict[str, Any] = {
    "id": "d3bc1ced-3ce4-4086-a050-555055dbb1ff",
    "title": "Security Engineer, Cloud",
    "department": "Engineering",
    "team": "Security",
    "employmentType": "FullTime",
    "location": "New York, NY",
    "secondaryLocations": [{"location": "San Francisco, CA"}],
    "publishedAt": "2026-10-01T20:13:45.158+00:00",
    "isListed": True,
    "isRemote": False,
    "workplaceType": "Hybrid",
    "jobUrl": "https://jobs.ashbyhq.com/ramp/d3bc1ced-3ce4-4086-a050-555055dbb1ff",
    "applyUrl": "https://jobs.ashbyhq.com/ramp/d3bc1ced-3ce4-4086-a050-555055dbb1ff/application",
    "descriptionHtml": "<p style=\"min-height:1.5em\">Secure our AWS and Kubernetes estate.</p>",
    "descriptionPlain": "Secure our AWS and Kubernetes estate.",
    "compensation": {
        "compensationTierSummary": "$211.4K – $290.6K • Offers Equity",
        "summaryComponents": [
            {"compensationType": "EquityPercentage", "interval": "NONE", "currencyCode": None,
             "minValue": None, "maxValue": None},
            {"compensationType": "Salary", "interval": "1 YEAR", "currencyCode": "USD",
             "minValue": 211400, "maxValue": 290600},
        ],
    },
}  # fmt: skip


# Workable, SmartRecruiters and Recruitee (JOBS-9) are shaped from their public documentation
# and were not checked against the live sites: the build sandbox could not reach them.
WORKABLE_JOB: dict[str, Any] = {
    "title": "Senior Backend Engineer",
    "shortcode": "A1B2C3D4E5",
    "code": "ENG-42",
    "employment_type": "Full-time",
    "telecommuting": True,
    "department": "Engineering",
    "url": "https://apply.workable.com/acme/j/A1B2C3D4E5/",
    "shortlink": "https://apply.workable.com/j/A1B2C3D4E5",
    "application_url": "https://apply.workable.com/acme/j/A1B2C3D4E5/apply/",
    "published_on": "2026-11-20",
    "created_at": "2026-11-19",
    "country": "India",
    "city": "Bengaluru",
    "state": "Karnataka",
    "locations": [{"country": "India", "countryCode": "IN", "city": "Bengaluru",
                   "region": "Karnataka", "hidden": False}],
    "description": "<p>Build the payments API in Python and Postgres.</p>",
    "requirements": "<ul><li>5 years of Python</li></ul>",
    "benefits": "<p>Health cover.</p>",
}  # fmt: skip
SMARTRECRUITERS_JOB: dict[str, Any] = {
    "id": "744000012345678",
    "name": "Data Engineer ",
    "uuid": "5f0c3f9e-0000-4000-8000-000000000001",
    "refNumber": "REF-981",
    "company": {"identifier": "BoschGroup", "name": "Bosch Group"},
    "releasedDate": "2026-11-18T09:30:00.000Z",
    "location": {"city": "Pune", "region": "MH", "country": "in", "remote": False,
                 "fullLocation": "Pune, MH, India"},
    "department": {"id": "123", "label": "Data"},
    "typeOfEmployment": {"id": "permanent", "label": "Full-time"},
}  # fmt: skip
SMARTRECRUITERS_DETAIL: dict[str, Any] = {
    "postingUrl": "https://jobs.smartrecruiters.com/BoschGroup/744000012345678-data-engineer",
    "applyUrl": "https://jobs.smartrecruiters.com/oneclick-ui/company/BoschGroup/publication/x",
    "jobAd": {
        "sections": {
            "companyDescription": {"title": "Company Description", "text": "<p>Bosch.</p>"},
            "jobDescription": {"title": "Job Description", "text": "<p>Spark pipelines.</p>"},
            "qualifications": {"title": "Qualifications", "text": "<p>Scala or Python.</p>"},
            "additionalInformation": {"title": "Additional Information", "text": ""},
        }
    },
}
RECRUITEE_JOB: dict[str, Any] = {
    "id": 1980123,
    "slug": "frontend-engineer",
    "title": "Frontend Engineer",
    "company_name": "Acme BV",
    "department": "Product",
    "employment_type_code": "fulltime_permanent",
    "location": "Amsterdam, Netherlands",
    "city": "Amsterdam",
    "country": "Netherlands",
    "remote": True,
    "published_at": "2026-11-21 08:00:00 UTC",
    "created_at": "2026-11-20 16:12:44 UTC",
    "careers_url": "https://acme.recruitee.com/o/frontend-engineer",
    "careers_apply_url": "https://acme.recruitee.com/o/frontend-engineer/c/new",
    "description": "<p>React and TypeScript.</p>",
    "requirements": "<p>3 years of React.</p>",
    "salary": {"min": "60000", "max": "75000", "currency": "EUR", "period": "year"},
}


def workable(*jobs: dict[str, Any], name: str = "Acme") -> dict[str, Any]:
    return {"name": name, "description": "<p>About Acme</p>", "jobs": list(jobs)}


def smartrecruiters(*jobs: dict[str, Any], total: int | None = None) -> dict[str, Any]:
    count = len(jobs) if total is None else total
    return {"offset": 0, "limit": 100, "totalFound": count, "content": list(jobs)}


def recruitee(*jobs: dict[str, Any]) -> dict[str, Any]:
    return {"offers": list(jobs)}


def greenhouse(*jobs: dict[str, Any]) -> dict[str, Any]:
    return {"jobs": list(jobs), "meta": {"total": len(jobs)}}


def ashby(*jobs: dict[str, Any]) -> dict[str, Any]:
    return {"jobs": list(jobs), "apiVersion": "1"}


def job(base: dict[str, Any], **changes: Any) -> dict[str, Any]:
    out = copy.deepcopy(base)
    out.update(changes)
    return out


Routes = dict[str, Any]  # URL prefix -> JSON body, or an int status code


def transport(routes: Routes, seen: list[str] | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if seen is not None:  # for a test that counts the fetches (the freshness window, T6)
            seen.append(url)
        for prefix, body in sorted(routes.items(), key=lambda kv: -len(kv[0])):
            if url.startswith(prefix):
                if isinstance(body, int):
                    return httpx.Response(body, text="Not Found")
                return httpx.Response(200, json=body)
        return httpx.Response(404, json={"error": "not found"})

    return httpx.MockTransport(handler)


def fake_boards(
    monkeypatch: pytest.MonkeyPatch, routes: Routes, seen: list[str] | None = None
) -> None:
    """Point every adapter's HTTP client at routes (change routes in place to change them).
    seen, when given, collects every URL asked for."""

    def make() -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=transport(routes, seen))

    import sources.base

    monkeypatch.setattr(sources.base, "client", make)
