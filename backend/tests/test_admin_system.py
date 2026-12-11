"""The admin's System page (AUTH-13): the calls its four tabs make, Status, Health, AI
providers and Capacity, answer the admin and are Not Found to everyone else.

The page itself is frontend/src/pages/SystemPage.tsx; it adds no route of its own, it reads
the same admin-only calls the four cards read at the bottom of Settings before they moved.
"""

from typing import Any

import httpx

# Every call behind the page, by tab.
READS = [
    "/api/admin/system",  # Status: backups and the weekly form check
    "/api/admin/system/status",  # Health
    "/api/admin/ai-rules",  # AI providers
    "/api/admin/system/capacity",  # Capacity
]
WRITES: list[tuple[str, str, dict[str, Any] | None]] = [
    ("POST", "/api/admin/system/backup", {}),  # Status: Back up now
    ("POST", "/api/admin/system/form-check", {}),  # Status: Check now
    ("POST", "/api/admin/system/health-check", {}),  # Health: Check now
    ("PUT", "/api/admin/ai-rules", {"provider": "openai", "effect": "block", "note": ""}),
]


async def test_every_system_page_tab_reads_what_it_shows_for_the_admin(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
) -> None:
    for path in READS:
        resp = await admin_api.get(path)
        assert resp.status_code == 200, (path, resp.status_code)
    status = (await admin_api.get("/api/admin/system/status")).json()
    assert {"daily", "stuck_runs", "errors_24h", "slow_routes", "disk", "alerts"} <= set(status)
    assert "providers" in (await admin_api.get("/api/admin/ai-rules")).json()
    assert "steps" in (await admin_api.get("/api/admin/system/capacity")).json()


async def test_every_system_page_call_is_not_found_to_anyone_but_the_admin(
    admin_api: httpx.AsyncClient, api: httpx.AsyncClient, other: httpx.AsyncClient
) -> None:
    for path in READS:
        resp = await other.get(path)
        assert resp.status_code == 404, (path, resp.status_code)
    for method, path, body in WRITES:
        resp = await other.request(method, path, json=body)
        assert resp.status_code == 404, (method, path, resp.status_code)
    # and no rule was written by the refused PUT
    assert (await admin_api.get("/api/admin/ai-rules")).json()["rules"] == []
