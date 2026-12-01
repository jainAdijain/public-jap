"""Every account can finish a form that asks for a security code (IDEA-16).

The three routes a code can arrive by, and the rule that makes applying side by side safe:
a code belongs to the account it was addressed to, never to whoever happened to submit
last. The mailbox half is in test_security_code.py; this is the application and the API.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest

from config import get_settings
from database.session import get_sessionmaker
from pipeline.apply import security_code as sc
from tests.test_apply import FORM, _fake_form, _listing, _prepare, _profile, _resume

SECRET = "an-inbound-secret"
CODE_MAIL = "Your code is: Ab3dE5fG. It expires in 10 minutes."


@pytest.fixture
def setup(db: str, sql: psycopg.Connection[Any], tmp_path: Path) -> dict[str, Any]:
    """A profile, a resume and a listing to apply to, as test_apply.py sets it up."""
    _profile(sql)
    return {"resume": _resume(sql, tmp_path), "listing": _listing(sql), "data": tmp_path}


def _applying(sql: psycopg.Connection[Any], app_id: str, wanted: bool = True) -> None:
    """The row as it is while the browser holds the form open, waiting for a code."""
    sql.execute(
        "UPDATE application SET status = 'applying', code_wanted_at = %s WHERE id = %s",
        (datetime.now(UTC) if wanted else None, app_id),
    )


# --- route C: the person types it in ------------------------------------------------------


async def test_a_typed_code_reaches_the_waiting_form(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id)

    shown = (await api.get(f"/api/applications/{app_id}")).json()
    assert shown["code_wanted"] is True  # the screen knows to ask

    typed = await api.post(f"/api/applications/{app_id}/security-code", json={"code": "Ab3dE5fG"})
    assert typed.status_code == 200
    # It is parked on the row for the waiting browser, and never comes back out.
    assert "Ab3dE5fG" not in typed.text
    assert await sc.typed_code(app_id) == "Ab3dE5fG"


async def test_a_code_is_only_taken_while_a_form_is_waiting(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    nothing_asked = await api.post(
        f"/api/applications/{app_id}/security-code", json={"code": "Ab3dE5fG"}
    )
    assert nothing_asked.status_code == 409
    _applying(sql, app_id)
    for bad in ("ab", "has spaces", "!!!!!!!!", "x" * 20):
        resp = await api.post(f"/api/applications/{app_id}/security-code", json={"code": bad})
        assert resp.status_code == 422, bad


async def test_the_waiter_takes_a_typed_code_without_any_mailbox(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """A stack with no mailbox at all still finishes the form: reads_mail is off and the
    waiter watches only the row."""
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id)
    await api.post(f"/api/applications/{app_id}/security-code", json={"code": "Ab3dE5fG"})
    get_code = sc.waiter("greenhouse", app_id, None, reads_mail=False, wait_s=1, poll_s=0)
    assert await get_code(datetime.now(UTC), 8) == "Ab3dE5fG"


async def test_the_waiter_marks_the_application_as_asking(
    setup: dict[str, Any], sql: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing has asked yet, so the screen shows no box until the waiter starts."""
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id, wanted=False)
    get_code = sc.waiter("greenhouse", app_id, None, reads_mail=False, wait_s=0, poll_s=0)
    assert await get_code(datetime.now(UTC), 8) is None
    wanted = sql.execute(
        "SELECT code_wanted_at FROM application WHERE id = %s", (app_id,)
    ).fetchone()
    assert wanted is not None and wanted[0] is not None


# --- route B: an inbound-email service ----------------------------------------------------


