"""Tester feedback (Phase 8: FB-1 to FB-4): the sidebar button, the pop-ups at good moments,
the check-in, and the admin's Feedback page. Each test is named for the rule it proves."""

import logging
import uuid
from typing import Any

import httpx
import psycopg
import pytest

from tests.conftest import OTHER_EMAIL
from tests.test_apply import _listing

SECRET_SENTENCE = "the drawer froze when I pressed Approve"


def _rows(sql: psycopg.Connection[Any], user_id: uuid.UUID) -> list[tuple[Any, ...]]:
    return sql.execute(
        "SELECT kind, prompt, skipped, message, page, app_version, trace, errors, tag, status"
        " FROM feedback WHERE user_id = %s ORDER BY created_at",
        (user_id,),
    ).fetchall()


def _follow(sql: psycopg.Connection[Any], user_id: uuid.UUID, days_ago: int = 0) -> None:
    board = sql.execute(
        "INSERT INTO watched_board (ats, board_token, display_name, origin)"
        " VALUES ('greenhouse', 'acme', 'Acme', 'user')"
        " ON CONFLICT (ats, board_token) DO UPDATE SET active = true RETURNING id"
    ).fetchone()
    assert board is not None
    sql.execute(
        "INSERT INTO board_follow (user_id, board_id, created_at)"
        " VALUES (%s, %s, now() - make_interval(days => %s))",
        (user_id, board[0], days_ago),
    )


def _setup(sql: psycopg.Connection[Any], user_id: uuid.UUID, outcome: str) -> None:
    """The account's first-time setup card put away (UI-2): skipped, done or before."""
    sql.execute(
        "UPDATE app_user SET setup_outcome = %s, setup_ended_at = now() WHERE id = %s",
        (outcome, user_id),
    )


def _drafted(sql: psycopg.Connection[Any], user_id: uuid.UUID, status: str) -> None:
    listing = _listing(sql)
    resume = sql.execute(
        "INSERT INTO resume_version (user_id, file_path, file_sha256, original_name, mime,"
        " is_active) VALUES (%s, 'x.pdf', repeat('0', 64), 'x.pdf', 'application/pdf', true)"
        " RETURNING id",
        (user_id,),
    ).fetchone()
    assert resume is not None
    sql.execute(
        "INSERT INTO application (user_id, listing_id, posting_id, resume_version_id, mode,"
        " status, submitted_at) SELECT %s, %s, primary_posting_id, %s, 'review', %s,"
        " CASE WHEN %s = 'applied' THEN now() END FROM listing WHERE id = %s",
        (user_id, listing, resume[0], status, status, listing),
    )


def _age(sql: psycopg.Connection[Any], user_id: uuid.UUID, days: int) -> None:
    sql.execute(
        "UPDATE app_user SET created_at = now() - make_interval(days => %s) WHERE id = %s",
        (days, user_id),
    )


def _asked_days_ago(sql: psycopg.Connection[Any], user_id: uuid.UUID, days: int) -> None:
    sql.execute(
        "UPDATE feedback SET created_at = now() - make_interval(days => %s) WHERE user_id = %s",
        (days, user_id),
    )


async def _next(client: httpx.AsyncClient) -> dict[str, Any]:
    resp = await client.get("/api/feedback/next")
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


# FB-1: the button -------------------------------------------------------------------------


