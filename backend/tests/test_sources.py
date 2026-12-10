import httpx
import pytest

from schemas.job import ATS
from sources import ashby, greenhouse, lever, recruitee, smartrecruiters, workable
from sources.base import BoardNotFound, SourceChanged, SourceUnavailable
from sources.detect import NotABoard, detect, name_tokens, parse_url
from tests import boards as b

GH = "https://boards-api.greenhouse.io/v1/boards"
LV = "https://api.lever.co/v0/postings"
AS = "https://api.ashbyhq.com/posting-api/job-board"
WK = "https://apply.workable.com/api/v1/widget/accounts"
SR = "https://api.smartrecruiters.com/v1/companies"


def http(routes: b.Routes) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=b.transport(routes))


async def test_greenhouse_maps_direct_fields() -> None:
    async with http({f"{GH}/discord/jobs": b.greenhouse(b.GREENHOUSE_JOB)}) as h:
        [job] = await greenhouse.fetch(h, "discord", "Discord")
    assert job.source is ATS.greenhouse and job.external_id == "8806482002"
    assert job.company_name == "Discord" and job.title == "Commercial Policy Lead"
    assert job.locations == ["San Francisco Bay Area", "Remote (US)"]
    assert job.department == "Policy" and job.requisition_id == "R-107406"
    assert job.posted_at is not None and job.posted_at.year == 2026
    # Escaped once more by Greenhouse; stored as real HTML.
    assert job.description_html.startswith("<div><p>Discord")
    assert job.raw_payload["id"] == 8806482002


async def test_lever_maps_direct_fields() -> None:
    async with http({f"{LV}/spotify": [b.LEVER_JOB]}) as h:
        [job] = await lever.fetch(h, "spotify", "Spotify")
    assert job.company_name == "Spotify"  # Lever has no company field: the board's name
    assert job.title.startswith("Account Executive")
    assert job.locations == ["New York, NY"] and job.employment_type == "Permanent"
    assert job.posted_at is not None and job.posted_at.year == 2026
    assert "What You'll Do" in job.description_html and "$87,069" in job.description_html
    assert job.salary is None  # only free text; left for extraction


async def test_lever_empty_board_is_not_an_error() -> None:
    async with http({f"{LV}/mistral": []}) as h:
        assert await lever.fetch(h, "mistral", "Mistral") == []


async def test_ashby_maps_salary_and_skips_unlisted() -> None:
    hidden = b.job(b.ASHBY_JOB, id="hidden", isListed=False)
    async with http({f"{AS}/ramp": b.ashby(b.ASHBY_JOB, hidden)}) as h:
        [job] = await ashby.fetch(h, "ramp", "Ramp")
    assert job.locations == ["New York, NY", "San Francisco, CA"]
    assert job.employment_type == "Full-time"
    assert job.salary is not None
    assert (job.salary.min, job.salary.max, job.salary.currency, job.salary.period) == (
        211400, 290600, "USD", "year",
    )  # fmt: skip


async def test_errors_are_sorted_for_retries() -> None:
    async with http({f"{GH}/gone/jobs": 404, f"{GH}/down/jobs": 503}) as h:
        with pytest.raises(BoardNotFound):
            await greenhouse.fetch(h, "gone", "Gone")
        with pytest.raises(SourceUnavailable):
            await greenhouse.fetch(h, "down", "Down")
    broken = b.job(b.GREENHOUSE_JOB)
    del broken["title"]
    async with http({f"{GH}/odd/jobs": b.greenhouse(broken)}) as h:
        with pytest.raises(SourceChanged):
            await greenhouse.fetch(h, "odd", "Odd")


