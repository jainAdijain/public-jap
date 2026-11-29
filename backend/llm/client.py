"""OpenRouter chat client. The only module that talks to OpenRouter (a CI test checks this).

Call it through llm.call(), never directly, so every request is redacted and guarded first.
chat() takes only a GuardedBody, which llm.redact.guarded() alone can make (PRIV-4), and
refuses anything else at run time as well as in mypy.

check_key() and list_models() (Phase 7, BILL-3 and BILL-7) carry no prompt at all: they ask
OpenRouter whether a pasted key is good and which models it can use, before anything is
saved, so a wrong key is refused on the spot instead of failing a search hours later.
"""

import json
from dataclasses import dataclass
from typing import Any

import httpx

from config import get_settings
from llm.redact import GuardedBody

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class ModelCallError(Exception):
    """OpenRouter refused the request or answered with something unusable."""


class MissingApiKey(ModelCallError):
    """OPENROUTER_API_KEY is empty; retrying will not help."""


class OutOfCredits(ModelCallError):
    """OpenRouter answered 402: the account or the key's limit has too few credits left.
    Retrying will not help until credits are added, so callers stop rather than retry."""


OUT_OF_CREDITS = (
    "OpenRouter is out of credits. Add credits, or raise this key's limit, at "
    "openrouter.ai/settings/keys"
)


@dataclass
class ChatResult:
    content: str
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: float | None


def build_body(
    model: str,
    system: str,
    user: str,
    schema: dict[str, Any],
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    return {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": temperature,
        # Always capped: without it OpenRouter reserves the model's whole output limit
        # (64,000 for Sonnet) against the credits and answers 402 when they fall short.
        "max_tokens": max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "output", "strict": True, "schema": schema},
        },
        # PRD Privacy: only providers that do not log or train on prompts.
        "provider": {"data_collection": "deny"},
        "usage": {"include": True},
    }


async def chat(api_key: str, body: GuardedBody, wait_s: float = 120.0) -> ChatResult:
    if not isinstance(body, GuardedBody):
        raise TypeError("client.chat() sends only a body that passed llm.redact.guarded()")
    if not api_key:
        raise MissingApiKey("OPENROUTER_API_KEY is not set in .env")
    async with httpx.AsyncClient(timeout=wait_s) as client:
        resp = await client.post(
            get_settings().openrouter_url or OPENROUTER_URL,
            content=json.dumps(body),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "X-Title": "JAP",
            },
        )
    if resp.status_code >= 400:
        try:
            message = resp.json().get("error", {}).get("message", resp.text)
        except ValueError:
            message = resp.text
        # JAP-2: a spent key answers 403 "Key limit exceeded"; that is permanent, so it is
        # OutOfCredits too. Other 403s (moderation, policy) stay retryable.
        if resp.status_code == 402 or (
            resp.status_code == 403 and "limit exceeded" in str(message).lower()
        ):
            raise OutOfCredits(OUT_OF_CREDITS)
        raise ModelCallError(f"OpenRouter {resp.status_code}: {str(message)[:300]}")
    data = resp.json()
    try:
        choice = data["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelCallError("OpenRouter answered without a message") from exc
    if choice.get("finish_reason") == "length":
        raise ModelCallError(
            f"{body.get('model')} stopped at the {body.get('max_tokens')}-token limit"
        )
    usage = data.get("usage") or {}
    return ChatResult(
        content=content or "",
        tokens_in=usage.get("prompt_tokens"),
        tokens_out=usage.get("completion_tokens"),
        cost_usd=usage.get("cost"),
    )


# --- checking a key and listing its models (Phase 7) ----------------------------------------


class ProviderUnreachable(ModelCallError):
    """OpenRouter did not answer, or answered with a server error: try again later. Not a
    verdict on the key, so nothing is saved and nothing is refused for good."""


UNREACHABLE = "Couldn't reach OpenRouter to check this key. Try again in a minute."
BAD_KEY = "OpenRouter says this key is not valid. Check you copied all of it."
NO_CREDIT = "This key has no credit left. Add credit or raise its limit at openrouter.ai."


@dataclass
class KeyStatus:
    """What OpenRouter says about a key, before JAP stores it."""

    valid: bool
    message: str  # the sentence the screen shows when it is not valid
    credit_left_usd: float | None = None  # None: the key has no spending limit of its own


@dataclass
class ModelInfo:
    """One model a key can use, as the Settings dropdowns show it."""

    id: str
    name: str
    prompt_usd_per_mtok: float | None
    completion_usd_per_mtok: float | None


def _api_base() -> str:
    """https://openrouter.ai/api/v1, or the test stand-in's, from the chat address."""
    url = get_settings().openrouter_url or OPENROUTER_URL
    return url.rsplit("/chat/completions", 1)[0]


async def _get(path: str, api_key: str, wait_s: float) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=wait_s) as client:
            resp = await client.get(
                f"{_api_base()}{path}",
                headers={"Authorization": f"Bearer {api_key}", "X-Title": "JAP"},
            )
    except httpx.HTTPError as exc:
        raise ProviderUnreachable(UNREACHABLE) from exc
    if resp.status_code >= 500 or resp.status_code == 429:
        raise ProviderUnreachable(UNREACHABLE)
    return resp


async def check_key(api_key: str, wait_s: float = 15.0) -> KeyStatus:
    """Ask OpenRouter about this key. Costs nothing: GET /key reads the key's own record,
    no model runs. 401 and 403 are a wrong or revoked key; a limit used up is no credit."""
    resp = await _get("/key", api_key, wait_s)
    if resp.status_code in (401, 403):
        return KeyStatus(valid=False, message=BAD_KEY)
    if resp.status_code >= 400:
        raise ProviderUnreachable(UNREACHABLE)
    try:
        data = resp.json().get("data") or {}
    except ValueError as exc:
        raise ProviderUnreachable(UNREACHABLE) from exc
    remaining = data.get("limit_remaining")
    left = float(remaining) if isinstance(remaining, int | float) else None
    if left is not None and left <= 0:
        return KeyStatus(valid=False, message=NO_CREDIT, credit_left_usd=left)
    return KeyStatus(valid=True, message="", credit_left_usd=left)


def _per_mtok(price: Any) -> float | None:
    """OpenRouter prices per token, as a string; the screen shows dollars per million."""
    try:
        return round(float(price) * 1_000_000, 4)
    except (TypeError, ValueError):
        return None


async def list_models(api_key: str, wait_s: float = 20.0) -> list[ModelInfo]:
    """The models this key can call that can return JSON to a schema, which every JAP
    prompt needs (llm/call.py). A model without it is left out rather than offered and
    then failing on the first resume."""
    resp = await _get("/models", api_key, wait_s)
    if resp.status_code >= 400:
        raise ProviderUnreachable(UNREACHABLE)
    try:
        rows = resp.json().get("data") or []
    except ValueError as exc:
        raise ProviderUnreachable(UNREACHABLE) from exc
    out: list[ModelInfo] = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            continue
        params = row.get("supported_parameters") or []
        if "structured_outputs" not in params and "response_format" not in params:
            continue
        pricing = row.get("pricing") or {}
        out.append(
            ModelInfo(
                id=row["id"],
                name=str(row.get("name") or row["id"]),
                prompt_usd_per_mtok=_per_mtok(pricing.get("prompt")),
                completion_usd_per_mtok=_per_mtok(pricing.get("completion")),
            )
        )
    return sorted(out, key=lambda m: m.id)
