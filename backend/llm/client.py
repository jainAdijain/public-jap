"""The model client. The only module that talks to OpenRouter or any other AI provider (a CI
test checks this, PRIV-2).

Call it through llm.call(), never directly, so every request is redacted and guarded first.
chat() takes only a GuardedBody, which llm.redact.guarded() alone can make (PRIV-4), and
refuses anything else at run time as well as in mypy. The body carries where it is going
(GuardedBody.provider), so the guard has seen the request as it leaves for that provider.

check_key() and list_models() (Phase 7, BILL-3 and BILL-7) carry no prompt at all: they ask
the provider whether a pasted key is good and which models it can use, before anything is
saved, so a wrong key is refused on the spot instead of failing a search hours later.

Phase 7, PR 2 (BILL-8): besides OpenRouter, every provider in llm/providers.py speaks the
OpenAI-style chat API, so one request shape serves them all with three differences, which
build_body() applies: OpenRouter's own fields (`provider`, `usage`) go only to OpenRouter; a
provider that cannot hold a reply to a schema gets JSON mode with the schema in the system
prompt; and OpenAI's newer models take `max_completion_tokens` and no temperature. Only
OpenRouter reports what a call cost, so other providers' calls are logged with no cost: it
is the person's own money, outside JAP's budgets either way.

Phase 7, PR 3: Anthropic speaks its own Messages API, so it has its own adapter here
(_chat_anthropic), chosen by the provider's `api` field. The reply is held to the schema by
the Messages API's structured outputs (`output_config.format`), not by a forced tool call:
Anthropic's current models refuse a forced `tool_choice` with a 400 (decision 37). Requests
are plain httpx like every other provider's, not Anthropic's SDK, so the guard has seen
exactly the bytes that leave and the tests fake every provider the same way.
"""

import asyncio
import ipaddress
import json
import socket
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx

from config import get_settings
from llm import providers
from llm.providers import Provider
from llm.redact import GuardedBody

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class ModelCallError(Exception):
    """OpenRouter refused the request or answered with something unusable."""


class MissingApiKey(ModelCallError):
    """OPENROUTER_API_KEY is empty; retrying will not help."""


class OutOfCredits(ModelCallError):
    """OpenRouter answered 402: the account or the key's limit has too few credits left.
    Retrying will not help until credits are added, so callers stop rather than retry."""


class KeyUnusable(OutOfCredits):
    """The person's own key cannot be used until they act: the provider refused it, it is
    out of quota, the provider is turned off on this JAP, or no model is picked. An
    OutOfCredits, so every step that stops rather than retries on a spent key stops here."""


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


# The Messages API version JAP is written against (the anthropic-version header).
ANTHROPIC_VERSION = "2026-10-21"
# Anthropic's current models always think before they answer, and the thinking counts against
# max_tokens, so JAP's small per-purpose caps would cut answers off. On the person's own key
# the cap only bounds a runaway reply; they pay for what is used, not for the cap.
ANTHROPIC_MIN_TOKENS = 16_000

# Schema keywords Anthropic's structured outputs do not take. They are dropped from what is
# sent, and llm/call.py still checks every one when it validates the reply with Pydantic.
ANTHROPIC_DROPS = frozenset({
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "minLength", "maxLength", "pattern", "minItems", "maxItems", "uniqueItems",
})  # fmt: skip


def anthropic_schema(node: Any) -> Any:
    """The schema as Anthropic takes it: the keywords above removed, and every object closed
    (`additionalProperties: false`), which it requires of all of them, nested ones too."""
    if isinstance(node, list):
        return [anthropic_schema(n) for n in node]
    if not isinstance(node, dict):
        return node
    out: dict[str, Any] = {}
    for key, value in node.items():
        if key in ("properties", "$defs", "definitions") and isinstance(value, dict):
            # Field and model names, which may be any word ("pattern"): kept, never dropped.
            out[key] = {name: anthropic_schema(sub) for name, sub in value.items()}
        elif key not in ANTHROPIC_DROPS:
            out[key] = anthropic_schema(value)
    if out.get("type") == "object" or "properties" in out:
        out["additionalProperties"] = False
    return out


JSON_ONLY = "\n\nAnswer with one JSON object and nothing else. It must match this JSON schema:\n"