@pytest.mark.parametrize(
    ("url", "ats", "token"),
    [
        ("https://boards.greenhouse.io/Discord", ATS.greenhouse, "discord"),
        ("job-boards.greenhouse.io/discord/jobs/8806482002", ATS.greenhouse, "discord"),
        ("https://boards.greenhouse.io/embed/job_board?for=figma", ATS.greenhouse, "figma"),
        ("https://jobs.lever.co/spotify/2a55d6c9", ATS.lever, "spotify"),
        ("https://jobs.ashbyhq.com/ramp", ATS.ashby, "ramp"),
        ("https://api.ashbyhq.com/posting-api/job-board/linear", ATS.ashby, "linear"),
        ("https://apply.workable.com/Acme/j/A1B2C3D4E5/", ATS.workable, "acme"),
        ("apply.workable.com/api/v1/widget/accounts/acme", ATS.workable, "acme"),
        (
            "https://jobs.smartrecruiters.com/BoschGroup/744000012345678",
            ATS.smartrecruiters,
            "BoschGroup",
        ),
        ("https://careers.smartrecruiters.com/BoschGroup", ATS.smartrecruiters, "BoschGroup"),
        ("https://Acme.recruitee.com/o/frontend-engineer", ATS.recruitee, "acme"),
    ],
)
def test_parse_url(url: str, ats: ATS, token: str) -> None:
    assert parse_url(url) == (ats, token)


def test_parse_url_rejects_other_sites() -> None:
    with pytest.raises(NotABoard, match="not a Greenhouse, .* or Recruitee board"):
        parse_url("https://www.linkedin.com/jobs/view/123")
    with pytest.raises(NotABoard, match="not a Greenhouse"):  # two labels deep
        parse_url("https://a.b.recruitee.com/o/x")
    with pytest.raises(NotABoard, match="not a Greenhouse"):
        parse_url("https://recruitee.com/")
    with pytest.raises(NotABoard, match="No board name"):
        parse_url("https://jobs.lever.co/")


def test_name_tokens() -> None:
    assert name_tokens("Acme Labs") == ["acmelabs", "acme-labs", "acme"]
    assert name_tokens("Ramp") == ["ramp"]


async def test_detect_url_checks_the_board() -> None:
    routes: b.Routes = {
        f"{GH}/discord/jobs": b.greenhouse(b.GREENHOUSE_JOB),
        f"{GH}/discord": {"name": "Discord", "content": "<p>About</p>"},
    }
    async with http(routes) as h:
        found = await detect(h, "https://boards.greenhouse.io/discord")
        assert (found.ats, found.board_token, found.display_name, found.job_count) == (
            ATS.greenhouse, "discord", "Discord", 1,
        )  # fmt: skip
        with pytest.raises(NotABoard, match="Greenhouse has no board called madeup"):
            await detect(h, "https://boards.greenhouse.io/madeup")


async def test_detect_name_tries_each_ats() -> None:
    async with http({f"{AS}/ramp": b.ashby(b.ASHBY_JOB)}) as h:
        found = await detect(h, "Ramp")
        assert (found.ats, found.board_token, found.display_name) == (ATS.ashby, "ramp", "Ramp")
        with pytest.raises(NotABoard, match="No Greenhouse, .* or Recruitee board found"):
            await detect(h, "Nobody Here Inc")


async def test_workable_maps_direct_fields() -> None:
    async with http({f"{WK}/acme": b.workable(b.WORKABLE_JOB)}) as h:
        [job] = await workable.fetch(h, "acme", "Acme")
        info = await workable.board_info(h, "acme")
    assert job.source is ATS.workable and job.external_id == "A1B2C3D4E5"
    assert job.title == "Senior Backend Engineer" and job.requisition_id == "ENG-42"
    assert job.locations == ["Bengaluru, Karnataka, India", "Remote"]
    assert job.department == "Engineering" and job.employment_type == "Full-time"
    assert job.posted_at is not None and job.posted_at.tzinfo is not None
    assert str(job.apply_url).endswith("/A1B2C3D4E5/apply/")
    assert "payments API" in job.description_html and "5 years of Python" in job.description_html
    assert (info.name, info.job_count) == ("Acme", 1)


async def test_workable_builds_links_a_job_leaves_out() -> None:
    bare = {"title": "Designer", "shortcode": "ZZ9"}
    async with http({f"{WK}/acme": b.workable(bare)}) as h:
        [job] = await workable.fetch(h, "acme", "Acme")
    assert str(job.posting_url) == "https://apply.workable.com/acme/j/ZZ9/"
    assert str(job.apply_url) == "https://apply.workable.com/acme/j/ZZ9/apply/"
    assert job.locations == [] and job.posted_at is None


