"""The company list behind "Add a company" (JOBS-10): suggestions as you type, and the job
that fills the starter list.

No job site publishes the companies it hosts. Greenhouse, Lever, Ashby, Workable,
SmartRecruiters and Recruitee each answer only "is there a board called X?". So JAP keeps
its own list, in watched_board, which is shared by every account already: a row says which
job site a company's board is on, never who follows it (board_follow, private to each
account, says that).

What the list holds, and who sees it:

- the starter list, found by this module's job from a file of company names
  (seed/directory.txt, `make directory`): origin 'directory', listed, followed by nobody,
  so never fetched until someone adds it;
- seed/companies.yaml (origin 'seed'), listed;
- every board an account adds. It is suggested to everyone only once two or more accounts
  have followed it (fetch_board marks it listed at its next read), so a company only one
  person follows never shows up in someone else's suggestions.

An account always sees its own boards among its suggestions, marked as already followed.
A suggestion carries the company, its job site and its job count at the last read: nothing
about other accounts. Suggestions read only the database, so typing never calls a job site;
the live lookup across all six (sources/detect.find_all) is a separate, explicit step.
"""

import argparse
import asyncio
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import and_, case, func, literal, literal_column, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from database import tenant
from database.models import BoardFollow, WatchedBoard
from database.seed import SEED_DIR
from database.session import get_sessionmaker
from sources import base
from sources.detect import Detected, NotABoard, find_all

MIN_QUERY = 2
LIMIT = 8
NAMES_FILE = "directory.txt"
# Seconds between two names in the starter-list job: every name asks six sites up to five
# times each, and the job sites are not ours to hammer.
PAUSE = 1.0


@dataclass
class Suggestion:
    board: WatchedBoard
    following: bool


def _like(text: str) -> str:
    """text with LIKE's wildcards escaped (the default escape character is a backslash)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def suggest(session: AsyncSession, user_id: uuid.UUID, q: str) -> list[Suggestion]:
    """Companies whose name, or one of its words, starts with q: the listed ones and my own.
    Names that start with q come first, then the bigger boards."""
    q = " ".join(q.lower().split())
    if len(q) < MIN_QUERY:
        return []
    name = func.lower(WatchedBoard.display_name)
    starts = name.like(_like(q) + "%")
    token = "".join(ch for ch in q if ch.isalnum())
    matches = or_(
        starts,
        name.like("% " + _like(q) + "%"),
        WatchedBoard.board_token.like(_like(token) + "%") if token else literal(False),
    )
    mine = (
        select(BoardFollow.board_id, BoardFollow.active)
        .where(BoardFollow.user_id == user_id)
        .subquery()
    )
    rows = await session.execute(
        select(WatchedBoard, mine.c.active)
        .outerjoin(mine, mine.c.board_id == WatchedBoard.id)
        .where(
            matches,
            or_(
                mine.c.board_id.is_not(None),
                and_(
                    WatchedBoard.listed,
                    WatchedBoard.origin != "demo",
                    WatchedBoard.last_ok.is_not(False),
                ),
            ),
        )
        .order_by(
            case((starts, 0), else_=1),
            WatchedBoard.job_count.desc().nulls_last(),
            WatchedBoard.display_name,
        )
        .limit(LIMIT)
    )
    return [Suggestion(board=b, following=bool(active)) for b, active in rows.all()]


async def record(session: AsyncSession, found: list[Detected]) -> int:
    """Boards the starter-list job found: new ones are added, listed and followed by nobody;
    ones JAP knows already get today's job count. Returns how many were new."""
    now = datetime.now(UTC)
    new = 0
    for d in found:
        stmt = insert(WatchedBoard).values(
            ats=d.ats.value,
            board_token=d.board_token,
            display_name=d.display_name,
            origin="directory",
            active=False,
            listed=True,
            job_count=d.job_count,
            last_checked_at=now,
            last_ok=True,
        )
        added = await session.scalar(
            stmt.on_conflict_do_update(
                index_elements=["ats", "board_token"],
                set_={
                    "job_count": d.job_count,
                    "last_checked_at": now,
                    "last_ok": True,
                    "listed": True,
                },
            ).returning(literal_column("xmax = 0"))  # true for an insert, false for an update
        )
        new += 1 if added else 0
    await session.commit()
    return new


def read_names(path: Path) -> list[str]:
    """One company name a line; blank lines and # comments are skipped, repeats dropped."""
    names: list[str] = []
    for line in path.read_text().splitlines():
        name = line.split("#", 1)[0].strip()
        if name and name.lower() not in {n.lower() for n in names}:
            names.append(name)
    return names


@dataclass
class Summary:
    names: int = 0
    found: int = 0  # names that led to at least one board
    boards: int = 0
    new: int = 0
    missing: list[str] | None = None


async def build(names: list[str], pause: float = PAUSE) -> Summary:
    """Look every name up on all six job sites and keep what answers. Runs as the service:
    the list is shared, and nothing here belongs to an account."""
    out = Summary(names=len(names), missing=[])
    with tenant.as_system():
        async with base.client() as http:
            for i, name in enumerate(names):
                if i and pause:
                    await asyncio.sleep(pause)
                try:
                    found = await find_all(http, name)
                except (NotABoard, httpx.HTTPError):
                    assert out.missing is not None
                    out.missing.append(name)
                    continue
                async with get_sessionmaker()() as session:
                    out.new += await record(session, found)
                out.found += 1
                out.boards += len(found)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fill the company list Add a company suggests")
    parser.add_argument("file", nargs="?", default=str(SEED_DIR / NAMES_FILE))
    parser.add_argument("--pause", type=float, default=PAUSE)
    args = parser.parse_args(argv)
    names = read_names(Path(args.file))
    summary = asyncio.run(build(names, args.pause))
    print(
        f"Checked {summary.names} names: {summary.found} found on a job site, "
        f"{summary.boards} boards ({summary.new} new)"
    )
    if summary.missing:
        print("Not found: " + ", ".join(summary.missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
