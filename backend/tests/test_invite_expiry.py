"""Reminding unused invites and letting them lapse, at the admin's say-so (AUTH-15).

Send reminder emails one invite now. The switch, off until the admin turns it on, has the
hourly invite-sweep remind an invite unused after warn_days and take it off revoke_days after
a reminder. The sweep's steps are called one by one, as Inngest would, with the mailbox faked;
dates are moved back in the database instead of waiting days.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psycopg
import pytest
from psycopg.types.json import Jsonb

from functions.invite_sweep import date_step, find_step, remind_step, revoke_step
from pipeline import invite_expiry, notify

FRIEND = "friend@example.com"
ON = {"on": True, "warn_days": 7, "revoke_days": 3}


@pytest.fixture
def mailbox(monkeypatch: pytest.MonkeyPatch) -> list[notify.Mail]:
    sent: list[notify.Mail] = []

    async def fake_send(mail: notify.Mail) -> None:
        sent.append(mail)

    monkeypatch.setattr(notify, "send", fake_send)
    return sent


def _set_invites(sql: psycopg.Connection[Any], *entries: Any) -> None:
    sql.execute(
        "UPDATE app_setting SET value = %s WHERE key = 'sign_up_invites'", (Jsonb(list(entries)),)
    )


def _ago(days: float) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).isoformat()


async def _paused_with_invite(admin_api: httpx.AsyncClient) -> None:
    await admin_api.put("/api/admin/sign-up", json={"paused": True})
    resp = await admin_api.post("/api/admin/invites", json={"email": FRIEND})
    assert resp.status_code == 200, resp.text


async def _sweep() -> dict[str, list[str]]:
    """One run of invite-sweep, as Inngest would make it."""
    await date_step()
    due = await find_step()
    for key in due["revoke"]:
        await revoke_step(key)
    for key in due["warn"]:
        await remind_step(key)
    return due


async def _listed(admin_api: httpx.AsyncClient) -> dict[str, Any]:
    rows = (await admin_api.get("/api/admin/accounts")).json()["invite_list"]
    return {r["email"]: r for r in rows}


async def test_the_switch_is_off_until_the_admin_turns_it_on_and_then_nothing_happens_by_itself(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any], mailbox: list[notify.Mail]
) -> None:
    await _paused_with_invite(admin_api)
    listed = (await admin_api.get("/api/admin/accounts")).json()
    assert listed["invite_expiry"] == {"on": False, "warn_days": 7, "revoke_days": 3}
    _set_invites(
        sql,
        {"email": FRIEND, "added_at": _ago(30), "warned_at": None},
        {"email": "late@example.com", "added_at": _ago(30), "warned_at": _ago(10)},
    )
    assert await _sweep() == {"warn": [], "revoke": []}
    rows = await _listed(admin_api)
    assert mailbox == [] and len(rows) == 2
    assert rows["late@example.com"]["lapses_at"] is None  # off: nothing lapses


async def test_send_reminder_emails_that_invite_now_with_its_sign_up_link(
    admin_api: httpx.AsyncClient, mailbox: list[notify.Mail]
) -> None:
    await _paused_with_invite(admin_api)
    resp = await admin_api.post("/api/admin/invites/remind", json={"email": FRIEND})
    assert resp.status_code == 200, resp.text
    assert len(mailbox) == 1 and mailbox[0].to == FRIEND
    assert "/?invite=friend%40example.com" in mailbox[0].body
    assert "lapses" not in mailbox[0].body  # the switch is off, so it doesn't say it will
    row = (await _listed(admin_api))[FRIEND]
    assert row["warned_at"] and row["lapses_at"] is None

    # With the switch on, the reminder names the day, and the row shows it.
    await admin_api.put("/api/admin/invites/expiry", json=ON)
    await admin_api.post("/api/admin/invites/remind", json={"email": FRIEND})
    assert "stays open until" in mailbox[1].body
    assert (await _listed(admin_api))[FRIEND]["lapses_at"]

    gone = await admin_api.post("/api/admin/invites/remind", json={"email": "no@example.com"})
    assert gone.status_code == 404 and len(mailbox) == 2


async def test_a_failed_send_reminder_records_nothing(
    admin_api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _paused_with_invite(admin_api)

    async def broken(mail: notify.Mail) -> None:
        raise notify.EmailNotSent("SMTP failed")

    monkeypatch.setattr(notify, "send", broken)
    resp = await admin_api.post("/api/admin/invites/remind", json={"email": FRIEND})
    assert resp.status_code == 502, resp.text
    assert (await _listed(admin_api))[FRIEND]["warned_at"] is None


async def test_with_the_switch_on_an_unused_invite_is_reminded_once_then_lapses_after_three_days(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any], mailbox: list[notify.Mail]
) -> None:
    await _paused_with_invite(admin_api)
    assert (await admin_api.put("/api/admin/invites/expiry", json=ON)).status_code == 200

    # Six days in: nothing yet.
    _set_invites(sql, {"email": FRIEND, "added_at": _ago(6), "warned_at": None})
    assert await _sweep() == {"warn": [], "revoke": []}

    # Seven days in: one reminder, to the invited address.
    _set_invites(sql, {"email": FRIEND, "added_at": _ago(7), "warned_at": None})
    due = await _sweep()
    assert due["warn"] == [invite_expiry.key_of(FRIEND)]
    assert FRIEND not in str(due)  # Inngest's step history holds a hash, never the address
    assert len(mailbox) == 1 and mailbox[0].to == FRIEND
    await _sweep()
    assert len(mailbox) == 1  # the next hours send nothing more

    # Two days after the reminder it is still there; three days after, it is gone.
    _set_invites(sql, {"email": FRIEND, "added_at": _ago(9), "warned_at": _ago(2)})
    await _sweep()
    assert FRIEND in await _listed(admin_api)
    _set_invites(sql, {"email": FRIEND, "added_at": _ago(10), "warned_at": _ago(3)})
    due = await _sweep()
    assert due["revoke"] == [invite_expiry.key_of(FRIEND)]
    assert FRIEND not in await _listed(admin_api)
    assert len(mailbox) == 1  # removing it sends nothing

    # Inviting the address again starts over.
    await admin_api.post("/api/admin/invites", json={"email": FRIEND})
    assert (await _listed(admin_api))[FRIEND]["warned_at"] is None


async def test_the_numbers_are_the_admins_and_nothing_runs_while_sign_up_is_open(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any], mailbox: list[notify.Mail]
) -> None:
    await _paused_with_invite(admin_api)
    await admin_api.put("/api/admin/invites/expiry", json={**ON, "warn_days": 2})
    _set_invites(sql, {"email": FRIEND, "added_at": _ago(2), "warned_at": None})
    await admin_api.put("/api/admin/sign-up", json={"paused": False})
    assert await _sweep() == {"warn": [], "revoke": []}
    await admin_api.put("/api/admin/sign-up", json={"paused": True})
    assert (await _sweep())["warn"] == [invite_expiry.key_of(FRIEND)]
    bad = await admin_api.put("/api/admin/invites/expiry", json={**ON, "warn_days": 0})
    assert bad.status_code == 422


async def test_an_invite_is_never_taken_off_before_a_reminder_was_sent(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    await _paused_with_invite(admin_api)
    await admin_api.put("/api/admin/invites/expiry", json=ON)

    async def broken(mail: notify.Mail) -> None:
        raise notify.EmailNotSent("SMTP failed")

    monkeypatch.setattr(notify, "send", broken)
    _set_invites(sql, {"email": FRIEND, "added_at": _ago(30), "warned_at": None})
    due = await find_step()
    with pytest.raises(notify.EmailNotSent):  # Inngest retries the step
        await remind_step(due["warn"][0])
    assert (await find_step())["revoke"] == []
    assert (await _listed(admin_api))[FRIEND]["warned_at"] is None


async def test_an_invite_made_before_dates_were_kept_starts_its_clock_at_the_first_sweep(
    admin_api: httpx.AsyncClient, sql: psycopg.Connection[Any], mailbox: list[notify.Mail]
) -> None:
    await _paused_with_invite(admin_api)
    await admin_api.put("/api/admin/invites/expiry", json=ON)
    _set_invites(sql, "old@example.com")
    assert await _sweep() == {"warn": [], "revoke": []}
    row = (await _listed(admin_api))["old@example.com"]
    assert row["added_at"] is not None and row["warned_at"] is None
    assert mailbox == []


async def test_a_sign_up_while_the_sweep_holds_the_list_waits_instead_of_writing_over_it(
    db: str, admin_api: httpx.AsyncClient
) -> None:
    """The sweep and a sign-up both rewrite the one list row; each locks it to read."""
    from auth import accounts
    from database.session import get_sessionmaker
    from tests.conftest import _libpq

    await _paused_with_invite(admin_api)
    async with get_sessionmaker()() as sweep:
        await accounts.invite_list(sweep, lock=True)  # the sweep holds the row
        with psycopg.connect(_libpq(db), autocommit=True) as other:
            other.execute("SET lock_timeout = '200ms'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                other.execute(
                    "SELECT value FROM app_setting WHERE key = 'sign_up_invites' FOR UPDATE"
                )
        await sweep.commit()
