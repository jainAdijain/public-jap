"""A pasted key is checked before it is saved, and an account picks its own models for it
(Phase 7: BILL-3 widened, BILL-7)."""

import base64
import os
import uuid
from typing import Any

import httpx
import psycopg
import pytest
from sqlalchemy import select

import llm.client as client
from config import get_settings
from database.models import LlmCall
from database.session import get_sessionmaker
from llm import call
from llm.redact import Sensitive
from schemas.resume import ParsedResume
from tests.conftest import FAKE_MODELS
from tests.test_llm_call import GOOD, Stub

KEY = "sk-or-v1-" + "a" * 40
BAD = "sk-or-v1-bad" + "a" * 37

# The real functions, captured before the autouse stand-in in conftest replaces them.
REAL_CHECK_KEY = client.check_key
REAL_LIST_MODELS = client.list_models
REAL_HTTPX = httpx.AsyncClient


@pytest.fixture(autouse=True)
def master_key(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JAP_SECRET_KEY", base64.b64encode(os.urandom(32)).decode())
    get_settings.cache_clear()


def _openrouter(monkeypatch: pytest.MonkeyPatch, routes: dict[str, tuple[int, Any]]) -> None:
    """OpenRouter's GET endpoints answered from routes, keyed by the path's last part."""

    def answer(req: httpx.Request) -> httpx.Response:
        status, payload = routes[req.url.path.rsplit("/", 1)[-1]]
        return httpx.Response(status, json=payload)

    def fake(**kw: Any) -> Any:
        return REAL_HTTPX(transport=httpx.MockTransport(answer), **kw)

    monkeypatch.setattr(httpx, "AsyncClient", fake)


# --- checking the key with OpenRouter ---------------------------------------------------


async def test_openrouter_says_whether_a_key_is_good(monkeypatch: pytest.MonkeyPatch) -> None:
    _openrouter(monkeypatch, {"key": (401, {"error": {"message": "No auth credentials"}})})
    bad = await REAL_CHECK_KEY(BAD)
    assert bad.valid is False and bad.message == client.BAD_KEY

    _openrouter(monkeypatch, {"key": (200, {"data": {"limit": 5, "limit_remaining": 0}})})
    spent = await REAL_CHECK_KEY(KEY)
    assert spent.valid is False and spent.message == client.NO_CREDIT

    _openrouter(monkeypatch, {"key": (200, {"data": {"limit": None, "limit_remaining": None}})})
    good = await REAL_CHECK_KEY(KEY)
    assert good.valid is True and good.credit_left_usd is None

    _openrouter(monkeypatch, {"key": (503, {})})
    with pytest.raises(client.ProviderUnreachable):
        await REAL_CHECK_KEY(KEY)


async def test_a_wrong_key_is_refused_and_not_saved(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any]
) -> None:
    refused = await api.put("/api/profile/api-key", json={"api_key": BAD})
    assert refused.status_code == 422
    assert refused.json()["error"] == {"code": "bad_key", "message": client.BAD_KEY}
    assert sql.execute("SELECT count(*) FROM user_secret").fetchone() == (0,)


async def test_nothing_is_saved_when_openrouter_cannot_be_reached(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def down(api_key: str, wait_s: float = 0, **_: Any) -> client.KeyStatus:
        raise client.ProviderUnreachable(client.UNREACHABLE)

    monkeypatch.setattr(client, "check_key", down)
    refused = await api.put("/api/profile/api-key", json={"api_key": KEY})
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "provider_unreachable"
    assert sql.execute("SELECT count(*) FROM user_secret").fetchone() == (0,)


async def test_a_good_key_is_saved_sealed(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any]
) -> None:
    saved = await api.put("/api/profile/api-key", json={"api_key": KEY})
    assert saved.status_code == 200 and saved.json()["set"] is True
    stored = sql.execute("SELECT ciphertext FROM user_secret").fetchone()
    assert stored is not None and KEY.encode() not in bytes(stored[0])


# --- the model list ---------------------------------------------------------------------


