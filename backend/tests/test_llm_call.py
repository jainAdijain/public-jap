import json
import sys
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select

import llm.client as client
from database.models import LlmCall
from database.session import get_sessionmaker
from llm import PersonalDataBlocked, SpendCapReached, call
from llm.redact import GuardedBody, Redaction, Sensitive, guarded
from schemas.resume import ParsedResume
from tests.test_redact import ME

# Every model call is someone's (PRD S12): these run as the owner, as a request would.
pytestmark = pytest.mark.usefixtures("owner")

RESUME = (
    "Asha Rao, asha.rao@example.com, +91 98765 43210, github.com/asharao\n"
    "Backend engineer: Python, FastAPI, Postgres."
)


class Stub:
    """Stands in for OpenRouter and fails the test if it ever sees a personal value."""

    def __init__(self, replies: list[str], cost: float = 0.001) -> None:
        self.replies = replies
        self.cost = cost
        self.bodies: list[dict[str, Any]] = []

    async def __call__(self, api_key: str, body: dict[str, Any], wait_s: float = 0) -> Any:
        dumped = json.dumps(body).lower()
        for value in ["asha", "rao", "example.com", "98765", "asharao", "lake road"]:
            assert value not in dumped, f"{value!r} reached the model"
        assert body["provider"] == {"data_collection": "deny"}
        self.bodies.append(body)
        return client.ChatResult(self.replies.pop(0), 10, 5, self.cost)


GOOD = json.dumps({"skills": ["python"], "titles": ["Backend Engineer"], "years_experience": 5})


async def _count() -> int:
    async with get_sessionmaker()() as session:
        return int(await session.scalar(select(func.count()).select_from(LlmCall)) or 0)


