"""/api/profile/api-key: the account's own AI key, its provider and its models.

IDEA-19 put an OpenRouter key here; Phase 7 widened it (BILL-3, BILL-7, BILL-8):

- The key is write-only. It goes in, is checked with its provider before it is stored (a
  call that runs no model), and only its last four characters ever come back.
- An account keeps one key at a time, for one provider from llm/providers.py that this JAP
  offers (JAP_AI_PROVIDERS). Saving a key for another provider replaces the old one.
- The reading and writing models are picked from the models that key can use, as its
  provider lists them, and only ever run on that key.
- The admin's rules (llm/rules.py, BILL-9) decide which providers are listed, which are shown
  blocked with the admin's reason, and which models may be picked.
- Test sends one tiny request with no personal data through llm.call(), so it passes the
  same redaction, guard and log as real work, and says whether the writing model answers in
  the JSON JAP needs.

Moved out of api/profile.py when it grew past one card's worth.
"""

import time
from collections.abc import Awaitable
from typing import TypeVar

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from api.errors import ApiError
from config import get_settings
from database import tenant
from database.models import UserSecret
from database.session import Session
from llm import Sensitive, call, client, providers, secrets
from llm import rules as ai_rules
from llm.call import SpendCapReached
from llm.redact import PersonalDataBlocked
from schemas.profile import (
    ApiKey,
    KeyTest,
    OwnModel,
    OwnModels,
    ProviderOut,
    SaveApiKey,
    SaveOwnModels,
)

router = APIRouter(prefix="/profile/api-key", tags=["own-ai"])
T = TypeVar("T")


async def _rules(session: AsyncSession) -> ai_rules.Rules:
    return await ai_rules.for_account(session, tenant.user_id(session))


def _defaults(provider: str) -> tuple[str, str]:
    """The models used when none is picked: the server's for OpenRouter, the provider's
    suggestions otherwise ("" for Other, where the person must pick)."""
    settings = get_settings()
    if provider == providers.OPENROUTER:
        return settings.jap_model_extract, settings.jap_model_write
    p = providers.get(provider)
    return (p.default_extract, p.default_write) if p else ("", "")


async def _key_out(session: AsyncSession) -> ApiKey:
    available = secrets.configured()
    rules = await _rules(session)
    row = await secrets.own_row(session, tenant.user_id(session))
    provider = row.kind if row else providers.OPENROUTER
    p = providers.get(provider)
    default_extract, default_write = _defaults(provider)
    return ApiKey(
        available=available,
        set=row is not None,
        hint=row.hint if row else "",
        saved_at=row.updated_at if row else None,
        model_extract=row.model_extract if row else None,
        model_write=row.model_write if row else None,
        default_extract=default_extract,
        default_write=default_write,
        provider=provider,
        provider_label=p.label if p else provider,
        base_url=row.base_url if row else None,
        provider_offered=rules.provider_offered(provider),
        stopped=rules.stopped(
            provider,
            (row.model_extract or default_extract, row.model_write or default_write),
        )
        if row
        else "",
    )


async def _checked(fn: Awaitable[T]) -> T:
    """A call to the provider on the account's behalf, with its failure said as an ApiError."""
    try:
        return await fn
    except client.ProviderUnreachable as exc:
        raise ApiError(503, "provider_unreachable", str(exc)) from exc
    except client.AddressNotAllowed as exc:
        raise ApiError(422, "bad_address", str(exc)) from exc


async def _open_own_key(session: AsyncSession) -> tuple[UserSecret, str]:
    """The saved row and its key in the clear, for asking the provider about it."""
    if not secrets.configured():
        raise ApiError(503, "secrets_unavailable", "This JAP cannot store keys yet. Ask the admin.")
    uid = tenant.user_id(session)
    row = await secrets.own_row(session, uid)
    if row is None:
        raise ApiError(409, "no_key", "Save your own key first")
    try:
        return row, secrets.open_sealed(row.ciphertext, row.nonce, uid, row.kind)
    except secrets.CannotOpen as exc:
        raise ApiError(409, "key_unreadable", str(exc)) from exc


@router.get("/providers", response_model=list[ProviderOut])
async def offered_providers(session: Session) -> list[ProviderOut]:
    """BILL-8: the providers this JAP lets an account bring a key for; BILL-9: with those the
    admin blocked for this account marked, so they show greyed out with the reason."""
    return [
        ProviderOut(
            id=p.id,
            label=p.label,
            key_url=p.key_url,
            key_hint=p.key_hint,
            note=p.note,
            needs_base_url=p.id == providers.OTHER,
            blocked=blocked,
        )
        for p, blocked in (await _rules(session)).listed()
    ]


@router.get("", response_model=ApiKey)
async def get_api_key(session: Session) -> ApiKey:
    return await _key_out(session)


