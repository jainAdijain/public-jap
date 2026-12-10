"""Adding a company (I9, JOBS-10): a board URL or a company name in, (ATS, board token) out.

A URL names its ATS: boards.greenhouse.io/<token>, job-boards.greenhouse.io/<token>,
jobs.lever.co/<token>, jobs.ashbyhq.com/<token>, apply.workable.com/<token>,
jobs.smartrecruiters.com/<token> or <token>.recruitee.com (JOBS-9). A plain name is tried as a
token on every ATS. Either way the board must answer before it can be saved.

No job site lists the companies it hosts; each only answers "is there a board called X?".
So a name is turned into a few likely board names (name_tokens: "Acme Labs Inc" -> acmelabsinc,
acme-labs-inc, acmelabs, acme-labs, acme) and every (ATS, token) pair is asked at once
(find_all). Every board that answers is returned, biggest first, so a person whose name is on
two sites picks the right company instead of JAP taking whichever site it tried first.

Tokens are lower-cased, except SmartRecruiters company ids, which keep their capitals
(BoschGroup) because its API is the one that tells them apart.
"""

import asyncio
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

import httpx

from schemas.job import ATS, LABELS, supported
from sources import ADAPTERS
from sources.base import BoardNotFound, SourceChanged, SourceUnavailable, board_subdomain

TOKEN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
HOSTS: dict[str, ATS] = {
    "boards.greenhouse.io": ATS.greenhouse,
    "job-boards.greenhouse.io": ATS.greenhouse,
    "job-boards.eu.greenhouse.io": ATS.greenhouse,
    "boards-api.greenhouse.io": ATS.greenhouse,
    "jobs.lever.co": ATS.lever,
    "api.lever.co": ATS.lever,
    "jobs.ashbyhq.com": ATS.ashby,
    "api.ashbyhq.com": ATS.ashby,
    "apply.workable.com": ATS.workable,
    "jobs.smartrecruiters.com": ATS.smartrecruiters,
    "careers.smartrecruiters.com": ATS.smartrecruiters,
    "api.smartrecruiters.com": ATS.smartrecruiters,
}
# Boards that live on a subdomain of the ATS, {token}.recruitee.com (sources/base.py).
SUBDOMAINS: dict[str, ATS] = {"recruitee.com": ATS.recruitee}
KEEPS_CASE = {ATS.smartrecruiters}
# Path segments that come before the token in API-style URLs.
SKIP = {"v1", "v0", "boards", "postings", "posting-api", "job-board", "embed", "api",
        "widget", "accounts", "companies"}  # fmt: skip


# Words a company's name often carries that its board name often leaves out. Dropped from the
# end only, and never when nothing would be left ("Labs" alone stays "labs").
SUFFIXES = {
    "inc", "llc", "ltd", "limited", "gmbh", "ag", "sa", "bv", "plc", "co", "corp",
    "corporation", "company", "group", "holdings", "labs", "lab", "technologies",
    "technology", "tech", "hq", "software", "systems", "the",
}  # fmt: skip
MAX_TOKENS = 5
# Lookups at once, across every ATS. Each ATS is asked about at most MAX_TOKENS names.
PARALLEL = 8


class NotABoard(ValueError):
    """The text is neither a supported board URL nor a name any ATS knows."""


@dataclass
class Detected:
    ats: ATS
    board_token: str
    display_name: str
    job_count: int


def parse_url(text: str) -> tuple[ATS, str]:
    url = urlparse(text if "://" in text else f"https://{text}")
    host = (url.hostname or "").lower().removeprefix("www.")
    on_subdomain = board_subdomain(host)
    if on_subdomain is not None:
        return SUBDOMAINS[on_subdomain[0]], on_subdomain[1]
    ats = HOSTS.get(host)
    if ats is None:
        raise NotABoard(
            f"{host or text} is not a {supported()} board. Paste the link to the company's "
            "jobs page on one of those sites"
        )
    for_param = parse_qs(url.query).get("for")  # boards.greenhouse.io/embed/job_board?for=x
    parts = [p for p in url.path.split("/") if p and p not in SKIP]
    token = for_param[0] if for_param else (parts[0] if parts else "")
    if not TOKEN.match(token):
        raise NotABoard(f"No board name found in {text}")
    return ats, token if ats in KEEPS_CASE else token.lower()


def looks_like_url(text: str) -> bool:
    return " " not in text and ("/" in text or "." in text)


def name_tokens(name: str) -> list[str]:
    """Acme Labs -> acmelabs, acme-labs, acme: the whole name joined and hyphenated, then the
    same with common endings (Inc, Labs, Technologies) taken off, at most MAX_TOKENS."""
    words = re.findall(r"[a-z0-9]+", name.lower().replace("&", " and "))
    if words and words[0] == "the" and len(words) > 1:
        words = words[1:]
    core = list(words)
    while len(core) > 1 and core[-1] in SUFFIXES:
        core.pop()
    out: list[str] = []
    for ws in (words, core):
        out += ["".join(ws), "-".join(ws)]
    return [t for i, t in enumerate(out) if t and t not in out[:i]][:MAX_TOKENS]


def pretty(token: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[-_.]+", token) if w) or token


async def check(
    http: httpx.AsyncClient, ats: ATS, token: str, given_name: str | None = None
) -> Detected:
    """One board, asked live: it answers or NotABoard says why."""
    try:
        info = await ADAPTERS[ats].board_info(http, token)
    except BoardNotFound as exc:
        raise NotABoard(f"{LABELS[ats]} has no board called {token}") from exc
    except (SourceUnavailable, SourceChanged) as exc:
        raise NotABoard(f"{LABELS[ats]} did not answer for {token}: {exc}") from exc
    return Detected(
        ats=ats,
        board_token=token,
        display_name=info.name or given_name or pretty(token),
        job_count=info.job_count,
    )


async def find_all(http: httpx.AsyncClient, text: str) -> list[Detected]:
    """Every board a URL or a name leads to, biggest first; at most one per ATS (its first
    token that answers). A URL leads to its one board. Raises NotABoard when none answers."""
    text = text.strip()
    if not text:
        raise NotABoard("Paste a board URL or type a company name")
    if looks_like_url(text):
        ats, token = parse_url(text)
        return [await check(http, ats, token)]
    tokens = name_tokens(text)
    if not tokens:
        raise NotABoard(f"No board name found in {text}")
    candidates = [(ats, t) for ats in ATS for t in tokens]
    gate = asyncio.Semaphore(PARALLEL)

    async def ask(ats: ATS, token: str) -> Detected | NotABoard:
        async with gate:
            try:
                return await check(http, ats, token, text)
            except NotABoard as exc:
                return exc

    answers = await asyncio.gather(*(ask(a, t) for a, t in candidates))
    found: dict[ATS, Detected] = {}
    failed: list[str] = []
    for (ats, _), answer in zip(candidates, answers, strict=True):
        if isinstance(answer, Detected):
            found.setdefault(ats, answer)
        elif "did not answer" in str(answer) and LABELS[ats] not in failed:
            failed.append(LABELS[ats])
    if found:
        return sorted(found.values(), key=lambda d: -d.job_count)
    if failed:
        raise NotABoard(
            f"No board found for {text}, but {', '.join(failed)} did not answer. "
            "Try again in a minute, or paste the board URL"
        )
    raise NotABoard(f"No {supported()} board found for {text}. Paste the board URL instead")


async def detect(http: httpx.AsyncClient, text: str) -> Detected:
    """The one board a URL names, or the biggest one a name leads to."""
    return (await find_all(http, text))[0]
