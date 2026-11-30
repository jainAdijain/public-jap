"""The first-time setup walkthrough (UI-2): the card on Jobs, its steps read from the
account's own data, put away once per account, and how it fits with the feedback pop-ups.
Each test is named for the rule it proves."""

import uuid
from typing import Any

import httpx
import psycopg

from tests.test_feedback import _follow, _next

NOTHING = {"resume": False, "skills": False, "roles": False, "company": False, "search": False}


async def _setup(client: httpx.AsyncClient) -> dict[str, Any]:
    resp = await client.get("/api/setup")
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def _resume(sql: psycopg.Connection[Any], user_id: uuid.UUID) -> None:
    sql.execute(
        "INSERT INTO resume_version (user_id, file_path, file_sha256, original_name, mime,"
        " is_active) VALUES (%s, 'x.pdf', repeat('0', 64), 'x.pdf', 'application/pdf', true)",
        (user_id,),
    )


def _profile(sql: psycopg.Connection[Any], user_id: uuid.UUID, **values: list[str]) -> None:
    cols = ", ".join(values)
    marks = ", ".join(["%s"] * len(values))
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in values)
    sql.execute(
        f"INSERT INTO profile (user_id, {cols}) VALUES (%s, {marks})"
        f" ON CONFLICT (user_id) DO UPDATE SET {sets}",
        (user_id, *values.values()),
    )


def _search(sql: psycopg.Connection[Any], user_id: uuid.UUID, minutes_ago: int = 0) -> None:
    sql.execute(
        "INSERT INTO run (user_id, trigger, mode, status, started_at, ended_at)"
        " VALUES (%s, 'manual', 'find_only', 'succeeded',"
        " now() - make_interval(mins => %s), now() - make_interval(mins => %s))",
        (user_id, minutes_ago + 1, minutes_ago),
    )


def _everything(sql: psycopg.Connection[Any], user_id: uuid.UUID, resume: bool = True) -> None:
    if resume:
        _resume(sql, user_id)
    _profile(sql, user_id, must_have_skills=["python"], target_roles=["Platform Engineer"])
    _follow(sql, user_id)
    _search(sql, user_id)


async def test_a_new_account_sees_setup_and_each_step_ticks_from_its_own_data(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    assert await _setup(other) == {"show": True, "outcome": None, "steps": NOTHING}
    _resume(sql, other_id)
    _profile(sql, other_id, nice_to_have_skills=["sql"])
    _profile(sql, other_id, target_roles=["Data Engineer"])
    # A search that finished before any company was followed had nothing to look at.
    _search(sql, other_id, minutes_ago=60)
    steps = (await _setup(other))["steps"]
    assert steps == {**NOTHING, "resume": True, "skills": True, "roles": True}
    _follow(sql, other_id)
    assert (await _setup(other))["steps"]["company"] is True
    assert (await _setup(other))["steps"]["search"] is False
    _search(sql, other_id)
    body = await _setup(other)
    assert body["show"] is True  # finished, but still showing until the card says so
    assert all(body["steps"].values())


async def test_each_account_sees_only_its_own_setup_steps(
    other: httpx.AsyncClient, other_id: uuid.UUID, owner: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _everything(sql, owner)
    assert (await _setup(other))["steps"] == NOTHING


async def test_setup_is_done_only_when_every_step_is_and_then_never_shows_again(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _resume(sql, other_id)
    early = await other.post("/api/setup", json={"outcome": "done"})
    assert early.status_code == 409
    assert early.json()["error"]["code"] == "not_finished"
    assert (await _setup(other))["show"] is True

    _everything(sql, other_id, resume=False)
    done = await other.post("/api/setup", json={"outcome": "done"})
    assert done.status_code == 200, done.text
    assert (done.json()["show"], done.json()["outcome"]) == (False, "done")
    # Another tab skipping afterwards keeps the first outcome.
    again = await other.post("/api/setup", json={"outcome": "skipped"})
    assert again.json()["outcome"] == "done"
    ended = sql.execute(
        "SELECT setup_outcome, setup_ended_at IS NOT NULL FROM app_user WHERE id = %s",
        (other_id,),
    ).fetchone()
    assert ended == ("done", True)


async def test_skipping_puts_setup_away_for_good_at_any_step(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    resp = await other.post("/api/setup", json={"outcome": "skipped"})
    assert resp.status_code == 200, resp.text
    body = await _setup(other)
    assert (body["show"], body["outcome"]) == (False, "skipped")
    assert (await other.post("/api/setup", json={"outcome": "before"})).status_code == 422


async def test_the_admin_never_sees_setup(api: httpx.AsyncClient) -> None:
    assert (await _setup(api))["show"] is False


async def test_setup_needs_a_signed_in_account(anon: httpx.AsyncClient) -> None:
    assert (await anon.get("/api/setup")).status_code == 401
    assert (await anon.post("/api/setup", json={"outcome": "skipped"})).status_code == 401


async def test_first_company_waits_while_setup_shows_and_finishing_asks_about_setup_instead(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _everything(sql, other_id)
    # The card still shows: the "first company" question waits.
    assert (await _next(other))["kind"] is None
    await other.post("/api/setup", json={"outcome": "done"})
    due = await _next(other)
    assert (due["kind"], due["prompt"]) == ("moment", "setup_done")
    sent = await other.post(
        "/api/feedback", json={"kind": "moment", "prompt": "setup_done", "thumbs": "up"}
    )
    assert sent.status_code == 201
    sql.execute(
        "UPDATE feedback SET created_at = now() - interval '2 days' WHERE user_id = %s",
        (other_id,),
    )
    # Finishing setup took the place of "first company": it is not asked as well.
    assert (await _next(other))["kind"] is None


async def test_skipping_setup_gives_first_company_back(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _follow(sql, other_id)
    assert (await _next(other))["kind"] is None
    await other.post("/api/setup", json={"outcome": "skipped"})
    assert (await _next(other))["prompt"] == "first_company"