@router.put("", response_model=ApiKey)
async def save_api_key(body: SaveApiKey, session: Session) -> ApiKey:
    """Save this account's own key: from now on their work is billed to it and their JAP
    allowance is left alone. Stored sealed (llm/secrets.py), never logged."""
    if not secrets.configured():
        raise ApiError(503, "secrets_unavailable", "This JAP cannot store keys yet. Ask the admin.")
    key = body.api_key.strip()
    if len(key) < secrets.MIN_KEY_LENGTH:
        raise ApiError(422, "bad_key", "That does not look like an API key")
    provider = body.provider.strip().lower()
    rules = await _rules(session)
    if not rules.provider_offered(provider):
        raise ApiError(422, "provider_not_offered", "That AI provider isn't offered on this JAP")
    if blocked := rules.provider_blocked(provider):
        raise ApiError(422, "provider_blocked", blocked)
    base_url = None
    if provider == providers.OTHER:
        base_url = await _checked(client.check_public_https(body.base_url or ""))
    # BILL-3: ask the provider first, so a wrong or empty key is refused here with the
    # reason and never stored. Nothing is saved when the provider cannot be reached either.
    status = await _checked(client.check_key(key, provider=provider, base_url=base_url))
    if not status.valid:
        raise ApiError(422, "bad_key", status.message)
    uid = tenant.user_id(session)
    row = await session.get(UserSecret, (uid, provider))
    # One key at a time: a key for another provider takes the old one's place.
    await session.execute(
        delete(UserSecret).where(UserSecret.user_id == uid, UserSecret.kind != provider)
    )
    if row is None or row.base_url != base_url:
        if row is not None:
            await session.delete(row)
            await session.flush()
        row = UserSecret(user_id=uid, kind=provider, base_url=base_url)
        session.add(row)
        # A new provider's models are its own: pick its suggestions only where this key is
        # offered them, so a renamed model is never chosen for anyone unseen.
        p = providers.get(provider)
        if p and provider != providers.OPENROUTER:
            try:
                offered = {m.id for m in await client.list_models(key, provider=provider,
                                                                  base_url=base_url)}  # fmt: skip
            except client.ProviderUnreachable:
                offered = set()
            offered = {m for m in offered if not rules.model_blocked(provider, m)}
            row.model_extract, row.model_write = client.default_models(p, offered)
    ciphertext, nonce = secrets.seal(key, uid, provider)
    row.ciphertext, row.nonce, row.hint = ciphertext, nonce, secrets.hint_of(key)
    await session.commit()
    return await _key_out(session)


@router.get("/models", response_model=OwnModels)
async def own_models(session: Session) -> OwnModels:
    """BILL-7: the models the saved key can use, straight from its provider, for the two
    dropdowns. From OpenRouter only models that return JSON to a schema are listed."""
    row, key = await _open_own_key(session)
    models = await _checked(client.list_models(key, provider=row.kind, base_url=row.base_url))
    default_extract, default_write = _defaults(row.kind)
    rules = await _rules(session)
    return OwnModels(
        models=[OwnModel(**vars(m), blocked=rules.model_blocked(row.kind, m.id)) for m in models],
        default_extract=default_extract,
        default_write=default_write,
    )


@router.put("/models", response_model=ApiKey)
async def save_own_models(body: SaveOwnModels, session: Session) -> ApiKey:
    """BILL-7: pick the reading and writing models for work on this account's own key. Each
    must be in the key's list as the provider gives it now, so a typo or a retired model is
    refused here rather than failing the next resume."""
    row, key = await _open_own_key(session)
    wanted = [m for m in (body.model_extract, body.model_write) if m]
    rules = await _rules(session)
    for model in wanted:
        if blocked := rules.model_blocked(row.kind, model):
            raise ApiError(422, "model_blocked", blocked)
    if wanted:
        listed = await _checked(client.list_models(key, provider=row.kind, base_url=row.base_url))
        offered = {m.id for m in listed}
        for model in wanted:
            if model not in offered:
                raise ApiError(
                    422, "unknown_model", f"{model} isn't one of the models your key can use"
                )
    row.model_extract, row.model_write = body.model_extract or None, body.model_write or None
    await session.commit()
    return await _key_out(session)


class Pong(BaseModel):
    ok: bool
    reply: str


@router.post("/test", response_model=KeyTest)
async def test_own_key(session: Session) -> KeyTest:
    """BILL-8: one tiny request, with no personal data, through the account's own key and
    writing model, by way of llm.call() like any real step. Says in plain words whether that
    model answers in the JSON JAP needs."""
    row, _key = await _open_own_key(session)
    model = row.model_write or _defaults(row.kind)[1]
    started = time.monotonic()
    try:
        result = await call(
            session, "check", {"nonce": str(int(started))}, Pong,
            sensitive=Sensitive(), slot="write",
        )  # fmt: skip
    except (client.ModelCallError, SpendCapReached, PersonalDataBlocked) as exc:
        return KeyTest(
            ok=False, model=model, seconds=round(time.monotonic() - started, 1), message=str(exc)
        )
    return KeyTest(
        ok=result.output.ok,
        model=model,
        seconds=round(time.monotonic() - started, 1),
        message="" if result.output.ok else "The model answered, but not as JAP asked.",
    )


@router.delete("", response_model=ApiKey)
async def clear_api_key(session: Session) -> ApiKey:
    """Take the key off. The account goes back to JAP's key and its monthly allowance."""
    await session.execute(delete(UserSecret).where(UserSecret.user_id == tenant.user_id(session)))
    await session.commit()
    return await _key_out(session)