@pytest.fixture
def inbound_on(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JAP_INBOUND_SECRET", SECRET)
    get_settings.cache_clear()


async def test_inbound_mail_gives_the_code_to_the_right_account(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    anon: httpx.AsyncClient, inbound_on: None, monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id)
    assert (await api.post("/api/profile/code-address")).status_code == 200
    token = sql.execute("SELECT code_token FROM app_user WHERE code_token IS NOT NULL").fetchone()
    assert token is not None

    posted = await anon.post(
        "/api/inbound/email",
        json={"to": f"jap+{token[0]}@example.com", "text": CODE_MAIL},
        headers={"X-JAP-Inbound": SECRET},
    )
    assert posted.status_code == 200 and posted.json()["taken"] is True
    assert await sc.typed_code(app_id) == "Ab3dE5fG"


async def test_inbound_mail_for_a_stranger_is_refused(
    anon: httpx.AsyncClient, inbound_on: None
) -> None:
    unknown = await anon.post(
        "/api/inbound/email",
        json={"to": "jap+nobodyhere@example.com", "text": CODE_MAIL},
        headers={"X-JAP-Inbound": SECRET},
    )
    assert unknown.status_code == 404
    no_token = await anon.post(
        "/api/inbound/email",
        json={"to": "jap@example.com", "text": CODE_MAIL},
        headers={"X-JAP-Inbound": SECRET},
    )
    assert no_token.status_code == 422


async def test_inbound_needs_the_secret(anon: httpx.AsyncClient, inbound_on: None) -> None:
    body: dict[str, Any] = {"to": "jap+abc@example.com", "text": CODE_MAIL}
    assert (await anon.post("/api/inbound/email", json=body)).status_code == 401
    wrong = await anon.post("/api/inbound/email", json=body, headers={"X-JAP-Inbound": "nope"})
    assert wrong.status_code == 401


async def test_inbound_is_off_without_a_secret(db: str, anon: httpx.AsyncClient) -> None:
    """No JAP_INBOUND_SECRET: the route answers as though it does not exist, so nothing
    is open by default on a stack that never configured it."""
    resp = await anon.post(
        "/api/inbound/email",
        json={"to": "jap+abc@example.com", "text": CODE_MAIL},
        headers={"X-JAP-Inbound": ""},
    )
    assert resp.status_code == 404


# --- route A: the forwarding address ------------------------------------------------------


@pytest.fixture
def mailbox_set(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMTP_USERNAME", "jap@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    get_settings.cache_clear()


async def test_each_account_gets_its_own_address(
    api: httpx.AsyncClient, other: httpx.AsyncClient, mailbox_set: None
) -> None:
    assert (await api.get("/api/profile/code-address")).json()["address"] is None
    mine = (await api.post("/api/profile/code-address")).json()["address"]
    yours = (await other.post("/api/profile/code-address")).json()["address"]
    assert mine and yours and mine != yours
    assert mine.startswith("jap+") and mine.endswith("@example.com")
    # Asking twice keeps the address: a mail filter is set up once.
    assert (await api.post("/api/profile/code-address")).json()["address"] == mine
    assert (await api.get("/api/profile/code-address")).json()["address"] == mine


async def test_with_no_mailbox_there_is_no_address_to_forward_to(
    api: httpx.AsyncClient,
) -> None:
    """The token is still minted — an inbound-email service needs only that — but there
    is no address to show, so the screen offers typing the code instead."""
    made = (await api.post("/api/profile/code-address")).json()
    assert made["address"] is None and made["mailbox"] is False


# --- the code never outlives the form it was for ------------------------------------------


async def test_the_code_is_gone_once_the_attempt_ends(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """It is a credential with a job to do, and the job is over."""
    from pipeline.apply import flow

    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id)
    await api.post(f"/api/applications/{app_id}/security-code", json={"code": "Ab3dE5fG"})
    async with get_sessionmaker()() as session:
        await flow.fail_by_id(session, app_id, "The site did not take the code")
    left = sql.execute(
        "SELECT security_code, code_wanted_at FROM application WHERE id = %s", (app_id,)
    ).fetchone()
    assert left == (None, None)


def test_the_code_is_left_out_of_an_export() -> None:
    from pipeline import erasure

    assert "security_code" in erasure.LEAVE_OUT["application"]


# --- TEN-9: a code domain, for a mailbox that bounces plus-addresses ----------------------

DOMAIN = "codes.example.com"
GMAIL_CONFIRM = (
    "From: Gmail Team <forwarding-noreply@google.com>\r\n"
    "To: {to}\r\n"
    "Subject: (#123456789) Gmail Forwarding Confirmation - Receive Mail from me@gmail.com\r\n"
    "MIME-Version: 1.0\r\n"
    'Content-Type: multipart/alternative; boundary="b"\r\n\r\n'
    "--b\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n"
    "me@gmail.com has requested to automatically forward mail to your email address.\r\n"
    "Confirmation code: 123456789\r\n\r\n"
    "To allow me@gmail.com to automatically forward mail to your address, please click\r\n"
    "{link}\r\n"
    "--b\r\nContent-Type: text/html; charset=UTF-8\r\n\r\n"
    '<p>Confirmation code: 123456789</p><a href="{link}">confirm</a>\r\n'
    "--b--\r\n"
)
GOOGLE_LINK = "https://mail-settings.google.com/mail/vf-%5BANGjdJ9x%5D-abc123"
GREENHOUSE_RAW = (
    "From: Greenhouse <no-reply@us.greenhouse-mail.io>\r\n"
    "To: {to}\r\n"
    "Subject: Security code for your application\r\n"
    "Content-Type: text/html; charset=UTF-8\r\n\r\n"
    "<p>Copy and paste this code into the security code field: <b>Ab3dE5fG</b></p>\r\n"
)


@pytest.fixture
def code_domain(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A stack whose codes arrive through Cloudflare Email Routing, with no mailbox."""
    monkeypatch.setenv("JAP_INBOUND_SECRET", SECRET)
    monkeypatch.setenv("JAP_CODE_DOMAIN", DOMAIN)
    get_settings.cache_clear()


async def _address(client: httpx.AsyncClient) -> str:
    address = (await client.post("/api/profile/code-address")).json()["address"]
    assert isinstance(address, str)
    return address


async def test_on_a_code_domain_every_address_is_on_it(
    api: httpx.AsyncClient, other: httpx.AsyncClient, code_domain: None
) -> None:
    """GoDaddy bounces jap-admin+<token>@, so the address is on the domain that takes it."""
    made = (await api.post("/api/profile/code-address")).json()
    assert made["mailbox"] is True and made["code_domain"] is True
    assert made["address"].startswith("jap+") and made["address"].endswith(f"@{DOMAIN}")
    assert made["address"] != await _address(other)


async def test_a_code_domain_without_the_secret_is_not_offered(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, db: str
) -> None:
    """With the route off nothing posted could arrive, so the address would be a dead end."""
    monkeypatch.setenv("JAP_CODE_DOMAIN", DOMAIN)
    get_settings.cache_clear()
    made = (await api.post("/api/profile/code-address")).json()
    assert made["address"] is None and made["mailbox"] is False and made["code_domain"] is False


async def test_a_raw_message_from_the_worker_gives_the_code_to_the_right_account(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    anon: httpx.AsyncClient, code_domain: None, monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """The Worker posts the mail as it arrived; JAP reads the code out of the HTML."""
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id)
    to = await _address(api)
    posted = await anon.post(
        "/api/inbound/email",
        json={"to": to, "raw": GREENHOUSE_RAW.format(to=to)},
        headers={"X-JAP-Inbound": SECRET},
    )
    assert posted.json() == {"taken": True, "confirmation": False}
    assert await sc.typed_code(app_id) == "Ab3dE5fG"


async def test_gmails_forwarding_confirmation_is_shown_to_that_account_only(
    setup: dict[str, Any], sql: psycopg.Connection[Any], api: httpx.AsyncClient,
    other: httpx.AsyncClient, anon: httpx.AsyncClient, code_domain: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """Nobody has a mailbox on the code domain to read Gmail's confirmation in, so Settings
    shows it. It is never taken for a job site's code, even with a form waiting."""
    _fake_form(monkeypatch, FORM)
    app_id = await _prepare(setup["listing"])
    _applying(sql, app_id)
    to = await _address(api)
    await _address(other)
    raw = GMAIL_CONFIRM.format(to=to, link=GOOGLE_LINK)
    posted = await anon.post(
        "/api/inbound/email", json={"to": to, "raw": raw}, headers={"X-JAP-Inbound": SECRET}
    )
    assert posted.json() == {"taken": False, "confirmation": True}
    assert await sc.typed_code(app_id) is None

    shown = (await api.get("/api/profile/code-address")).json()["confirmation"]
    assert shown["code"] == "123456789" and shown["link"] == GOOGLE_LINK
    assert (await other.get("/api/profile/code-address")).json()["confirmation"] is None

    cleared = await api.delete("/api/profile/code-address/confirmation")
    assert cleared.status_code == 200 and cleared.json()["confirmation"] is None
    assert (await api.get("/api/profile/code-address")).json()["confirmation"] is None


def test_only_googles_own_link_is_ever_taken_from_a_confirmation() -> None:
    """A stranger who learnt a token cannot put a link of theirs on somebody's Settings."""
    subject = "Gmail Forwarding Confirmation - Receive Mail from me@gmail.com"
    found = sc.forwarding_confirmation(
        "x@evil.example", subject, "Confirmation code: 123456789 https://evil.example/mail/vf-1"
    )
    assert found == ("123456789", None)
    lookalike = "https://mail.google.com.evil.example/mail/vf-1"
    assert sc.forwarding_confirmation("", subject, lookalike) == (None, None)
    # Not a confirmation at all: a job site's code email is left for the code parser.
    assert sc.forwarding_confirmation("no-reply@greenhouse-mail.io", "Code", CODE_MAIL) is None