async def test_call_redacts_logs_and_validates(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    stub = Stub([GOOD])
    monkeypatch.setattr(client, "chat", stub)
    async with get_sessionmaker()() as session:
        result = await call(
            session,
            "resume_parse",
            {"resume_text": RESUME},
            ParsedResume,
            sensitive=ME,
            generic_redact=frozenset({"resume_text"}),
        )
    assert result.output.skills == ["python"]
    assert "[NAME]" in result.model_input and "Python, FastAPI" in result.model_input
    async with get_sessionmaker()() as session:
        row = await session.scalar(select(LlmCall))
    assert row is not None and float(row.cost_usd or 0) == 0.001
    assert len(row.input_sha256) == 64 and row.purpose == "resume_parse"


async def test_one_retry_on_invalid_output(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client, "chat", Stub(["not json", GOOD]))
    async with get_sessionmaker()() as session:
        result = await call(
            session, "resume_parse", {"resume_text": "Python"}, ParsedResume, sensitive=Sensitive()
        )
    assert result.output.titles == ["Backend Engineer"]
    assert await _count() == 2


async def test_json_in_a_fence_or_sentence_is_accepted(
    db: str, monkeypatch: pytest.MonkeyPatch
) -> None:  # fmt: skip
    """Not every provider behind a model id honours response_format (the writer bug)."""
    monkeypatch.setattr(client, "chat", Stub([f"```json\n{GOOD}\n```", f"Here it is: {GOOD}"]))
    async with get_sessionmaker()() as session:
        for _ in range(2):
            result = await call(
                session, "resume_parse", {"resume_text": "Python"}, ParsedResume,
                sensitive=Sensitive(),
            )  # fmt: skip
            assert result.output.titles == ["Backend Engineer"]
    assert await _count() == 2


async def test_two_invalid_replies_are_logged_as_errors(
    db: str, monkeypatch: pytest.MonkeyPatch
) -> None:  # fmt: skip
    monkeypatch.setattr(client, "chat", Stub(["I'd love to work at Acme.", "Still prose."]))
    async with get_sessionmaker()() as session:
        with pytest.raises(client.ModelCallError, match="without the JSON asked for"):
            await call(
                session, "resume_parse", {"resume_text": "Python"}, ParsedResume,
                sensitive=Sensitive(),
            )  # fmt: skip
        rows = (await session.scalars(select(LlmCall))).all()
    assert [r.error for r in rows] == ["Output did not match the schema"] * 2


async def test_guard_blocks_and_nothing_is_sent(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    stub = Stub([GOOD])
    monkeypatch.setattr(client, "chat", stub)
    # Simulate a redaction miss: the guard must still stop the call.
    monkeypatch.setattr(
        sys.modules["llm.call"], "redact", lambda text, values, generic=False: Redaction(text, {})
    )
    async with get_sessionmaker()() as session:
        with pytest.raises(PersonalDataBlocked):
            await call(session, "resume_parse", {"resume_text": RESUME}, ParsedResume, sensitive=ME)
    assert stub.bodies == []
    async with get_sessionmaker()() as session:
        row = await session.scalar(select(LlmCall))
    assert row is not None and row.blocked


async def test_spend_cap_stops_calls(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from config import get_settings

    monkeypatch.setattr(get_settings(), "jap_total_cost_cap_usd", 2.0)  # the admin's bound
    monkeypatch.setattr(client, "chat", Stub([GOOD, GOOD], cost=2.5))
    async with get_sessionmaker()() as session:
        await call(
            session, "resume_parse", {"resume_text": "Python"}, ParsedResume, sensitive=Sensitive()
        )
        with pytest.raises(SpendCapReached):
            await call(
                session,
                "resume_parse",
                {"resume_text": "Python"},
                ParsedResume,
                sensitive=Sensitive(),
            )


async def test_every_call_caps_max_tokens(db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without a cap OpenRouter reserves the model's whole output (64,000 for Sonnet)
    against the credits and answers 402 well before they run out."""
    stub = Stub([GOOD, GOOD])
    monkeypatch.setattr(client, "chat", stub)
    async with get_sessionmaker()() as session:
        await call(
            session, "resume_parse", {"resume_text": "Python"}, ParsedResume, sensitive=Sensitive()
        )
        await call(
            session, "resume_parse", {"resume_text": "Python"}, ParsedResume,
            sensitive=Sensitive(), max_tokens=900,
        )  # fmt: skip
    assert [b["max_tokens"] for b in stub.bodies] == [6_000, 900]


def _body() -> GuardedBody:
    """A small request that has been through the guard, as llm.call() hands it over."""
    body = client.build_body("m", "s", "u", {}, 0.0, 100)
    return guarded(body, json.dumps(body), Sensitive())


def _openrouter(monkeypatch: pytest.MonkeyPatch, status: int, payload: dict[str, Any]) -> None:
    real = httpx.AsyncClient

    def fake(**kw: Any) -> Any:
        transport = httpx.MockTransport(lambda _req: httpx.Response(status, json=payload))
        return real(transport=transport, **kw)

    monkeypatch.setattr(httpx, "AsyncClient", fake)


async def test_402_is_out_of_credits_without_the_key_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    _openrouter(monkeypatch, 402, {"error": {"message": (
        "This request requires more credits, or fewer max_tokens. You requested up to 64000 "
        "tokens, but can only afford 62635. To increase, visit "
        "https://openrouter.ai/workspaces/default/keys/0123abcd and adjust the key's limit."
    )}})  # fmt: skip
    with pytest.raises(client.OutOfCredits) as exc:
        await client.chat("key", _body())
    assert "out of credits" in str(exc.value) and "0123abcd" not in str(exc.value)


async def test_a_403_key_limit_exceeded_is_out_of_credits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _openrouter(monkeypatch, 403, {"error": {"message": "Key limit exceeded (total limit)"}})
    with pytest.raises(client.OutOfCredits):
        await client.chat("key", _body())


async def test_any_other_403_stays_a_retryable_model_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _openrouter(monkeypatch, 403, {"error": {"message": "Flagged by moderation"}})
    with pytest.raises(client.ModelCallError) as exc:
        await client.chat("key", _body())
    assert not isinstance(exc.value, client.OutOfCredits)


async def test_a_reply_cut_off_at_max_tokens_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _openrouter(monkeypatch, 200, {"choices": [
        {"message": {"content": '{"answer": "I'}, "finish_reason": "length"}
    ]})  # fmt: skip
    with pytest.raises(client.ModelCallError, match="100-token limit"):
        await client.chat("key", _body())


# --- PRIV-4: the guard is on the record and cannot be stepped around ---------------------


async def test_an_adapter_takes_only_a_guarded_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """A plain dict, even a well-formed request, is refused before anything is sent: only
    llm.redact.guarded() makes the body client.chat() takes, and nothing outside it can."""
    _openrouter(monkeypatch, 200, {"choices": [{"message": {"content": "{}"}}]})
    plain = client.build_body("m", "s", "u", {}, 0.0, 100)
    with pytest.raises(TypeError):
        await client.chat("key", plain)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        GuardedBody(plain)
    with pytest.raises(PersonalDataBlocked):
        guarded(plain, "write to asha.rao@example.com", ME)


async def test_every_llm_call_row_records_the_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """A call that went out says on its row that the guard passed and how many personal
    values redaction replaced; one the guard stopped says it was not sent."""
    monkeypatch.setattr(client, "chat", Stub([GOOD]))
    async with get_sessionmaker()() as session:
        await call(session, "resume_parse", {"resume_text": RESUME}, ParsedResume, sensitive=ME)
        sent = (await session.scalars(select(LlmCall))).one()
        assert sent.guarded is True and sent.blocked is False
        assert sent.redactions >= 3  # the name, the email, the phone at least

    def leaky(text: str, values: Sensitive, *, generic: bool = False) -> Redaction:
        return Redaction(text=text, links={})

    monkeypatch.setattr(sys.modules["llm.call"], "redact", leaky)
    async with get_sessionmaker()() as session:
        with pytest.raises(PersonalDataBlocked):
            await call(session, "resume_parse", {"resume_text": RESUME}, ParsedResume, sensitive=ME)
        rows = (await session.scalars(select(LlmCall).where(LlmCall.blocked))).all()
        assert len(rows) == 1 and rows[0].guarded is False
