"""Adding a company by name (JOBS-10): the live lookup across every job site, JAP's own
company list, the suggestions it gives as a person types, and the starter-list job."""

import uuid
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest

from database import tenant
from functions.fetch_board import fetch_step
from pipeline import directory
from schemas.job import ATS
from sources.detect import NotABoard, find_all, name_tokens
from tests import boards as b

GH = "https://boards-api.greenhouse.io/v1/boards"
AS = "https://api.ashbyhq.com/posting-api/job-board"
WK = "https://apply.workable.com/api/v1/widget/accounts"


def http(routes: b.Routes) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=b.transport(routes))


def _add(
    sql: psycopg.Connection[Any],
    name: str,
    *,
    ats: str = "greenhouse",
    token: str | None = None,
    origin: str = "directory",
    listed: bool = True,
    jobs: int | None = 10,
    last_ok: bool | None = True,
) -> uuid.UUID:
    row = sql.execute(
        "INSERT INTO watched_board (ats, board_token, display_name, origin, active, listed,"
        " job_count, last_ok) VALUES (%s, %s, %s, %s, false, %s, %s, %s) RETURNING id",
        (ats, token or name.lower().replace(" ", ""), name, origin, listed, jobs, last_ok),
    ).fetchone()
    assert row is not None
    return uuid.UUID(str(row[0]))


def _follow(sql: psycopg.Connection[Any], user_id: uuid.UUID, board_id: uuid.UUID) -> None:
    sql.execute(
        "INSERT INTO board_follow (user_id, board_id, active) VALUES (%s, %s, true)",
        (user_id, board_id),
    )
    sql.execute("UPDATE watched_board SET active = true WHERE id = %s", (board_id,))


def test_a_name_is_tried_with_and_without_its_common_endings() -> None:
    assert name_tokens("Acme Labs") == ["acmelabs", "acme-labs", "acme"]
    assert name_tokens("Novo Nordisk") == ["novonordisk", "novo-nordisk"]
    assert name_tokens("The Browser Company of New York")[:2] == [
        "browsercompanyofnewyork", "browser-company-of-new-york",
    ]  # fmt: skip
    assert name_tokens("Labs") == ["labs"]  # an ending alone is the name
    assert len(name_tokens("Acme Data Systems Technologies Inc")) <= 5


async def test_a_name_on_two_job_sites_returns_both_biggest_first() -> None:
    routes: b.Routes = {
        f"{WK}/ramp": b.workable(b.WORKABLE_JOB, name="Ramp Network"),
        f"{AS}/ramp": b.ashby(b.ASHBY_JOB, b.job(b.ASHBY_JOB, id="second")),
    }
    async with http(routes) as h:
        found = await find_all(h, "Ramp")
        assert [(d.ats, d.display_name, d.job_count) for d in found] == [
            (ATS.ashby, "Ramp", 2), (ATS.workable, "Ramp Network", 1),
        ]  # fmt: skip
        with pytest.raises(NotABoard, match="No Greenhouse, .* board found for Nobody"):
            await find_all(h, "Nobody")


async def test_a_job_site_that_does_not_answer_is_named() -> None:
    async with http({f"{GH}/ramp": 503}) as h:
        with pytest.raises(NotABoard, match="Greenhouse did not answer"):
            await find_all(h, "Ramp")


async def test_lookup_returns_every_board_and_saves_nothing(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    b.fake_boards(
        monkeypatch,
        {f"{WK}/ramp": b.workable(b.WORKABLE_JOB, name="Ramp Network"),
         f"{AS}/ramp": b.ashby(b.ASHBY_JOB)},
    )  # fmt: skip
    found = await api.post("/api/boards/lookup", json={"text": "Ramp"})
    assert found.status_code == 200
    assert {(d["ats"], d["display_name"]) for d in found.json()} == {
        ("ashby", "Ramp"), ("workable", "Ramp Network"),
    }  # fmt: skip
    missing = await api.post("/api/boards/lookup", json={"text": "zzz"})
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "not_a_board"
    assert (await api.get("/api/boards")).json() == []


async def test_suggestions_come_from_the_shared_list_and_my_own_boards(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any], owner: uuid.UUID, other_id: uuid.UUID
) -> None:
    _add(sql, "Notion", ats="ashby", jobs=93)
    _add(sql, "Nothing", jobs=27)
    _add(sql, "Novo Nordisk", ats="smartrecruiters", token="NovoNordisk", jobs=310)
    _add(sql, "Air Nomads", jobs=5)  # a word of the name starts with the query
    _follow(sql, other_id, _add(sql, "Nomadic", origin="user", listed=False))  # theirs alone
    _follow(sql, owner, _add(sql, "Northwind", origin="user", listed=False, jobs=None))
    _add(sql, "Noisy Demo", origin="demo")
    _add(sql, "Nowhere", last_ok=False)  # its board stopped answering
    rows = (await api.get("/api/boards/suggest", params={"q": "NO"})).json()
    assert [r["display_name"] for r in rows] == [
        "Novo Nordisk", "Notion", "Nothing", "Northwind", "Air Nomads",
    ]  # fmt: skip
    assert [r["already_watched"] for r in rows] == [False, False, False, True, False]
    # Nothing about who else follows a company.
    assert set(rows[0]) == {
        "ats", "board_token", "display_name", "job_count", "last_checked_at", "already_watched",
    }  # fmt: skip
    assert (await api.get("/api/boards/suggest", params={"q": "n"})).json() == []
    assert (await api.get("/api/boards/suggest", params={"q": "%%"})).json() == []


