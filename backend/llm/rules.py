"""Which AI providers and models an account may use on its own key (Phase 7, PR 4: BILL-9).

Two layers decide it:

1. JAP_AI_PROVIDERS, the admin's list for the whole service (llm/providers.py `enabled`). A
   provider not on it is not shown at all: it is not offered here.
2. The admin's rules (the ai_rule table, Settings > AI providers): allow or block a provider,
   or one of its models, for one account or for everyone, with a note the account is shown.

One account's rule wins over the rule for everyone. A blocked provider blocks all of its
models; a model can be blocked inside a provider that is allowed. So the admin can block
DeepSeek for everyone and allow it for one person, or allow a provider and block its most
expensive model. An allow on a provider that
JAP_AI_PROVIDERS leaves off offers it to that account (or to everyone) without a restart.

A provider that is blocked is still listed for the account, greyed out with the reason, and
an account already on it has its AI stop with that same reason (llm/call.py), on Settings and
on Jobs, rather than failing quietly or moving onto JAP's key. Rules bind only work on an
account's own key: JAP's key always uses the server's models (JAP_MODEL_EXTRACT/WRITE).

Plain data and one query; nothing here talks to a provider.
"""

import uuid
from dataclasses import dataclass, field

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database.models import AiRule
from llm import providers, secrets

BLOCKED = "{what} is blocked on this account by the admin"


@dataclass
class Rules:
    """The rules that apply to one account, read once."""

    mine: dict[tuple[str, str], AiRule] = field(default_factory=dict)
    everyone: dict[tuple[str, str], AiRule] = field(default_factory=dict)

    def _rule(self, provider: str, model: str = "") -> AiRule | None:
        return self.mine.get((provider, model)) or self.everyone.get((provider, model))

    def provider_offered(self, provider: str) -> bool:
        """Listed at all: on JAP_AI_PROVIDERS, or allowed by a rule."""
        rule = self._rule(provider)
        if rule is not None and rule.effect == "allow":
            return providers.get(provider) is not None
        enabled = providers.enabled(get_settings().jap_ai_providers)
        return provider in {p.id for p in enabled}

    def provider_blocked(self, provider: str) -> str:
        """The sentence the account is shown when this provider is blocked for it, or ""."""
        rule = self._rule(provider)
        if rule is None or rule.effect != "block":
            return ""
        p = providers.get(provider)
        return _said(BLOCKED.format(what=p.label if p else provider), rule.note)

    def model_blocked(self, provider: str, model: str | None) -> str:
        if not model:
            return ""
        rule = self._rule(provider, model)
        if rule is None or rule.effect != "block":
            return ""
        return _said(BLOCKED.format(what=model), rule.note)

    def listed(self) -> list[tuple[providers.Provider, str]]:
        """The providers this account sees, in the registry's order, each with the reason it
        is blocked ("" when it may be used)."""
        return [
            (p, self.provider_blocked(p.id))
            for p in providers.PROVIDERS.values()
            if self.provider_offered(p.id)
        ]

    def stopped(self, provider: str, models: tuple[str | None, ...] = ()) -> str:
        """Why AI on this provider and these models cannot run for the account, or ""."""
        if not self.provider_offered(provider):
            p = providers.get(provider)
            return (
                f"{p.label if p else provider} is not offered on this JAP any more. "
                "Choose another provider in Settings > Your plan."
            )
        if blocked := self.provider_blocked(provider):
            return f"{blocked} Choose another provider in Settings > Your plan."
        for model in models:
            if blocked := self.model_blocked(provider, model):
                return f"{blocked} Pick another model in Settings > Your plan."
        return ""


def _said(sentence: str, note: str) -> str:
    note = note.strip()
    return f"{sentence}: {note.rstrip('.')}." if note else f"{sentence}."


async def for_account(session: AsyncSession, user_id: uuid.UUID | None) -> Rules:
    query = select(AiRule).where(
        or_(AiRule.account_id.is_(None), AiRule.account_id == user_id)
        if user_id
        else AiRule.account_id.is_(None)
    )
    rules = Rules()
    for rule in await session.scalars(query):
        bucket = rules.everyone if rule.account_id is None else rules.mine
        bucket[(rule.provider, rule.model or "")] = rule
    return rules


async def own_key_stopped(session: AsyncSession, user_id: uuid.UUID) -> str:
    """Why this account's AI on its own key has stopped, or "": the sentence Jobs shows, the
    same one Settings and llm/call.py give (BILL-9)."""
    row = await secrets.own_row(session, user_id)
    if row is None or not secrets.configured():
        return ""
    settings = get_settings()
    server = row.kind == providers.OPENROUTER
    models = (
        row.model_extract or (settings.jap_model_extract if server else None),
        row.model_write or (settings.jap_model_write if server else None),
    )
    return (await for_account(session, user_id)).stopped(row.kind, models)