async def test_the_button_keeps_what_i_wrote_with_the_screen_version_and_trace(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    sql.execute(
        "INSERT INTO log_event (level, event, message, logger, user_id, request_id)"
        " VALUES ('error', 'apply.failed', 'x', 'jap', %s, 'req-123')",
        (other_id,),
    )
    trace = [
        {"at": "2026-11-30T06:00:00Z", "kind": "view", "what": "jobs"},
        {"at": "2026-11-30T06:00:01Z", "kind": "click", "what": "Approve for me@example.com"},
        {"at": "2026-11-30T06:00:01Z", "kind": "click", "what": "https://linkedin.com/in/me"},
        {
            "at": "2026-11-30T06:00:02Z",
            "kind": "api",
            "what": "POST /api/applications/1b4e28ba-2fa1-11d2-883f-0016d3cca427/approve",
            "status": 500,
            "rid": "req-123",
        },
    ]
    resp = await other.post(
        "/api/feedback",
        json={"kind": "button", "tag": "bug", "message": f"  {SECRET_SENTENCE}  ",
              "page": "#jobs?q=acme", "trace": trace},
    )  # fmt: skip
    assert resp.status_code == 201, resp.text
    [(kind, prompt, skipped, message, page, version, kept, errors, tag, status)] = _rows(
        sql, other_id
    )
    from main import app

    assert (kind, prompt, skipped, tag, status) == ("button", "", False, "bug", "new")
    assert message == SECRET_SENTENCE
    assert page == "jobs"  # the screen, never its query
    assert version == app.version
    assert [s["kind"] for s in kept] == ["view", "click", "click", "api"]
    assert "me@example.com" not in str(kept) and "[EMAIL]" in kept[1]["what"]
    assert kept[2]["what"] == "[LINK]"
    assert kept[3]["what"] == "POST /api/applications/{id}/approve"
    assert kept[3]["status"] == 500 and kept[3]["rid"] == "req-123"
    assert [(e["event"], e["rid"]) for e in errors] == [("apply.failed", "req-123")]


async def test_what_a_tester_writes_is_never_logged(
    other: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        resp = await other.post(
            "/api/feedback", json={"kind": "button", "message": SECRET_SENTENCE}
        )
    assert resp.status_code == 201
    assert "feedback.sent" in str([getattr(r, "event", "") for r in caplog.records])
    assert SECRET_SENTENCE not in caplog.text
    assert all(SECRET_SENTENCE not in str(getattr(r, "fields", "")) for r in caplog.records)


async def test_an_empty_or_unknown_entry_is_refused(other: httpx.AsyncClient) -> None:
    assert (await other.post("/api/feedback", json={"kind": "button"})).status_code == 422
    bad = await other.post(
        "/api/feedback", json={"kind": "moment", "prompt": "nope", "thumbs": "up"}
    )
    assert bad.status_code == 422
    assert (await other.post("/api/feedback", json={"kind": "checkin"})).status_code == 422
    assert (
        await other.post("/api/feedback", json={"kind": "checkin", "score": 11})
    ).status_code == 422


# FB-2: moments ---------------------------------------------------------------------------


async def test_a_moment_is_asked_once_after_a_fresh_first_step_and_not_again(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _setup(sql, other_id, "skipped")
    assert await _next(other) == {"kind": None, "prompt": "", "question": ""}
    _follow(sql, other_id)
    due = await _next(other)
    assert (due["kind"], due["prompt"]) == ("moment", "first_company")
    assert due["question"]

    sent = await other.post(
        "/api/feedback", json={"kind": "moment", "prompt": "first_company", "skipped": True}
    )
    assert sent.status_code == 201
    # Closing counts as asked; a second answer from another tab keeps the first.
    again = await other.post(
        "/api/feedback", json={"kind": "moment", "prompt": "first_company", "thumbs": "up"}
    )
    assert again.status_code == 201
    assert [(r[0], r[1], r[2]) for r in _rows(sql, other_id)] == [("moment", "first_company", True)]
    _asked_days_ago(sql, other_id, 2)
    assert (await _next(other))["kind"] is None


async def test_moments_come_in_order_at_most_one_a_day(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _setup(sql, other_id, "skipped")
    _follow(sql, other_id)
    _drafted(sql, other_id, "applied")
    assert (await _next(other))["prompt"] == "first_company"
    await other.post(
        "/api/feedback", json={"kind": "moment", "prompt": "first_company", "thumbs": "up"}
    )
    assert (await _next(other))["kind"] is None  # one pop-up a day
    _asked_days_ago(sql, other_id, 1)
    assert (await _next(other))["prompt"] == "first_draft"
    draft = {"kind": "moment", "prompt": "first_draft", "thumbs": "down", "message": "long"}
    await other.post("/api/feedback", json=draft)
    _asked_days_ago(sql, other_id, 1)
    assert (await _next(other))["prompt"] == "first_sent"


async def test_an_old_first_step_is_not_asked_about(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _follow(sql, other_id, days_ago=30)
    assert (await _next(other))["kind"] is None


async def test_the_admin_is_never_asked(
    api: httpx.AsyncClient, owner: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _follow(sql, owner)
    _age(sql, owner, 60)
    assert (await _next(api))["kind"] is None


# FB-3: the check-in ------------------------------------------------------------------------


async def test_the_check_in_comes_at_a_week_then_weekly_then_monthly(
    other: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    _age(sql, other_id, 6)
    assert (await _next(other))["kind"] is None
    _age(sql, other_id, 8)
    due = await _next(other)
    assert (due["kind"], due["prompt"]) == ("checkin", "checkin")
    assert "recommend" in due["question"]
    resp = await other.post(
        "/api/feedback", json={"kind": "checkin", "score": 9, "message": "nice"}
    )
    assert resp.status_code == 201
    assert (await _next(other))["kind"] is None
    _asked_days_ago(sql, other_id, 6)
    assert (await _next(other))["kind"] is None
    _asked_days_ago(sql, other_id, 7)
    assert (await _next(other))["kind"] == "checkin"  # weekly in the first five weeks
    # Skipping counts as asked.
    await other.post("/api/feedback", json={"kind": "checkin", "skipped": True})
    assert (await _next(other))["kind"] is None
    _age(sql, other_id, 40)
    _asked_days_ago(sql, other_id, 10)
    assert (await _next(other))["kind"] is None  # monthly after that
    _asked_days_ago(sql, other_id, 30)
    assert (await _next(other))["kind"] == "checkin"


# FB-4: the admin's page ---------------------------------------------------------------------


async def test_the_admin_reads_every_entry_with_its_context_and_marks_it_done(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    other: httpx.AsyncClient,
    other_id: uuid.UUID,
) -> None:
    trace = [{"kind": "view", "what": "settings"}]
    note = {"kind": "button", "message": SECRET_SENTENCE, "page": "settings", "trace": trace}
    await other.post("/api/feedback", json=note)
    await other.post("/api/feedback", json={"kind": "checkin", "score": 10})
    await other.post(
        "/api/feedback", json={"kind": "moment", "prompt": "first_sent", "skipped": True}
    )

    resp = await admin_api.get("/api/admin/feedback")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert [e["kind"] for e in body["entries"]] == ["checkin", "button"]  # closed pop-ups hidden
    button = body["entries"][1]
    assert button["email"] == OTHER_EMAIL and button["user_id"] == str(other_id)
    assert button["message"] == SECRET_SENTENCE and button["page"] == "settings"
    assert button["trace"][0]["what"] == "settings" and button["app_version"]
    assert body["new"] == 2
    assert body["weeks"][0]["answers"] == 1 and body["weeks"][0]["average"] == 10
    assert body["weeks"][0]["nps"] == 100
    with_skipped = (await admin_api.get("/api/admin/feedback", params={"skipped": True})).json()
    assert len(with_skipped["entries"]) == 3
    only = (await admin_api.get("/api/admin/feedback", params={"kind": "button"})).json()
    assert [e["kind"] for e in only["entries"]] == ["button"]

    done = await admin_api.put(f"/api/admin/feedback/{button['id']}", json={"status": "done"})
    assert done.status_code == 200 and done.json()["status"] == "done"
    assert (await admin_api.get("/api/admin/feedback")).json()["new"] == 1
    assert (await admin_api.get("/api/admin/feedback", params={"status": "done"})).json()[
        "entries"
    ][0]["id"] == button["id"]


async def test_only_the_admin_reads_feedback_and_each_account_writes_only_its_own(
    api: httpx.AsyncClient, other: httpx.AsyncClient, other_id: uuid.UUID, owner: uuid.UUID,
    sql: psycopg.Connection[Any],
) -> None:  # fmt: skip
    await api.post("/api/feedback", json={"kind": "button", "message": "the admin's own note"})
    await other.post("/api/feedback", json={"kind": "button", "message": "mine"})
    assert (await other.get("/api/admin/feedback")).status_code == 404
    owned = sql.execute("SELECT user_id, message FROM feedback ORDER BY message").fetchall()
    assert owned == [(other_id, "mine"), (owner, "the admin's own note")]
