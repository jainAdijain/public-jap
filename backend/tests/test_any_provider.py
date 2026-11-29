"""A key from any provider, not only OpenRouter (Phase 7, PR 2 and PR 3: BILL-8, PRIV-1,
PRIV-2)."""

import base64
import json
import os
from typing import Any

import httpx
import psycopg
import pytest
from sqlalchemy import select

import llm.client as client
from config import get_settings
from database.models import LlmCall
from database.session import get_sessionmaker
from llm import call, providers
from schemas.resume import ParsedResume
from tests.test_llm_call import GOOD, RESUME
from tests.test_redact import ME

KEY = "sk-test-" + "a" * 40
REAL_CHECK_KEY = client.check_key
REAL_LIST_MODELS = client.list_models
REAL_HTTPX = httpx.AsyncClient
PERSONAL = ["asha", "rao", "example.com", "98765", "asharao"]
EVERY = ",".join(providers.PROVIDERS)
PUBLIC_OTHER = "https://93.184.216.34/v1"  # a literal public address: no DNS in the test


@pytest.fixture(autouse=True)
def master_key(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JAP_SECRET_KEY", base64.b64encode(os.urandom(32)).decode())
    get_settings.cache_clear()


def offer(monkeypatch: pytest.MonkeyPatch, ids: str) -> None:
    monkeypatch.setenv("JAP_AI_PROVIDERS", ids)
    get_settings.cache_clear()


class FakeProvider:
    """Every provider's HTTP API at once: records each request, answers chat with replies."""

    def __init__(self, replies: list[str], status: int = 200) -> None:
        self.replies = replies
        self.status = status
        self.requests: list[httpx.Request] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"message": "nope"}})
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "models/m-1"}]})
        content = self.replies.pop(0)
        if req.url.path.endswith("/messages"):  # Anthropic's Messages API (PR 3)
            return httpx.Response(200, json={
                "content": [
                    {"type": "thinking", "thinking": ""},
                    {"type": "text", "text": content},
                ],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 12, "output_tokens": 7},
            })  # fmt: skip
        return httpx.Response(200, json={
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        })  # fmt: skip

    def install(self, monkeypatch: pytest.MonkeyPatch) -> "FakeProvider":
        def fake(**kw: Any) -> Any:
            return REAL_HTTPX(transport=httpx.MockTransport(self), **kw)

        monkeypatch.setattr(httpx, "AsyncClient", fake)
        return self


async def save(api: httpx.AsyncClient, provider: str, **extra: Any) -> httpx.Response:
    return await api.put(
        "/api/profile/api-key", json={"api_key": KEY, "provider": provider, **extra}
    )


async def pick(api: httpx.AsyncClient, extract: str, write: str) -> None:
    picked = await api.put(
        "/api/profile/api-key/models", json={"model_extract": extract, "model_write": write}
    )
    assert picked.status_code == 200, picked.text


async def parse() -> None:
    async with get_sessionmaker()() as session:
        await call(session, "resume_parse", {"resume_text": RESUME}, ParsedResume, sensitive=ME)


# --- which providers are offered ------------------------------------------------------------


async def test_only_offered_providers_are_listed_and_saved(api: httpx.AsyncClient) -> None:
    """By default the providers whose API terms say they do not train on API data; any
    other is refused until the admin lists it in JAP_AI_PROVIDERS (decision 36)."""
    listed = [p["id"] for p in (await api.get("/api/profile/api-key/providers")).json()]
    assert listed == ["openrouter", "openai", "anthropic", "gemini", "xai"]
    refused = await save(api, "deepseek")
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "provider_not_offered"