async def test_only_models_that_return_json_are_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _openrouter(monkeypatch, {"models": (200, {"data": [
        {"id": "b/writes-json", "name": "Writes JSON",
         "supported_parameters": ["structured_outputs"],
         "pricing": {"prompt": "0.000003", "completion": "0.000015"}},
        {"id": "a/plain-text", "name": "Plain", "supported_parameters": ["temperature"]},
        {"id": "c/json-mode", "supported_parameters": ["response_format"], "pricing": {}},
    ]})})  # fmt: skip
    models = await REAL_LIST_MODELS(KEY)
    assert [m.id for m in models] == ["b/writes-json", "c/json-mode"]
    assert models[0].prompt_usd_per_mtok == 3.0 and models[0].completion_usd_per_mtok == 15.0
    assert models[1].name == "c/json-mode" and models[1].prompt_usd_per_mtok is None


async def test_the_model_list_comes_from_my_provider(api: httpx.AsyncClient) -> None:
    no_key = await api.get("/api/profile/api-key/models")
    assert no_key.status_code == 409 and no_key.json()["error"]["code"] == "no_key"

    await api.put("/api/profile/api-key", json={"api_key": KEY})
    listed = (await api.get("/api/profile/api-key/models")).json()
    assert [m["id"] for m in listed["models"]] == FAKE_MODELS
    assert listed["default_write"] == get_settings().jap_model_write


async def test_a_model_not_in_the_list_is_refused(api: httpx.AsyncClient) -> None:
    await api.put("/api/profile/api-key", json={"api_key": KEY})
    refused = await api.put("/api/profile/api-key/models", json={"model_write": "made-up/model-9"})
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "unknown_model"
    assert "made-up/model-9" in refused.json()["error"]["message"]

    picked = await api.put(
        "/api/profile/api-key/models",
        json={"model_extract": "deepseek/deepseek-chat", "model_write": None},
    )
    assert picked.status_code == 200
    assert picked.json()["model_extract"] == "deepseek/deepseek-chat"
    assert picked.json()["model_write"] is None


# --- what it changes about a model call ---------------------------------------------------


async def _parse(monkeypatch: pytest.MonkeyPatch, slot: str = "extract") -> LlmCall:
    monkeypatch.setattr(client, "chat", Stub([GOOD]))
    async with get_sessionmaker()() as session:
        await call(
            session, "resume_parse", {"resume_text": "Python"}, ParsedResume,
            sensitive=Sensitive(), slot=slot,  # type: ignore[arg-type]
        )  # fmt: skip
        return (await session.scalars(select(LlmCall))).one()


async def test_my_writing_model_is_used_for_my_cover_letter(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await api.put("/api/profile/api-key", json={"api_key": KEY})
    await api.put("/api/profile/api-key/models", json={"model_write": "anthropic/claude-opus-4.5"})
    row = await _parse(monkeypatch, slot="write")
    assert row.model == "anthropic/claude-opus-4.5" and row.billed_to == "byok"


async def test_with_no_choice_the_server_models_are_used(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await api.put("/api/profile/api-key", json={"api_key": KEY})
    await api.put("/api/profile/api-key/models", json={"model_write": "deepseek/deepseek-chat"})
    row = await _parse(monkeypatch, slot="extract")  # reading was left on the default
    assert row.model == get_settings().jap_model_extract


async def test_my_models_never_run_without_my_key(
    owner: uuid.UUID, api: httpx.AsyncClient, sql: psycopg.Connection[Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """The models belong to the key: once it is removed, the work is back on the server's
    models, so nobody's chosen model runs on JAP's key or the admin's credit."""
    await api.put("/api/profile/api-key", json={"api_key": KEY})
    await api.put("/api/profile/api-key/models", json={"model_write": "anthropic/claude-opus-4.5"})
    await api.delete("/api/profile/api-key")
    sql.execute("UPDATE app_user SET limit_ai_usd = 5 WHERE id = %s", (owner,))
    row = await _parse(monkeypatch, slot="write")
    assert row.model == get_settings().jap_model_write and row.billed_to == "user"
