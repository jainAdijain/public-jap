"""llm.call(): the one way to reach a chat model.

Redact every input, guard the outgoing body (and record on the llm_call row that it did,
PRIV-4), stop at the monthly spend cap (the user's own
allowance for work done for them, the service's budget for reading shared postings, and the
total across both: llm/spend.py), call OpenRouter, log the call (a hash of the input, never
the text), validate the JSON against the output model (one retry), and return it. The run
and application in the log context (observability/context.py) are written on the llm_call
row for the timeline (O8).
A reply that wraps the JSON in a code fence or a sentence is accepted: not every provider
behind a model id honours response_format. Restoring placeholders in the output is left
to the caller, which knows which fields may carry them.
"""

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import tenant
from database.models import LlmCall
from llm import client, providers
from llm.redact import PersonalDataBlocked, Sensitive, count_placeholders, guarded, redact
from llm.secrets import own_ai
from llm.spend import month_spend, system_spend, total_spend
from observability import context

PROMPTS = Path(__file__).parent / "prompts"
Out = TypeVar("Out", bound=BaseModel)
Slot = Literal["extract", "write"]

# Output caps per purpose, in tokens: room for the JSON the purpose asks for and some
# slack, never the model's whole output limit (llm/client.py build_body).
MAX_TOKENS = {
    "answer": 1_500,
    "check": 200,
    "claim_check": 2_000,
    "cover_letter": 2_000,
    "extract": 4_000,
    "resume_parse": 6_000,
    "same_job": 500,
}
DEFAULT_MAX_TOKENS = 4_000


class SpendCapReached(Exception):
    """This month's model spend has reached the user's allowance, the service's budget for
    shared postings, or the total limit."""


NO_AI_CREDIT = (
    "This account has no AI credit: add your own AI key in Settings, or ask the admin for credit"
)


class NoAiCredit(SpendCapReached):
    """The account has no allowance on JAP's key at all and no key of its own (launch
    decision D1). A SpendCapReached, so every step that stops at a cap stops here too, but
    with a message that says what to do instead of "Spend cap reached: $0.00 of $0.00"."""


@dataclass
class Prompt:
    version: str
    system: str
    user: str


def load_prompt(purpose: str, version: str = "v1") -> Prompt:
    text = (PROMPTS / f"{purpose}.{version}.md").read_text()
    system, user = text.split("\nUSER\n", 1)
    return Prompt(
        version=version, system=system.removeprefix("SYSTEM\n").strip(), user=user.strip()
    )


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema["additionalProperties"] = False
    schema["required"] = list(schema.get("properties", {}))
    return schema


def _json_text(content: str) -> str:
    """The JSON object in a reply, without a ```json fence or words around it."""
    text = content.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


@dataclass
class CallResult(Generic[Out]):
    output: Out
    model_input: str  # the redacted user message, exactly as sent
    links: dict[str, str]