async def test_the_admin_can_offer_more_providers(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    offer(monkeypatch, "openrouter,deepseek,other")
    listed = (await api.get("/api/profile/api-key/providers")).json()
    assert [p["id"] for p in listed] == ["openrouter", "deepseek", "other"]
    assert [p["needs_base_url"] for p in listed] == [False, False, True]
    assert (await save(api, "deepseek")).status_code == 200


# --- the key, checked and kept one at a time --------------------------------------------------


async def test_a_wrong_key_for_any_provider_is_refused_and_not_saved(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client, "check_key", REAL_CHECK_KEY)
    FakeProvider([], status=401).install(monkeypatch)
    refused = await save(api, "openai")
    assert refused.status_code == 422
    assert refused.json()["error"]["message"] == client.bad_key("openai")
    assert "OpenAI says this key is not valid" in refused.json()["error"]["message"]
    assert sql.execute("SELECT count(*) FROM user_secret").fetchone() == (0,)


async def test_a_key_for_another_provider_replaces_the_old_one(
    api: httpx.AsyncClient, sql: psycopg.Connection[Any]
) -> None:
    await save(api, "openrouter")
    saved = (await save(api, "xai")).json()
    assert saved["provider"] == "xai" and saved["provider_label"] == "xAI (Grok)"
    assert sql.execute("SELECT kind FROM user_secret").fetchall() == [("xai",)]


async def test_a_providers_suggested_models_are_picked_only_if_my_key_has_them(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def models(api_key: str, wait_s: float = 0, **_: Any) -> list[client.ModelInfo]:
        return [client.ModelInfo("gpt-5-mini", "gpt-5-mini", None, None)]

    monkeypatch.setattr(client, "list_models", models)
    saved = (await save(api, "openai")).json()
    # gpt-5-mini is offered to this key, gpt-5 is not: only the one that exists is chosen.
    assert saved["model_extract"] == "gpt-5-mini" and saved["model_write"] is None


async def test_a_custom_address_on_a_private_network_is_refused(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    offer(monkeypatch, "other")
    for address in ("https://10.0.0.5/v1", "http://api.example.org/v1", "https://localhost/v1",
                    "https://169.254.169.254/latest", ""):  # fmt: skip
        refused = await save(api, "other", base_url=address)
        assert refused.status_code == 422, address
        assert refused.json()["error"]["code"] == "bad_address", address
    saved = (await save(api, "other", base_url=PUBLIC_OTHER + "/")).json()
    assert saved["provider"] == "other" and saved["base_url"] == PUBLIC_OTHER


# --- what it changes about a model call -----------------------------------------------------


async def test_a_deepseek_key_is_used_for_my_work_and_billed_to_me(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    offer(monkeypatch, "deepseek")
    await save(api, "deepseek")
    await pick(api, "deepseek/deepseek-chat", "deepseek/deepseek-chat")
    fake = FakeProvider([GOOD]).install(monkeypatch)
    await parse()
    sent = fake.requests[-1]
    assert sent.url.host == "api.deepseek.com" and sent.headers["authorization"] == f"Bearer {KEY}"
    async with get_sessionmaker()() as session:
        row = (await session.scalars(select(LlmCall))).one()
        assert (row.provider, row.billed_to, row.model) == (
            "deepseek", "byok", "deepseek/deepseek-chat"
        )  # fmt: skip
        assert row.guarded is True and row.cost_usd is None  # only OpenRouter reports cost


async def test_every_provider_gets_only_redacted_text(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PRIV-1 for every provider: a resume full of the person's details goes through each
    one's adapter, and nothing personal reaches any of them."""
    offer(monkeypatch, EVERY)
    for p in providers.PROVIDERS.values():
        extra = {"base_url": PUBLIC_OTHER} if p.id == providers.OTHER else {}
        assert (await save(api, p.id, **extra)).status_code == 200, p.id
        await pick(api, "openai/gpt-5.6-luna", "openai/gpt-5.6-luna")
        fake = FakeProvider([GOOD]).install(monkeypatch)
        await parse()
        body = fake.requests[-1].content.decode().lower()
        for value in PERSONAL:
            assert value not in body, f"{value!r} reached {p.id}"
        expected = "openrouter.ai" if p.id == providers.OPENROUTER else (
            "93.184.216.34" if p.id == providers.OTHER else p.base_url.split("/")[2]
        )  # fmt: skip
        assert fake.requests[-1].url.host == expected


async def test_json_mode_reply_is_validated_and_retried_once(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A provider that promises JSON but not this JSON gets the schema in its system
    prompt, and a reply that does not fit is asked again once, as for every provider."""
    offer(monkeypatch, "groq")
    await save(api, "groq")
    await pick(api, "openai/gpt-5.6-luna", "openai/gpt-5.6-luna")
    fake = FakeProvider(['{"not": "it"}', GOOD]).install(monkeypatch)
    await parse()
    first = json.loads(fake.requests[0].content)
    assert first["response_format"] == {"type": "json_object"}
    assert "JSON schema" in first["messages"][0]["content"]
    assert "provider" not in first and len(fake.requests) == 2


async def test_openai_gets_its_own_token_cap_and_no_temperature(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await save(api, "openai")
    await pick(api, "openai/gpt-5.6-luna", "openai/gpt-5.6-luna")
    fake = FakeProvider([GOOD]).install(monkeypatch)
    await parse()
    sent = json.loads(fake.requests[-1].content)
    assert "max_completion_tokens" in sent and "max_tokens" not in sent
    assert "temperature" not in sent


async def test_a_refused_key_stops_instead_of_retrying(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await save(api, "xai")
    await pick(api, "openai/gpt-5.6-luna", "openai/gpt-5.6-luna")
    FakeProvider([], status=401).install(monkeypatch)
    with pytest.raises(client.KeyUnusable, match="refused your key"):
        await parse()


async def test_with_no_model_picked_a_direct_provider_asks_me_to_pick(
    api: httpx.AsyncClient,
) -> None:
    await save(api, "gemini")  # the stand-in list has none of Gemini's suggestions
    with pytest.raises(client.KeyUnusable, match="Pick your reading model"):
        await parse()


async def test_a_provider_turned_off_stops_my_ai_with_the_reason(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The admin takes a provider off the list after someone chose it: their AI stops and
    says so, rather than moving onto JAP's key."""
    await save(api, "openai")
    await pick(api, "openai/gpt-5.6-luna", "openai/gpt-5.6-luna")
    offer(monkeypatch, "openrouter")
    assert (await api.get("/api/profile/api-key")).json()["provider_offered"] is False
    with pytest.raises(client.KeyUnusable, match="not offered on this JAP"):
        await parse()


# --- the Test button and the provider's own lists -----------------------------------------------


async def test_the_test_button_says_whether_my_model_answers(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await save(api, "xai")
    await pick(api, "openai/gpt-5.6-luna", "openai/gpt-5.6-luna")
    FakeProvider(['{"ok": true, "reply": "pong"}']).install(monkeypatch)
    passed = (await api.post("/api/profile/api-key/test")).json()
    assert passed["ok"] is True and passed["model"] == "openai/gpt-5.6-luna"

    FakeProvider([], status=401).install(monkeypatch)
    failed = (await api.post("/api/profile/api-key/test")).json()
    assert failed["ok"] is False and "refused your key" in failed["message"]


async def test_a_direct_providers_key_is_checked_on_its_model_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeProvider([]).install(monkeypatch)
    good = await REAL_CHECK_KEY(KEY, provider="mistral")
    assert good.valid is True and fake.requests[-1].url.host == "api.mistral.ai"
    assert fake.requests[-1].url.path == "/v1/models"
    FakeProvider([], status=403).install(monkeypatch)
    assert (await REAL_CHECK_KEY(KEY, provider="mistral")).valid is False


async def test_a_direct_providers_list_drops_models_that_are_not_for_chat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def answer(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [
            {"id": "models/gemini-2.5-pro"}, {"id": "models/text-embedding-004"},
            {"id": "models/imagen-4"}, {"id": "models/gemini-2.5-flash"},
        ]})  # fmt: skip

    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: REAL_HTTPX(transport=httpx.MockTransport(answer), **kw)
    )
    models = await REAL_LIST_MODELS(KEY, provider="gemini")
    assert [m.id for m in models] == ["gemini-2.5-flash", "gemini-2.5-pro"]


# --- Anthropic's own Messages API (PR 3) ---------------------------------------------------------


def anthropic_answers(*answers: tuple[int, dict[str, Any]]) -> FakeProvider:
    """A stand-in Anthropic that gives these status codes and bodies, in turn."""
    fake = FakeProvider([])
    queue = list(answers)

    def answer(req: httpx.Request) -> httpx.Response:
        fake.requests.append(req)
        status, body = queue.pop(0)
        return httpx.Response(status, json=body)

    fake.__call__ = answer  # type: ignore[method-assign]
    return fake


def reply(text: str, stop: str = "end_turn") -> tuple[int, dict[str, Any]]:
    return 200, {"content": [{"type": "text", "text": text}], "stop_reason": stop, "usage": {}}


def install(monkeypatch: pytest.MonkeyPatch, fake: FakeProvider) -> FakeProvider:
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: REAL_HTTPX(transport=httpx.MockTransport(fake.__call__), **kw),
    )
    return fake


async def test_an_anthropic_key_is_sent_to_the_messages_api_in_its_own_shape(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Anthropic takes the key in x-api-key with its API version, the system prompt on its
    own, and the schema as a structured output: no forced tool call, which its current models
    refuse, and no temperature, which its API version refuses (decision 37)."""
    await save(api, "anthropic")
    await pick(api, "openai/gpt-5.6-luna", "anthropic/claude-opus-4.5")
    fake = FakeProvider([GOOD]).install(monkeypatch)
    await parse()
    sent = fake.requests[-1]
    assert (sent.url.host, sent.url.path) == ("api.anthropic.com", "/v1/messages")
    assert sent.headers["x-api-key"] == KEY and "authorization" not in sent.headers
    assert sent.headers["anthropic-version"] == client.ANTHROPIC_VERSION
    body = json.loads(sent.content)
    assert body["model"] == "openai/gpt-5.6-luna" and isinstance(body["system"], str)
    assert [m["role"] for m in body["messages"]] == ["user"]
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["max_tokens"] >= client.ANTHROPIC_MIN_TOKENS
    for absent in ("temperature", "tool_choice", "tools", "response_format", "provider"):
        assert absent not in body
    async with get_sessionmaker()() as session:
        row = (await session.scalars(select(LlmCall))).one()
        assert (row.provider, row.billed_to, row.guarded) == ("anthropic", "byok", True)
        assert (row.tokens_in, row.tokens_out, row.cost_usd) == (12, 7, None)


def test_anthropics_schema_drops_what_it_cannot_take_and_closes_every_object() -> None:
    schema = {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "maxLength": 80, "pattern": "^a"},
            "years": {"type": "integer", "minimum": 0},
            "jobs": {"type": "array", "maxItems": 5, "items": {"$ref": "#/$defs/Job"}},
        },
        "$defs": {"Job": {"type": "object", "properties": {"title": {"type": "string"}}}},
    }
    sent = client.anthropic_schema(schema)
    assert list(sent["properties"]) == ["pattern", "years", "jobs"]  # field names are kept
    assert sent["properties"]["pattern"] == {"type": "string"}
    assert sent["properties"]["years"] == {"type": "integer"}
    assert "maxItems" not in sent["properties"]["jobs"]
    assert sent["additionalProperties"] is False
    assert sent["$defs"]["Job"]["additionalProperties"] is False


async def test_an_anthropic_reply_cut_short_or_declined_is_an_error_not_an_answer(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await save(api, "anthropic")
    await pick(api, "openai/gpt-5.6-luna", "anthropic/claude-opus-4.5")
    install(monkeypatch, anthropic_answers(reply('{"name": "[NAME]"', stop="max_tokens")))
    with pytest.raises(client.ModelCallError, match="token limit"):
        await parse()
    install(monkeypatch, anthropic_answers(reply("", stop="refusal")))
    with pytest.raises(client.ModelCallError, match="declined"):
        await parse()


async def test_an_anthropic_key_refused_or_out_of_credit_stops_with_the_reason(
    api: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await save(api, "anthropic")
    await pick(api, "openai/gpt-5.6-luna", "anthropic/claude-opus-4.5")
    low = {"type": "error", "error": {"type": "invalid_request_error",
           "message": "Your credit balance is too low to access the Anthropic API."}}  # fmt: skip
    install(monkeypatch, anthropic_answers((400, low)))
    with pytest.raises(client.KeyUnusable, match="no credit left"):
        await parse()
    bad = {
        "type": "error",
        "error": {"type": "authentication_error", "message": "invalid x-api-key"},
    }
    install(monkeypatch, anthropic_answers((401, bad)))
    with pytest.raises(client.KeyUnusable, match="refused your key"):
        await parse()
    busy = {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}
    install(monkeypatch, anthropic_answers((529, busy)))
    with pytest.raises(client.ModelCallError) as caught:
        await parse()
    assert not isinstance(caught.value, client.KeyUnusable)  # tried again later, not stopped


async def test_an_anthropic_key_is_checked_and_its_models_listed_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    listing = {"data": [
        {"type": "model", "id": "claude-opus-5-5", "display_name": "Claude Opus 5.5"},
        {"type": "model", "id": "claude-haiku-5-5", "display_name": "Claude Haiku 5.5"},
    ], "has_more": False}  # fmt: skip
    fake = install(monkeypatch, anthropic_answers((200, listing), (200, listing)))
    assert (await REAL_CHECK_KEY(KEY, provider="anthropic")).valid is True
    models = await REAL_LIST_MODELS(KEY, provider="anthropic")
    assert [(m.id, m.name) for m in models] == [
        ("claude-haiku-5-5", "Claude Haiku 5.5"), ("claude-opus-5-5", "Claude Opus 5.5")
    ]  # fmt: skip
    assert fake.requests[-1].url.params["limit"] == "1000"
    assert fake.requests[-1].headers["x-api-key"] == KEY
    install(monkeypatch, anthropic_answers((401, {"error": {"message": "invalid x-api-key"}})))
    refused = await REAL_CHECK_KEY(KEY, provider="anthropic")
    assert refused.valid is False and "Anthropic (Claude) says" in refused.message
