"""The admin's Users page (AUTH-12): what its table and its Invites tab are built from, and that
nobody but the admin reaches any of it.

The page itself is frontend/src/pages/AdminPage.tsx; search, filters, sorting and the CSV are
browser code over the one list GET /api/admin/accounts returns, so what is proved here is that
list and the actions behind each row.
"""

import uuid
from typing import Any

import httpx
import psycopg
from psycopg.types.json import Jsonb


async def test_the_users_table_has_a_row_per_account_with_what_each_column_shows(
    admin_api: httpx.AsyncClient, api: httpx.AsyncClient, other_id: uuid.UUID
) -> None:
    from tests.conftest import OTHER_EMAIL, OWNER_EMAIL

    listed = (await admin_api.get("/api/admin/accounts")).json()
    rows = {a["email"]: a for a in listed["accounts"]}
    assert set(rows) == {OWNER_EMAIL, OTHER_EMAIL}
    row = rows[OTHER_EMAIL]
    assert row["id"] == str(other_id) and row["is_admin"] is False
    assert row["state"] == "active" and row["joined_at"]
    assert "last_sign_in_at" in row
    assert row["plan"]["name"] and row["plan"]["applications_per_day"] >= 0
    assert row["ai_source"] == "none"  # no key and no credit until the admin grants it (D1)
    assert row["may_automatic"] is False  # review only until the admin allows it (D2)
    assert rows[OWNER_EMAIL]["is_admin"] is True


async def test_every_users_page_call_is_not_found_to_anyone_but_the_admin(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    other: httpx.AsyncClient,
    other_id: uuid.UUID,
    owner: uuid.UUID,
) -> None:
    calls: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/api/admin/accounts", None),
        ("PUT", f"/api/admin/accounts/{owner}/limits", {"ai_usd": 5}),
        ("PUT", f"/api/admin/accounts/{other_id}/automatic", {"allowed": True}),
        ("POST", f"/api/admin/accounts/{owner}/off", {}),
        ("POST", f"/api/admin/accounts/{owner}/on", {}),
        ("PUT", "/api/admin/sign-up", {"paused": False}),
        ("POST", "/api/admin/invites", {"email": "x@example.com"}),
        ("POST", "/api/admin/invites/remove", {"email": "x@example.com"}),
        ("POST", "/api/admin/invites/remind", {"email": "x@example.com"}),
        ("PUT", "/api/admin/invites/expiry", {"on": True, "warn_days": 7, "revoke_days": 3}),
        ("DELETE", f"/api/admin/accounts/{owner}", None),
    ]
    for method, path, body in calls:
        resp = await other.request(method, path, json=body)
        assert resp.status_code == 404, (method, path, resp.status_code)
    # and nothing changed for the admin either
    listed = (await admin_api.get("/api/admin/accounts")).json()
    assert listed["invite_list"] == []
    assert listed["invite_expiry"]["on"] is False
    assert all(a["state"] == "active" for a in listed["accounts"])


async def test_an_invite_keeps_the_date_it_was_added_even_when_added_again(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
) -> None:
    first = (
        await admin_api.post("/api/admin/invites", json={"email": "Friend@Example.com"})
    ).json()
    assert first["invites"] == ["friend@example.com"]
    [row] = first["invite_list"]
    assert row["email"] == "friend@example.com" and row["added_at"]
    again = (
        await admin_api.post("/api/admin/invites", json={"email": "friend@example.com"})
    ).json()
    assert again["invite_list"] == [row]  # the same date: re-adding is not a new invite
    gone = await admin_api.post("/api/admin/invites/remove", json={"email": "friend@example.com"})
    assert gone.json()["invite_list"] == []


async def test_an_invite_made_before_dates_were_kept_still_admits_and_shows_without_one(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    anon: httpx.AsyncClient,
    sql: psycopg.Connection[Any],
) -> None:
    # The list as v0.25.0 to v0.34.0 wrote it: bare addresses.
    sql.execute(
        "INSERT INTO app_setting (key, value) VALUES ('sign_up_invites', %s) "
        "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
        (Jsonb(["old@example.com"]),),
    )
    await admin_api.put("/api/admin/sign-up", json={"paused": True})
    listed = (await admin_api.get("/api/admin/accounts")).json()
    assert listed["invites"] == ["old@example.com"]
    assert listed["invite_list"] == [
        {"email": "old@example.com", "added_at": None, "warned_at": None, "lapses_at": None}
    ]
    state = (await api.get("/api/auth/state")).json()
    assert state["sign_up_by_invite"] is True
    # Adding another keeps the old one and gives only the new one a date.
    both = (await admin_api.post("/api/admin/invites", json={"email": "new@example.com"})).json()
    dates = {i["email"]: i["added_at"] for i in both["invite_list"]}
    assert dates["old@example.com"] is None and dates["new@example.com"]