async def call(
    session: AsyncSession,
    purpose: str,
    inputs: dict[str, str],
    output: type[Out],
    *,
    sensitive: Sensitive,
    slot: Slot = "extract",
    temperature: float = 0.0,
    generic_redact: frozenset[str] = frozenset(),
    version: str = "v1",
    max_tokens: int | None = None,
) -> CallResult[Out]:
    settings = get_settings()
    prompt = load_prompt(purpose, version)
    # Who this call is for: a user (their allowance pays) or the service (shared postings).
    user_id = tenant.of(session).user_id
    # A user who saved their own key pays for their own work with it (IDEA-19). Shared
    # work is never billed to one person's key, whoever happened to set the run going.
    own = await own_ai(session, user_id) if user_id else None
    own_key = own.key if own else None
    api_key = own_key or settings.openrouter_api_key
    billed_to = "byok" if own_key else "user" if user_id else "system"
    # BILL-7: on their own key, the models they picked; otherwise always the server's.
    default = settings.jap_model_extract if slot == "extract" else settings.jap_model_write
    chosen = (own.model_extract if slot == "extract" else own.model_write) if own else None
    model = chosen or default
    # BILL-8: their own key may be for another provider. Its models are that provider's, so
    # the server's OpenRouter ids are no default there; and a provider the admin has turned
    # off stops their AI with the reason rather than quietly moving it onto JAP's key.
    provider = own.provider if own else providers.OPENROUTER
    unusable: str | None = None
    if own:
        if provider not in {p.id for p in providers.enabled(settings.jap_ai_providers)}:
            p = providers.get(provider)
            unusable = (
                f"{p.label if p else provider} is not offered on this JAP any more. "
                "Choose another provider in Settings > Your plan."
            )
        elif provider != providers.OPENROUTER and not chosen:
            unusable = (
                f"Pick your {'reading' if slot == 'extract' else 'writing'} model in "
                "Settings > Your plan."
            )

    links: dict[str, str] = {}
    redacted: dict[str, str] = {}
    redactions = 0
    for key, value in inputs.items():
        r = redact(value, sensitive, generic=key in generic_redact)
        redacted[key] = r.text
        redactions += count_placeholders(r.text) - count_placeholders(value)
        links.update(r.links)
    user = prompt.user.format(**redacted)
    cap = max_tokens or MAX_TOKENS.get(purpose, DEFAULT_MAX_TOKENS)
    body = client.build_body(
        model, prompt.system, user, _schema(output), temperature, cap, provider=provider
    )
    body_text = json.dumps(body, ensure_ascii=False)
    input_sha = hashlib.sha256(body_text.encode()).hexdigest()

    def log(**fields: Any) -> LlmCall:
        row = LlmCall(
            purpose=purpose,
            model=model,
            prompt_version=prompt.version,
            input_sha256=input_sha,
            run_id=context.uuid_of("run_id"),
            application_id=context.uuid_of("application_id"),
            user_id=user_id,
            billed_to=billed_to,
            redactions=max(redactions, 0),
            provider=provider,
            **fields,
        )
        session.add(row)
        return row

    # PRIV-4: the only way to a GuardedBody, and so to client.chat(), is through the guard.
    try:
        request = guarded(
            body, body_text, sensitive, provider=provider, base_url=own.base_url if own else None
        )
    except PersonalDataBlocked as exc:
        log(blocked=True, error=str(exc))
        await session.commit()
        raise
    if unusable:
        log(error=unusable)
        await session.commit()
        raise client.KeyUnusable(unusable)

    # Their own key, their own bill: no allowance and no service budget to stop at.
    spend = None
    if own_key is None:
        spend = await (month_spend(session, user_id) if user_id else system_spend(session))
        if not spend.reached:
            spend = await total_spend(session)
    if spend is not None and spend.reached and user_id and spend.cap_usd <= 0:
        log(error="No AI credit")
        await session.commit()
        raise NoAiCredit(NO_AI_CREDIT)
    if spend is not None and spend.reached:
        log(error="Spend cap reached")
        await session.commit()
        raise SpendCapReached(
            f"Spend cap reached: ${spend.month_usd:.2f} of ${spend.cap_usd:.2f} this month"
        )

    last_error: ValidationError | None = None
    for _attempt in range(2):  # one retry on invalid output
        started = time.monotonic()
        try:
            result = await client.chat(api_key, request)
        except client.ModelCallError as exc:
            log(
                guarded=True,
                error=str(exc),
                latency_ms=int((time.monotonic() - started) * 1000),
            )
            await session.commit()
            raise
        row = log(
            guarded=True,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            cost_usd=result.cost_usd,
            latency_ms=int((time.monotonic() - started) * 1000),
        )
        try:
            parsed = output.model_validate_json(_json_text(result.content))
        except ValidationError as exc:
            last_error = exc
            row.error = "Output did not match the schema"
            await session.commit()
            continue
        await session.commit()
        return CallResult(output=parsed, model_input=user, links=links)
    assert last_error is not None
    first = last_error.errors()[0]
    raise client.ModelCallError(
        f"{model} answered twice without the JSON asked for ({first['msg']})"
    )
