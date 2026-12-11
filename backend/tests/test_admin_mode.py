"""One account, two modes: the admin console apart from job seeking (AUTH-14).

Every signed-in browser is in member mode (looking for jobs) or admin mode (running the
service). Only the admin may switch to admin mode, with one press. Each mode reaches only
its own routes, every admin route lives under /api/admin, and admin mode lapses back to
member mode when the console is left idle.
"""

import re
import uuid
from typing import Any

import httpx
import psycopg

from tests.conftest import OWNER_EMAIL

# Open without a session, or answering only calls from inside Docker (/api/inngest).
OPEN = {"/api/health", "/api/inbound/email", "/api/inngest"}
ANY_MODE = ("/api/auth/", "/api/account/", "/api/webhooks/")


def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)


def _routes() -> list[tuple[str, str]]:
    from main import app

    return [
        (method.upper(), path)
        for path, methods in app.openapi()["paths"].items()
        if path not in OPEN and not path.startswith(ANY_MODE)
        for method in methods
    ]


async def test_every_session_starts_in_member_mode_and_only_the_admin_can_switch(
    api: httpx.AsyncClient, other: httpx.AsyncClient
) -> None:
    assert (await api.get("/api/auth/me")).json()["mode"] == "member"
    assert (await other.get("/api/auth/me")).json()["mode"] == "member"
    refused = await other.post("/api/auth/mode", json={"mode": "admin"})
    assert refused.status_code == 404  # to anyone else it does not exist
    assert (await other.get("/api/auth/me")).json()["mode"] == "member"
    switched = await api.post("/api/auth/mode", json={"mode": "admin"})
    assert switched.status_code == 200
    assert switched.json()["mode"] == "admin" and switched.json()["email"] == OWNER_EMAIL
    assert (await api.get("/api/auth/state")).json()["user"]["mode"] == "admin"
    bad = await api.post("/api/auth/mode", json={"mode": "owner"})
    assert bad.status_code == 422


async def test_admin_mode_reaches_only_admin_routes_and_member_mode_only_job_routes(
    admin_api: httpx.AsyncClient, api: httpx.AsyncClient
) -> None:
    """The admin's two browsers: api looks for jobs, admin_api runs the service."""
    assert (await api.get("/api/profile")).status_code == 200
    assert (await admin_api.get("/api/admin/accounts")).status_code == 200
    off = await api.get("/api/admin/accounts")
    assert off.status_code == 403 and off.json()["error"]["code"] == "admin_mode_off"
    hidden = await admin_api.get("/api/profile")
    assert hidden.status_code == 404 and hidden.json()["error"]["code"] == "not_found"


async def test_every_route_belongs_to_one_mode_and_admin_routes_live_under_api_admin(
    admin_api: httpx.AsyncClient, api: httpx.AsyncClient
) -> None:
    """Checked route by route, so a router added outside main.py's two loops fails here."""
    checked = 0
    for method, path in _routes():
        url = _concrete(path)
        if path.startswith("/api/admin/") or path == "/api/admin":
            resp = await api.request(method, url)
            assert resp.status_code == 403, f"{method} {path} in member mode: {resp.status_code}"
            assert resp.json()["error"]["code"] == "admin_mode_off", f"{method} {path}"
        else:
            resp = await admin_api.request(method, url)
            assert resp.status_code == 404, f"{method} {path} in admin mode: {resp.status_code}"
            assert resp.json()["error"]["code"] == "not_found", f"{method} {path}"
        checked += 1
    assert checked > 60


async def test_switching_back_looks_for_jobs_again(admin_api: httpx.AsyncClient) -> None:
    back = await admin_api.post("/api/auth/mode", json={"mode": "member"})
    assert back.status_code == 200 and back.json()["mode"] == "member"
    assert (await admin_api.get("/api/profile")).status_code == 200
    off = await admin_api.get("/api/admin/accounts")
    assert off.status_code == 403 and off.json()["error"]["code"] == "admin_mode_off"


async def test_admin_mode_lapses_back_to_member_mode_after_the_idle_time(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any]
) -> None:
    sql.execute(
        "UPDATE auth_session SET admin_until = now() - interval '1 second' WHERE mode = 'admin'"
    )
    assert (await admin_api.get("/api/auth/me")).json()["mode"] == "member"
    off = await admin_api.get("/api/admin/accounts")
    assert off.status_code == 403 and off.json()["error"]["code"] == "admin_mode_off"
    assert sql.execute("SELECT count(*) FROM auth_session WHERE mode = 'admin'").fetchone() == (0,)
    assert (await admin_api.get("/api/profile")).status_code == 200


async def test_each_admin_request_moves_the_idle_time_on(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any]
) -> None:
    sql.execute(
        "UPDATE auth_session SET admin_until = now() + interval '30 seconds' WHERE mode = 'admin'"
    )
    assert (await admin_api.get("/api/admin/accounts")).status_code == 200
    row = sql.execute(
        "SELECT admin_until > now() + interval '20 minutes' FROM auth_session WHERE mode = 'admin'"
    ).fetchone()
    assert row == (True,)


async def test_the_role_column_holds_who_may_switch(
    api: httpx.AsyncClient, other_id: uuid.UUID, sql: psycopg.Connection[Any]
) -> None:
    roles = dict(sql.execute("SELECT email, role FROM app_user ORDER BY created_at").fetchall())
    assert roles[OWNER_EMAIL] == "admin" and list(roles.values()).count("admin") == 1
    try:
        sql.execute("UPDATE app_user SET role = 'owner' WHERE id = %s", (other_id,))
    except psycopg.errors.CheckViolation:
        pass
    else:
        raise AssertionError("role took a value other than member or admin")


async def test_the_duplicates_page_lists_joined_jobs_to_split(
    admin_api: httpx.AsyncClient, api: httpx.AsyncClient
) -> None:
    from database import demo

    await demo.load()
    joined = (await admin_api.get("/api/admin/duplicates/joined")).json()
    backend = next(j for j in joined if j["title"] == "Senior Backend Engineer - Bangalore")
    assert {p["source"] for p in backend["postings"]} == {"greenhouse", "lever"}
    remote = next(p for p in backend["postings"] if p["title"].startswith("Sr."))
    split = await admin_api.post(f"/api/admin/duplicates/postings/{remote['posting_id']}/split")
    assert split.status_code == 200
    after = (await admin_api.get("/api/admin/duplicates/joined")).json()
    assert all(j["listing_id"] != backend["listing_id"] for j in after)
    assert (await api.get("/api/admin/duplicates/joined")).status_code == 403