def build_body(
    model: str,
    system: str,
    user: str,
    schema: dict[str, Any],
    temperature: float,
    max_tokens: int,
    provider: str = providers.OPENROUTER,
) -> dict[str, Any]:
    p = providers.PROVIDERS.get(provider) or providers.PROVIDERS[providers.OPENROUTER]
    if p.api == "anthropic":
        # No temperature: Anthropic's API version 2026-10-21 refuses it on every model.
        return {
            "model": model,
            "max_tokens": max(max_tokens, ANTHROPIC_MIN_TOKENS),
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "output_config": {
                "format": {"type": "json_schema", "schema": anthropic_schema(schema)}
            },
        }
    if p.schema_mode == "json_object":
        # The provider promises JSON, not this JSON: the schema rides in the prompt and
        # llm/call.py validates the reply (one retry), as it does for every provider.
        system = system + JSON_ONLY + json.dumps(schema, ensure_ascii=False)
        response_format: dict[str, Any] = {"type": "json_object"}
    else:
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": "output", "strict": True, "schema": schema},
        }
    body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        # Always capped: without it OpenRouter reserves the model's whole output limit
        # (64,000 for Sonnet) against the credits and answers 402 when they fall short.
        p.max_tokens_key: max_tokens,
        "response_format": response_format,
    }
    if p.send_temperature:
        body["temperature"] = temperature
    if p.id == providers.OPENROUTER:
        # PRD Privacy: only providers that do not log or train on prompts.
        body["provider"] = {"data_collection": "deny"}
        body["usage"] = {"include": True}
    return body


class AddressNotAllowed(ModelCallError):
    """An Other provider's address that is not https or points at a private network."""


async def check_public_https(url: str) -> str:
    """The address, cleaned, if it is https and every address its host resolves to is
    public; else AddressNotAllowed. JAP's server sends the person's prompts there, so it
    must not be a way to reach the server's own network (the IDEA-13 check)."""
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise AddressNotAllowed("The address must start with https://")
    host = parts.hostname
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        try:
            infos = await asyncio.get_running_loop().getaddrinfo(host, parts.port or 443)
        except (socket.gaierror, UnicodeError) as exc:
            raise AddressNotAllowed(f"{host} could not be found") from exc
        addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    for ip in addresses:
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise AddressNotAllowed(f"{host} is not a public address")
    return f"https://{parts.netloc}{parts.path.rstrip('/')}"


def _openrouter_base() -> str:
    """https://openrouter.ai/api/v1, or the test stand-in's, from the chat address."""
    url = get_settings().openrouter_url or OPENROUTER_URL
    return url.rsplit("/chat/completions", 1)[0]


async def api_base(provider: str, base_url: str | None) -> str:
    """The provider's OpenAI-style API root, checked when it is the person's own."""
    p = providers.get(provider)
    if p is None:
        raise KeyUnusable(f"{provider} is not an AI provider JAP knows")
    if p.id == providers.OPENROUTER:
        return _openrouter_base()
    if p.id == providers.OTHER:
        return await check_public_https(base_url or "")
    return p.base_url


def _label(provider: str) -> str:
    p = providers.get(provider)
    return p.label if p else provider


def _is_anthropic(provider: str) -> bool:
    p = providers.get(provider)
    return p is not None and p.api == "anthropic"


def _headers(provider: str, api_key: str) -> dict[str, str]:
    """How each provider takes a key: Anthropic in x-api-key with its API version, every
    other provider as a Bearer token."""
    if _is_anthropic(provider):
        return {"x-api-key": api_key, "anthropic-version": ANTHROPIC_VERSION}
    headers = {"Authorization": f"Bearer {api_key}"}
    if provider == providers.OPENROUTER:
        headers["X-Title"] = "JAP"
    return headers


async def chat(api_key: str, body: GuardedBody, wait_s: float = 120.0) -> ChatResult:
    if not isinstance(body, GuardedBody):
        raise TypeError("client.chat() sends only a body that passed llm.redact.guarded()")
    if not api_key:
        raise MissingApiKey("OPENROUTER_API_KEY is not set in .env")
    if _is_anthropic(body.provider):
        return await _chat_anthropic(api_key, body, wait_s)
    if body.provider != providers.OPENROUTER:
        return await _chat_direct(api_key, body, wait_s)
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


