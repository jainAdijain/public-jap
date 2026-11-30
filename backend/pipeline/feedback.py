"""Tester feedback (Phase 8: FB-1 to FB-4, decision 40): what is asked, when, and what is kept.

Three ways in, all one table (feedback, 0026_feedback):

- **The button** (FB-1): always in the sidebar. Free text, an optional tag.
- **Moments** (FB-2): one short question after a first step, asked once per account. A moment
  is due only when the step happened in the last week, so an account that did it long ago is
  not asked about something it has forgotten. While the first-time setup card still shows,
  "first company" waits, and an account that finishes setup is asked about that instead
  (UI-2, pipeline/setup.py). The browser decides *when* to show it (never
  while a drawer, a dialog, a field or a search is busy: frontend/src/components/Feedback.tsx);
  this file decides *whether* one is due.
- **The check-in** (FB-3): "How likely are you to recommend JAP?" once an account is a week
  old, then every week for its first five weeks and every 30 days after that.

At most one pop-up a day, moments first. The admin is never asked: it is their own service.
Closing a pop-up counts as an answer (a skipped row), so the same question does not come back.

**What is kept** (FB-4). The text the person wrote, and the context the admin needs to act on
it: the screen, the version, the trace and the person's own recent errors. The trace is
recorded in the browser with no typed text, no query strings and no ids
(frontend/src/trace.ts); here it is cut to size and scrubbed again with the log scrubber
(observability/scrub.py), ids replaced, so a mistake in the browser cannot store more. The
message itself is never logged and never sent to a model (FB-4, PRIV-2).
"""

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Application, AppUser, BoardFollow, Feedback, LogEvent
from observability.scrub import UUID_RE, scrub
from pipeline import setup

# The moments, in the order they are asked, with the question each one asks.
MOMENTS: dict[str, str] = {
    "first_company": "You followed your first company. Was that easy to do?",
    "setup_done": "You finished setting up JAP. Was it clear what to do?",
    "first_draft": "JAP drafted your first application. How did the draft look?",
    "first_sent": "Your first application went out. How did sending it go?",
}
CHECKIN = "checkin"
CHECKIN_QUESTION = "How likely are you to recommend JAP to a friend?"

# A moment older than this is not asked about.
MOMENT_FRESH = timedelta(days=7)
# The check-in: first at a week old, weekly until EARLY_WEEKS, then every LATER.
CHECKIN_FIRST = timedelta(days=7)
EARLY = timedelta(days=35)
CHECKIN_EARLY = timedelta(days=7)
CHECKIN_LATER = timedelta(days=30)
# At most one pop-up (moment or check-in) in this long.
ONE_A_DAY = timedelta(hours=20)
# The person's own warnings and errors this far back go with what they write.
RECENT_ERRORS = timedelta(minutes=15)

TRACE_MAX = 25
TRACE_KINDS = {"view", "click", "api"}
TRACE_TEXT_MAX = 120
LONG_NUMBER_RE = re.compile(r"\b\d{5,}\b")
LINK_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
DRAFTED = ("ready_for_review", "applying", "applied", "needs_input")


@dataclass(frozen=True)
class Due:
    kind: str  # moment or checkin
    prompt: str
    question: str


def _clean(text: Any, limit: int = TRACE_TEXT_MAX) -> str:
    out = scrub(str(text or ""))[:limit]
    out = UUID_RE.sub("{id}", out)
    out = LINK_RE.sub("[LINK]", out)
    return LONG_NUMBER_RE.sub("{n}", out)


def clean_trace(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The browser's trace, cut to its last TRACE_MAX steps of known kinds, every text
    scrubbed, every id and long number replaced, and every link (a profile URL on a button)
    taken out."""
    out: list[dict[str, Any]] = []
    for item in items[-TRACE_MAX:]:
        kind = str(item.get("kind", ""))
        if kind not in TRACE_KINDS:
            continue
        step: dict[str, Any] = {"at": _clean(item.get("at"), 40), "kind": kind}
        step["what"] = _clean(item.get("what"))
        status = item.get("status")
        if isinstance(status, int) and 0 <= status < 1000:
            step["status"] = status
        rid = item.get("rid")
        if isinstance(rid, str) and rid:
            step["rid"] = re.sub(r"[^A-Za-z0-9-]", "", rid)[:64]
        out.append(step)
    return out


def clean_page(page: str) -> str:
    """The screen the person was on: its name, never what follows it."""
    return _clean(re.split(r"[?&/]", page.lstrip("#"), maxsplit=1)[0], 40)


async def recent_errors(
    session: AsyncSession, user_id: uuid.UUID, now: datetime | None = None
) -> list[dict[str, Any]]:
    """The request ids and event names of this account's own warnings and errors in the
    last RECENT_ERRORS, newest first. Not the lines themselves: the admin opens them in Logs."""
    since = (now or datetime.now(UTC)) - RECENT_ERRORS
    rows = await session.execute(
        select(LogEvent.created_at, LogEvent.level, LogEvent.event, LogEvent.request_id)
        .where(
            LogEvent.user_id == user_id,
            LogEvent.level.in_(("warning", "error", "critical")),
            LogEvent.created_at >= since,
        )
        .order_by(LogEvent.created_at.desc())
        .limit(10)
    )
    return [
        {"at": at.isoformat(), "level": level, "event": name, "rid": rid or ""}
        for at, level, name, rid in rows
    ]


async def _first(session: AsyncSession, column: Any, *where: Any) -> datetime | None:
    found: datetime | None = await session.scalar(select(func.min(column)).where(*where))
    return found


async def due(session: AsyncSession, user: AppUser, now: datetime | None = None) -> Due | None:
    """The one pop-up this account should see next, or None. Runs as the user, so every
    read below is of their own rows."""
    if user.is_admin:
        return None
    now = now or datetime.now(UTC)
    asked = {
        (kind, prompt): at
        for kind, prompt, at in await session.execute(
            select(Feedback.kind, Feedback.prompt, func.max(Feedback.created_at))
            .where(Feedback.user_id == user.id, Feedback.kind.in_(("moment", CHECKIN)))
            .group_by(Feedback.kind, Feedback.prompt)
        )
    }
    if any(at >= now - ONE_A_DAY for at in asked.values()):
        return None
    firsts = {
        "first_company": await _first(
            session, BoardFollow.created_at, BoardFollow.user_id == user.id
        ),
        "first_draft": await _first(
            session,
            Application.created_at,
            Application.user_id == user.id,
            Application.status.in_(DRAFTED),
        ),
        "first_sent": await _first(
            session,
            Application.submitted_at,
            Application.user_id == user.id,
            Application.status == "applied",
        ),
    }
    # UI-2: while the setup card still shows, "first company" waits; an account that
    # finished setup is asked about setup instead, once (pipeline/setup.py).
    if user.setup_outcome not in (setup.SKIPPED, setup.BEFORE):
        firsts["first_company"] = None
    firsts["setup_done"] = user.setup_ended_at if user.setup_outcome == setup.DONE else None
    for key, question in MOMENTS.items():
        at = firsts[key]
        if ("moment", key) not in asked and at is not None and at >= now - MOMENT_FRESH:
            return Due("moment", key, question)
    age = now - user.created_at
    if age < CHECKIN_FIRST:
        return None
    last = asked.get((CHECKIN, CHECKIN))
    every = CHECKIN_EARLY if age < EARLY else CHECKIN_LATER
    if last is None or last <= now - every:
        return Due(CHECKIN, CHECKIN, CHECKIN_QUESTION)
    return None
