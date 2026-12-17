"""The admin's controls (PRD S12): who has an account, turning one off, pausing sign-up, and
the three launch switches: AI credit for one account (D1, its limits), whether it may use
Automatic mode (D2), and the invite list that lets named people sign up while sign-up is
paused (D4). Phase 7, PR 4 (BILL-9) adds the AI provider rules: allow or block a provider, or
one of its models, for one account or for everyone, with a note the account is shown
(llm/rules.py applies them).

The screen for accounts and invites is its own admin page, Users (frontend/src/pages/
AdminPage.tsx, ADMIN-1), not a card in Settings: a table of every account with search,
filters and sorting, and the invite list with the date each address was added.

Only the admin reaches these (AdminUser, auth/deps.py); to anyone else they are Not Found.
The list shows what is needed to run the service and nothing a user wrote: an address,
dates, a state and this month's AI spend. Turning an account off signs it out everywhere
and stops its searches and applications; its data is kept, and turning it on restores it.
"""

import logging
import uuid
from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.errors import ApiError
from api.profile import ai_source, plan_out
from auth import accounts, sessions
from auth.deps import AdminUser
from config import get_settings
from database.models import AiRule, AppUser, Profile
from database.session import Session
from llm import providers
from llm.spend import month_spend, system_spend, total_spend
from observability.logs import event
from pipeline import invite_expiry, notify
from pipeline.limits import limits_for
from schemas.admin import (
    AccountOut,
    Accounts,
    AiProviderRow,
    AiRuleIn,
    AiRuleOut,
    AiRules,
    AutomaticSwitch,
    InviteExpiry,
    InviteIn,
    InviteOut,
    LimitsIn,
    SignUpSwitch,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


def _state(user: AppUser) -> str:
    if user.disabled_at is not None:
        return "off"
    return "active" if user.email_verified_at is not None else "unverified"


async def _overview(session: AsyncSession) -> Accounts:
    users = await session.scalars(
        select(AppUser)
        .where(AppUser.email != accounts.UNCLAIMED_EMAIL)
        .order_by(AppUser.created_at)
    )
    rows = []
    for u in users:
        limits = await limits_for(session, u.id)
        rows.append(
            AccountOut(
                id=u.id,
                email=u.email,
                is_admin=u.is_admin,
                joined_at=u.created_at,
                last_sign_in_at=u.last_sign_in_at,
                state=_state(u),
                spend=await month_spend(session, u.id),
                plan=plan_out(limits),
                ai_source=await ai_source(session, u.id, limits),
                may_automatic=u.is_admin or u.may_automatic,
            )
        )
    rule = await invite_expiry.rule(session)
    return Accounts(
        accounts=rows,
        sign_up_paused=await accounts.sign_up_paused(session),
        invites=await accounts.invites(session),
        invite_list=[
            InviteOut(
                email=i.email,
                added_at=i.added_at,
                warned_at=i.warned_at,
                lapses_at=invite_expiry.lapses_at(i, rule),
            )
            for i in await accounts.invite_list(session)
        ],
        invite_expiry=InviteExpiry(
            on=rule.on, warn_days=rule.warn_days, revoke_days=rule.revoke_days
        ),
        spend_total=await total_spend(session),
        spend_shared=await system_spend(session),
    )


@router.get("/accounts", response_model=Accounts)
async def list_accounts(admin: AdminUser, session: Session) -> Accounts:
    return await _overview(session)


async def _account(session: AsyncSession, user_id: uuid.UUID) -> AppUser:
    user = await session.get(AppUser, user_id)
    if user is None or user.email == accounts.UNCLAIMED_EMAIL:
        raise ApiError(404, "not_found", "No such account")
    return user


@router.post("/accounts/{user_id}/off", response_model=Accounts)
async def turn_off(user_id: uuid.UUID, admin: AdminUser, session: Session) -> Accounts:
    """Turn an account off: it is signed out everywhere, can't sign in, and its searches and
    applications stop (S12). The admin's own account can't be turned off."""
    user = await _account(session, user_id)
    if user.is_admin:
        raise ApiError(409, "conflict", "The admin account can't be turned off")
    if user.disabled_at is None:
        user.disabled_at = sessions.now()
    await sessions.end_all(session, user.id)
    await session.commit()
    return await _overview(session)


@router.post("/accounts/{user_id}/on", response_model=Accounts)
async def turn_on(user_id: uuid.UUID, admin: AdminUser, session: Session) -> Accounts:
    user = await _account(session, user_id)
    user.disabled_at = None
    await session.commit()
    return await _overview(session)


@router.put("/accounts/{user_id}/limits", response_model=Accounts)
async def set_limits(
    user_id: uuid.UUID, body: LimitsIn, admin: AdminUser, session: Session
) -> Accounts:
    """Give one account its own limits in place of the plan's (S12): AI spend a month,
    companies followed, applications a day. A number left out goes back to the plan's.
    Lowering the companies limit stops new follows; it unfollows nothing."""
    user = await _account(session, user_id)
    user.limit_ai_usd = Decimal(str(round(body.ai_usd, 2))) if body.ai_usd is not None else None
    user.limit_boards = body.boards
    user.limit_applications = body.applications_per_day
    await session.commit()
    return await _overview(session)


@router.put("/sign-up", response_model=Accounts)
async def sign_up_switch(body: SignUpSwitch, admin: AdminUser, session: Session) -> Accounts:
    """Pause or reopen sign-up (S12). Accounts that exist are not affected."""
    await accounts.set_sign_up_paused(session, body.paused)
    await session.commit()
    return await _overview(session)


@router.put("/accounts/{user_id}/automatic", response_model=Accounts)
async def automatic_switch(
    user_id: uuid.UUID, body: AutomaticSwitch, admin: AdminUser, session: Session
) -> Accounts:
    """Let one account use Automatic mode, or stop it (launch decision D2). Stopping it puts
    the account back on Review mode at once, so the next job it prepares waits for the
    person; a job already prepared keeps the mode it was prepared in."""
    user = await _account(session, user_id)
    if user.is_admin:
        raise ApiError(409, "conflict", "The admin account always may use Automatic mode")
    user.may_automatic = body.allowed
    if not body.allowed:
        profile = await session.scalar(select(Profile).where(Profile.user_id == user.id))
        if profile is not None and profile.apply_mode == "automatic":
            profile.apply_mode = "review"
    await session.commit()
    return await _overview(session)


@router.post("/invites", response_model=Accounts)
async def add_invite(body: InviteIn, admin: AdminUser, session: Session) -> Accounts:
    """Let this address sign up while sign-up is paused (launch decision D4). Nothing is
    emailed now: the admin tells the person, who signs up with that address or its Google.
    A reminder goes out only when the admin presses Send reminder, or by the switch below
    once the admin turns it on (AUTH-15)."""
    if await _taken(session, body.email):
        raise ApiError(409, "conflict", "That address already has an account")
    await accounts.invite(session, body.email)
    await session.commit()
    return await _overview(session)


@router.post("/invites/remove", response_model=Accounts)
async def remove_invite(body: InviteIn, admin: AdminUser, session: Session) -> Accounts:
    await accounts.uninvite(session, body.email)
    await session.commit()
    return await _overview(session)


@router.post("/invites/remind", response_model=Accounts)
async def remind_invite(body: InviteIn, admin: AdminUser, session: Session) -> Accounts:
    """Send reminder (AUTH-15): one email now to an address on the list, with its sign-up
    link. If the switch is on, the invite lapses its revoke_days after this."""
    address = str(body.email).strip().lower()
    invite = next((i for i in await accounts.invite_list(session) if i.email == address), None)
    if invite is None:
        raise ApiError(404, "not_found", "That address is not on the invite list")
    now = sessions.now()
    mail = invite_expiry.reminder_mail(invite, now, await invite_expiry.rule(session))
    try:
        await notify.send(mail)
    except notify.EmailNotSent as exc:
        raise ApiError(502, "email_not_sent", "The reminder could not be sent. Try again.") from exc
    await invite_expiry.mark_reminded(session, invite_expiry.key_of(address), now)
    event(
        log,
        "invite.reminded",
        "The admin sent an invite reminder",
        invite=invite_expiry.key_of(address),
    )
    return await _overview(session)


@router.put("/invites/expiry", response_model=Accounts)
async def set_invite_expiry(body: InviteExpiry, admin: AdminUser, session: Session) -> Accounts:
    """The switch (AUTH-15): while on, unused invites are reminded after warn_days and lapse
    revoke_days after a reminder. Off, nothing is sent or removed by itself."""
    await invite_expiry.set_rule(
        session,
        invite_expiry.Rule(on=body.on, warn_days=body.warn_days, revoke_days=body.revoke_days),
    )
    await session.commit()
    return await _overview(session)


async def _taken(session: AsyncSession, email: str) -> bool:
    found = await session.scalar(
        select(AppUser.id).where(func.lower(AppUser.email) == email.strip().lower())
    )
    return found is not None


# --- AI provider rules (BILL-9) -------------------------------------------------------------


async def _rules_out(session: AsyncSession) -> AiRules:
    emails = {r.id: r.email for r in await session.execute(select(AppUser.id, AppUser.email))}
    rules = await session.scalars(
        select(AiRule).order_by(AiRule.account_id.is_not(None), AiRule.provider, AiRule.model)
    )
    on = {p.id for p in providers.enabled(get_settings().jap_ai_providers)}
    return AiRules(
        rules=[
            AiRuleOut(
                id=r.id,
                account_id=r.account_id,
                email=emails.get(r.account_id) if r.account_id else None,
                provider=r.provider,
                provider_label=(p.label if (p := providers.get(r.provider)) else r.provider),
                model=r.model,
                effect=r.effect,
                note=r.note,
                created_at=r.created_at,
            )
            for r in rules
        ],
        providers=[
            AiProviderRow(id=p.id, label=p.label, on_here=p.id in on)
            for p in providers.PROVIDERS.values()
        ],
    )


@router.get("/ai-rules", response_model=AiRules)
async def list_ai_rules(admin: AdminUser, session: Session) -> AiRules:
    return await _rules_out(session)


@router.put("/ai-rules", response_model=AiRules)
async def set_ai_rule(body: AiRuleIn, admin: AdminUser, session: Session) -> AiRules:
    """Allow or block a provider, or one of its models, for one account or everyone. A rule
    for the same account, provider and model is replaced. It applies from the next AI step:
    an account already on a blocked provider or model stops with the note, on Settings and
    Jobs (llm/rules.py)."""
    if providers.get(body.provider) is None:
        raise ApiError(422, "unknown_provider", "JAP has no adapter for that provider")
    if body.account_id is not None:
        await _account(session, body.account_id)
    model = (body.model or "").strip() or None
    found = await session.scalar(
        select(AiRule).where(
            AiRule.account_id.is_(None)
            if body.account_id is None
            else AiRule.account_id == body.account_id,
            AiRule.provider == body.provider,
            AiRule.model.is_(None) if model is None else AiRule.model == model,
        )
    )
    rule = found or AiRule(account_id=body.account_id, provider=body.provider, model=model)
    rule.effect, rule.note = body.effect, body.note.strip()
    session.add(rule)
    await session.commit()
    return await _rules_out(session)


@router.delete("/ai-rules/{rule_id}", response_model=AiRules)
async def remove_ai_rule(rule_id: uuid.UUID, admin: AdminUser, session: Session) -> AiRules:
    rule = await session.get(AiRule, rule_id)
    if rule is None:
        raise ApiError(404, "not_found", "No such rule")
    await session.delete(rule)
    await session.commit()
    return await _rules_out(session)
