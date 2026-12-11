"""The admin allows or blocks AI providers and models, per account or for everyone, and the
account is told why (Phase 7, PR 4: BILL-9); Health counts the guard per provider (PRIV-4)."""

import base64
import os
import uuid
from typing import Any

import httpx
import psycopg
import pytest

import llm.client as client
from config import get_settings
from database import tenant
from database.session import get_sessionmaker
from llm import Sensitive, call
from schemas.resume import ParsedResume

KEY = "sk-test-" + "b" * 40  # no "bad" in it: the stand-in OpenRouter takes it
RULES = "/api/admin/ai-rules"


@pytest.fixture(autouse=True)
def master_key(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JAP_SECRET_KEY", base64.b64encode(os.urandom(32)).decode())
    get_settings.cache_clear()


async def rule(api: httpx.AsyncClient, **body: Any) -> httpx.Response:
    return await api.put(RULES, json=body)


async def save(client_: httpx.AsyncClient, provider: str) -> httpx.Response:
    return await client_.put("/api/profile/api-key", json={"api_key": KEY, "provider": provider})


async def parse_as(user_id: uuid.UUID) -> None:
    with tenant.as_user(user_id):
        async with get_sessionmaker()() as session:
            await call(
                session, "resume_parse", {"resume_text": "Python"}, ParsedResume,
                sensitive=Sensitive(),
            )  # fmt: skip


def listed(rows: list[dict[str, Any]]) -> dict[str, str]:
    return {p["id"]: p["blocked"] for p in rows}


async def test_a_blocked_provider_is_shown_greyed_with_the_reason_and_cannot_be_saved(
    admin_api: httpx.AsyncClient, api: httpx.AsyncClient, other: httpx.AsyncClient, other_id: str
) -> None:
    made = await rule(
        admin_api, account_id=str(other_id), provider="openai", effect="block",
        note="Too costly this month",
    )  # fmt: skip
    assert made.status_code == 200, made.text
    reason = "OpenAI is blocked on this account by the admin: Too costly this month."
    assert listed((await other.get("/api/profile/api-key/providers")).json())["openai"] == reason
    refused = await save(other, "openai")
    assert refused.status_code == 422
    assert refused.json()["error"] == {"code": "provider_blocked", "message": reason}
    # One account's rule: everyone else still has OpenAI.
    assert listed((await api.get("/api/profile/api-key/providers")).json())["openai"] == ""


async def test_a_block_for_everyone_stops_an_account_already_on_it_with_the_reason(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    other: httpx.AsyncClient,
    other_id: uuid.UUID,
) -> None:
    """The account's AI stops with the admin's words on Settings, on Jobs and at the step
    itself, rather than failing quietly or moving onto JAP's key."""
    assert (await save(other, "openrouter")).status_code == 200
    assert (await rule(admin_api, provider="openrouter", effect="block")).status_code == 200
    reason = "OpenRouter is blocked on this account by the admin."
    card = (await other.get("/api/profile/api-key")).json()
    assert card["stopped"] == f"{reason} Choose another provider in Settings > Your plan."
    assert (await other.get("/api/profile")).json()["ai_stopped"] == card["stopped"]
    with pytest.raises(client.KeyUnusable) as stopped:
        await parse_as(other_id)
    assert str(stopped.value) == card["stopped"]


async def test_one_account_can_be_allowed_a_provider_the_rest_do_not_have(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    other: httpx.AsyncClient,
    other_id: uuid.UUID,
) -> None:
    """DeepSeek is off by default (decision 36). Allowing it for one account offers it to
    that account only; and that account's rule wins over a block for everyone."""
    assert "deepseek" not in listed((await other.get("/api/profile/api-key/providers")).json())
    await rule(admin_api, account_id=str(other_id), provider="deepseek", effect="allow")
    assert listed((await other.get("/api/profile/api-key/providers")).json())["deepseek"] == ""
    assert "deepseek" not in listed((await api.get("/api/profile/api-key/providers")).json())
    await rule(admin_api, provider="deepseek", effect="block", note="Not for everyone")
    assert (await save(other, "deepseek")).status_code == 200


async def test_a_blocked_model_cannot_be_picked_and_stops_work_already_on_it(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    other: httpx.AsyncClient,
    other_id: uuid.UUID,
) -> None:
    await save(other, "openrouter")
    picked = await other.put(
        "/api/profile/api-key/models",
        json={"model_extract": "deepseek/deepseek-chat", "model_write": None},
    )
    assert picked.status_code == 200
    await rule(
        admin_api, provider="openrouter", model="deepseek/deepseek-chat", effect="block",
        note="Use the default",
    )  # fmt: skip
    reason = "deepseek/deepseek-chat is blocked on this account by the admin: Use the default."
    listing = (await other.get("/api/profile/api-key/models")).json()["models"]
    models = {m["id"]: m["blocked"] for m in listing}
    assert models["deepseek/deepseek-chat"] == reason and models["openai/gpt-5.6-luna"] == ""
    again = await other.put(
        "/api/profile/api-key/models",
        json={"model_extract": "deepseek/deepseek-chat", "model_write": None},
    )
    assert again.status_code == 422 and again.json()["error"]["code"] == "model_blocked"
    stopped = (await other.get("/api/profile/api-key")).json()["stopped"]
    assert stopped == f"{reason} Pick another model in Settings > Your plan."
    with pytest.raises(client.KeyUnusable, match="Pick another model"):
        await parse_as(other_id)


async def test_only_the_admin_sets_rules_and_removing_one_lets_the_ai_run_again(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    other: httpx.AsyncClient,
    other_id: uuid.UUID,
) -> None:
    assert (await other.get(RULES)).status_code == 404
    assert (await rule(other, provider="openai", effect="block")).status_code == 404
    assert (await rule(admin_api, provider="nobody", effect="block")).status_code == 422
    await save(other, "openrouter")
    await rule(admin_api, account_id=str(other_id), provider="openrouter", effect="block", note="a")
    rules = (await rule(admin_api, account_id=str(other_id), provider="openrouter", effect="block",
                        note="b")).json()["rules"]  # fmt: skip
    assert len(rules) == 1 and rules[0]["note"] == "b"  # the same rule, replaced
    assert rules[0]["email"] is not None and rules[0]["provider_label"] == "OpenRouter"
    assert (await other.get("/api/profile/api-key")).json()["stopped"] != ""
    gone = await admin_api.delete(f"{RULES}/{rules[0]['id']}")
    assert gone.status_code == 200 and gone.json()["rules"] == []
    assert (await other.get("/api/profile/api-key")).json()["stopped"] == ""


async def test_health_counts_the_guard_per_provider_for_the_last_seven_days(
    admin_api: httpx.AsyncClient,
    api: httpx.AsyncClient,
    sql: psycopg.Connection[Any],
    other_id: uuid.UUID,
) -> None:
    """PRIV-4 on screen: every account's calls, as counts only, split by provider."""
    insert = (
        "INSERT INTO llm_call (purpose, model, prompt_version, input_sha256, user_id, provider,"
        " guarded, blocked, created_at) VALUES ('resume_parse', 'm', 'v1', 'x', %s, %s, %s, %s,"
        " now() - %s::interval)"
    )
    for provider, guarded, blocked, age in [
        ("openrouter", True, False, "1 hour"), ("openrouter", True, False, "2 days"),
        ("anthropic", False, True, "1 day"), ("openai", True, False, "10 days"),
    ]:  # fmt: skip
        sql.execute(insert, (other_id, provider, guarded, blocked, age))
    sql.commit()
    guard = (await admin_api.get("/api/admin/system/status")).json()["guard_7d"]
    assert guard == [
        {"provider": "anthropic", "label": "Anthropic (Claude)", "passed": 0, "blocked": 1},
        {"provider": "openrouter", "label": "OpenRouter", "passed": 2, "blocked": 0},
    ]