async def test_typing_never_calls_a_job_site(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    b.fake_boards(monkeypatch, {}, seen)
    _add(sql, "Stripe")
    rows = (await api.get("/api/boards/suggest", params={"q": "str"})).json()
    assert [r["display_name"] for r in rows] == ["Stripe"] and seen == []


async def test_a_picked_suggestion_is_checked_live_before_it_is_followed(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    b.fake_boards(monkeypatch, {f"{AS}/notion": b.ashby(b.ASHBY_JOB)})
    ok = await api.post("/api/boards/check", json={"ats": "ashby", "board_token": "notion"})
    assert ok.status_code == 200 and ok.json()["job_count"] == 1
    gone = await api.post("/api/boards/check", json={"ats": "lever", "board_token": "notion"})
    assert gone.status_code == 422 and "Lever has no board called notion" in str(gone.json())
    added = await api.post(
        "/api/boards",
        json={"ats": "ashby", "board_token": "notion", "display_name": "Notion", "job_count": 1},
    )
    assert added.status_code == 201 and added.json()["job_count"] == 1


async def test_a_board_two_accounts_follow_is_suggested_to_everyone(
    db: str,
    sql: psycopg.Connection[Any],
    owner: uuid.UUID,
    other_id: uuid.UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    b.fake_boards(monkeypatch, {f"{GH}/acme/jobs": b.greenhouse(b.GREENHOUSE_JOB)})
    board = _add(sql, "Acme", origin="user", listed=False, jobs=None)
    _follow(sql, owner, board)
    with tenant.as_system():  # as fetch-board runs (no user_id on its event)
        await fetch_step(str(board))
    row = sql.execute("SELECT listed, job_count FROM watched_board WHERE id = %s", (board,))
    assert row.fetchone() == (False, 1)  # one follower: still nobody else's suggestion
    _follow(sql, other_id, board)
    sql.execute("UPDATE watched_board SET last_checked_at = NULL WHERE id = %s", (board,))
    with tenant.as_system():
        await fetch_step(str(board))
    row = sql.execute("SELECT listed FROM watched_board WHERE id = %s", (board,))
    assert row.fetchone() == (True,)


async def test_the_starter_list_job_adds_listed_boards_nobody_follows(
    db: str, sql: psycopg.Connection[Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    names = tmp_path / "directory.txt"
    names.write_text("# starter list\nRamp\n\nramp  # a repeat\nNobody Here\n")
    assert directory.read_names(names) == ["Ramp", "Nobody Here"]
    routes: b.Routes = {f"{AS}/ramp": b.ashby(b.ASHBY_JOB)}
    b.fake_boards(monkeypatch, routes)
    first = await directory.build(directory.read_names(names), pause=0)
    assert (first.found, first.boards, first.new, first.missing) == (1, 1, 1, ["Nobody Here"])
    row = sql.execute(
        "SELECT ats, board_token, origin, active, listed, job_count FROM watched_board"
    ).fetchall()
    assert row == [("ashby", "ramp", "directory", False, True, 1)]
    routes[f"{AS}/ramp"] = b.ashby(b.ASHBY_JOB, b.job(b.ASHBY_JOB, id="second"))
    again = await directory.build(["Ramp"], pause=0)
    assert again.new == 0
    count = sql.execute("SELECT job_count FROM watched_board").fetchone()
    assert count == (2,)
    assert sql.execute("SELECT count(*) FROM board_follow").fetchone() == (0,)