async def test_smartrecruiters_reads_each_posting_for_its_description() -> None:
    routes: b.Routes = {
        f"{SR}/BoschGroup/postings?": b.smartrecruiters(b.SMARTRECRUITERS_JOB),
        f"{SR}/BoschGroup/postings/744000012345678": b.SMARTRECRUITERS_DETAIL,
    }
    async with http(routes) as h:
        [job] = await smartrecruiters.fetch(h, "BoschGroup", "Bosch")
        info = await smartrecruiters.board_info(h, "BoschGroup")
    assert job.source is ATS.smartrecruiters and job.external_id == "744000012345678"
    assert job.title == "Data Engineer" and job.company_name == "Bosch Group"
    assert job.locations == ["Pune, MH, India"] and job.requisition_id == "REF-981"
    assert (job.department, job.employment_type) == ("Data", "Full-time")
    assert job.posted_at is not None and job.posted_at.year == 2026
    assert "<h3>Job Description</h3><p>Spark pipelines.</p>" in job.description_html
    assert "Additional Information" not in job.description_html  # an empty section is left out
    assert "oneclick-ui" in str(job.apply_url)
    assert (info.name, info.job_count) == ("Bosch Group", 1)


async def test_smartrecruiters_pages_through_a_long_board() -> None:
    first = [b.job(b.SMARTRECRUITERS_JOB, id=str(i)) for i in range(100)]
    second = [b.job(b.SMARTRECRUITERS_JOB, id="100")]
    seen: list[str] = []
    routes: b.Routes = {
        f"{SR}/big/postings?limit=100&offset=0": b.smartrecruiters(*first, total=101),
        f"{SR}/big/postings?limit=100&offset=100": b.smartrecruiters(*second, total=101),
        f"{SR}/big/postings/": b.SMARTRECRUITERS_DETAIL,
    }
    async with httpx.AsyncClient(transport=b.transport(routes, seen)) as h:
        jobs = await smartrecruiters.fetch(h, "big", "Big")
    assert len(jobs) == 101 and len({j.external_id for j in jobs}) == 101
    assert sum("offset=" in u for u in seen) == 2


async def test_smartrecruiters_empty_answer_is_no_board() -> None:
    """SmartRecruiters answers 200 and nothing for a company it does not know, so guessing a
    name would otherwise "find" every company there."""
    async with http({f"{SR}/nobody/postings": b.smartrecruiters()}) as h:
        with pytest.raises(BoardNotFound):
            await smartrecruiters.board_info(h, "nobody")


async def test_recruitee_maps_direct_fields_and_salary() -> None:
    async with http({"https://acme.recruitee.com/api/offers/": b.recruitee(b.RECRUITEE_JOB)}) as h:
        [job] = await recruitee.fetch(h, "acme", "Acme")
        info = await recruitee.board_info(h, "acme")
    assert job.source is ATS.recruitee and job.external_id == "1980123"
    assert job.company_name == "Acme BV" and job.title == "Frontend Engineer"
    assert job.locations == ["Amsterdam, Netherlands", "Remote"]
    assert job.employment_type == "Full-time" and job.department == "Product"
    assert job.posted_at is not None and job.posted_at.tzinfo is not None
    assert str(job.apply_url).endswith("/o/frontend-engineer/c/new")
    assert "React and TypeScript" in job.description_html and "3 years" in job.description_html
    assert job.salary is not None
    assert (job.salary.min, job.salary.max, job.salary.currency, job.salary.period) == (
        60000.0, 75000.0, "EUR", "year",
    )  # fmt: skip
    assert (info.name, info.job_count) == ("Acme BV", 1)


async def test_detect_name_finds_the_new_job_sites() -> None:
    async with http({f"{WK}/acme": b.workable(b.WORKABLE_JOB, name="Acme Inc")}) as h:
        found = await detect(h, "Acme")
    assert (found.ats, found.board_token, found.display_name) == (
        ATS.workable, "acme", "Acme Inc",
    )  # fmt: skip
    async with http({"https://acme.recruitee.com/api/offers/": b.recruitee(b.RECRUITEE_JOB)}) as h:
        found = await detect(h, "https://acme.recruitee.com/")
    assert (found.ats, found.board_token, found.job_count) == (ATS.recruitee, "acme", 1)