async def _chat_direct(api_key: str, body: GuardedBody, wait_s: float) -> ChatResult:
    """A call to a provider other than OpenRouter, on the person's own key (BILL-8)."""
    label = _label(body.provider)
    base = await api_base(body.provider, body.base_url)
    try:
        async with httpx.AsyncClient(timeout=wait_s) as client:
            resp = await client.post(
                f"{base}/chat/completions",
                content=json.dumps(body),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
    except httpx.HTTPError as exc:
        raise ModelCallError(f"{label} did not answer: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        try:
            error = resp.json().get("error", {})
            message = str(error.get("message", resp.text) if isinstance(error, dict) else error)
        except ValueError:
            message = resp.text
        lowered = message.lower()
        if resp.status_code in (401, 403):
            raise KeyUnusable(f"{label} refused your key. Check it in Settings > Your plan.")
        if resp.status_code == 402 or "insufficient_quota" in lowered or "quota" in lowered:
            raise KeyUnusable(f"Your {label} key has no credit or quota left. Add some at {label}.")
        if resp.status_code == 404 and "model" in lowered:
            raise KeyUnusable(
                f"{label} does not offer {body.get('model')} to your key. "
                "Pick another model in Settings > Your plan."
            )
        raise ModelCallError(f"{label} {resp.status_code}: {message[:300]}")
    try:
        data = resp.json()
        choice = data["choices"][0]
        content = choice["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ModelCallError(f"{label} answered without a message") from exc
    if choice.get("finish_reason") == "length":
        cap = body.get("max_tokens") or body.get("max_completion_tokens")
        raise ModelCallError(f"{body.get('model')} stopped at the {cap}-token limit")
    usage = data.get("usage") or {}
    return ChatResult(
        content=content or "",
        tokens_in=usage.get("prompt_tokens"),
        tokens_out=usage.get("completion_tokens"),
        cost_usd=None,  # only OpenRouter says what a call cost
    )


async def _chat_anthropic(api_key: str, body: GuardedBody, wait_s: float) -> ChatResult:
    """A call to Anthropic's Messages API on the person's own key (Phase 7, PR 3). Its
    errors map to JAP's three, as every adapter's do: a refused key or no credit stops the
    work (KeyUnusable); anything else, overloaded (529) included, is tried again."""
    label = _label(body.provider)
    base = await api_base(body.provider, body.base_url)
    try:
        async with httpx.AsyncClient(timeout=wait_s) as client:
            resp = await client.post(
                f"{base}/messages",
                content=json.dumps(body),
                headers={**_headers(body.provider, api_key), "Content-Type": "application/json"},
            )
    except httpx.HTTPError as exc:
        raise ModelCallError(f"{label} did not answer: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        try:
            error = resp.json().get("error", {})
            message = str(error.get("message", resp.text) if isinstance(error, dict) else error)
        except ValueError:
            message = resp.text
        lowered = message.lower()
        if resp.status_code in (401, 403):
            raise KeyUnusable(f"{label} refused your key. Check it in Settings > Your plan.")
        if resp.status_code == 402 or "credit balance" in lowered or "billing" in lowered:
            raise KeyUnusable(f"Your {label} key has no credit left. Add some at {label}.")
        if resp.status_code == 404:
            raise KeyUnusable(
                f"{label} does not offer {body.get('model')} to your key. "
                "Pick another model in Settings > Your plan."
            )
        raise ModelCallError(f"{label} {resp.status_code}: {message[:300]}")
    try:
        data = resp.json()
        blocks = data["content"]
        text = "".join(
            b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise ModelCallError(f"{label} answered without a message") from exc
    stop = data.get("stop_reason")
    if stop == "max_tokens":
        raise ModelCallError(
            f"{body.get('model')} stopped at the {body.get('max_tokens')}-token limit"
        )
    if stop == "refusal":
        raise ModelCallError(f"{body.get('model')} declined to answer this request")
    usage = data.get("usage") or {}
    return ChatResult(
        content=text,
        tokens_in=usage.get("input_tokens"),
        tokens_out=usage.get("output_tokens"),
        cost_usd=None,  # only OpenRouter says what a call cost
    )


# --- checking a key and listing its models (Phase 7) ----------------------------------------


class ProviderUnreachable(ModelCallError):
    """The provider did not answer, or answered with a server error: try again later. Not a
    verdict on the key, so nothing is saved and nothing is refused for good."""


UNREACHABLE = "Couldn't reach OpenRouter to check this key. Try again in a minute."
BAD_KEY = "OpenRouter says this key is not valid. Check you copied all of it."
NO_CREDIT = "This key has no credit left. Add credit or raise its limit at openrouter.ai."


def unreachable(provider: str) -> str:
    return UNREACHABLE.replace("OpenRouter", _label(provider))


def bad_key(provider: str) -> str:
    return BAD_KEY.replace("OpenRouter", _label(provider))


@dataclass
class KeyStatus:
    """What the provider says about a key, before JAP stores it."""

    valid: bool
    message: str  # the sentence the screen shows when it is not valid
    credit_left_usd: float | None = None  # None: no limit known (OpenRouter only says)


@dataclass
class ModelInfo:
    """One model a key can use, as the Settings dropdowns show it."""

    id: str
    name: str
    prompt_usd_per_mtok: float | None
    completion_usd_per_mtok: float | None


async def _get(
    path: str, api_key: str, wait_s: float, provider: str = providers.OPENROUTER,
    base_url: str | None = None,
) -> httpx.Response:  # fmt: skip
    base = await api_base(provider, base_url)
    headers = _headers(provider, api_key)
    try:
        async with httpx.AsyncClient(timeout=wait_s) as client:
            resp = await client.get(f"{base}{path}", headers=headers)
    except httpx.HTTPError as exc:
        raise ProviderUnreachable(unreachable(provider)) from exc
    if resp.status_code >= 500 or resp.status_code == 429:
        raise ProviderUnreachable(unreachable(provider))
    return resp


async def check_key(
    api_key: str, wait_s: float = 15.0, provider: str = providers.OPENROUTER,
    base_url: str | None = None,
) -> KeyStatus:  # fmt: skip
    """Ask the provider about this key without running a model. OpenRouter's GET /key reads
    the key's own record, limit included; any other provider is asked for its model list,
    which needs a good key and costs nothing. 401 and 403 are a wrong or revoked key."""
    path = "/key" if provider == providers.OPENROUTER else "/models"
    resp = await _get(path, api_key, wait_s, provider, base_url)
    if resp.status_code in (401, 403):
        return KeyStatus(valid=False, message=bad_key(provider))
    if resp.status_code >= 400:
        raise ProviderUnreachable(unreachable(provider))
    if provider != providers.OPENROUTER:
        return KeyStatus(valid=True, message="")
    try:
        data = resp.json().get("data") or {}
    except ValueError as exc:
        raise ProviderUnreachable(unreachable(provider)) from exc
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


async def list_models(
    api_key: str, wait_s: float = 20.0, provider: str = providers.OPENROUTER,
    base_url: str | None = None,
) -> list[ModelInfo]:  # fmt: skip
    """The models this key can call. From OpenRouter, only those that can return JSON to a
    schema, which every JAP prompt needs (llm/call.py), with their prices. Other providers
    do not say what a model can do, so their list is every chat model, and JAP's check
    (the Test button) is what says whether one answers in the JSON JAP needs."""
    # Anthropic pages its list 20 at a time unless asked for more; 1,000 is its most.
    path = "/models?limit=1000" if _is_anthropic(provider) else "/models"
    resp = await _get(path, api_key, wait_s, provider, base_url)
    if resp.status_code >= 400:
        raise ProviderUnreachable(unreachable(provider))
    try:
        rows = resp.json().get("data") or []
    except ValueError as exc:
        raise ProviderUnreachable(unreachable(provider)) from exc
    out: list[ModelInfo] = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            continue
        model_id = row["id"].removeprefix("models/")  # Gemini's compatible list
        if provider != providers.OPENROUTER:
            if not any(word in model_id.lower() for word in providers.NOT_CHAT):
                name = str(row.get("display_name") or model_id)  # Anthropic names them
                out.append(ModelInfo(model_id, name, None, None))
            continue
        params = row.get("supported_parameters") or []
        if "structured_outputs" not in params and "response_format" not in params:
            continue
        pricing = row.get("pricing") or {}
        out.append(
            ModelInfo(
                id=model_id,
                name=str(row.get("name") or model_id),
                prompt_usd_per_mtok=_per_mtok(pricing.get("prompt")),
                completion_usd_per_mtok=_per_mtok(pricing.get("completion")),
            )
        )
    return sorted(out, key=lambda m: m.id)


def default_models(provider: Provider, offered: set[str]) -> tuple[str | None, str | None]:
    """The provider's suggested reading and writing models, each only if this key is
    offered it: a model a provider has renamed is never picked for anyone unseen."""
    pick = [m if m in offered else None for m in (provider.default_extract, provider.default_write)]
    return pick[0], pick[1]
