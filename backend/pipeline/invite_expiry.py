"""Reminding unused invites, and letting them lapse, at the admin's say-so (AUTH-15, Aditya on
17 Dec 2026).

An invite (launch decision D4, auth/accounts.py) waits on the list until the person signs up
or the admin presses Revoke, so the list fills with people who never came. Aditya wanted the
remedy in his own hands rather than fully automatic, so there are two things, both on the
Invites tab:

- **Send reminder**, on each invite: one email now, to that address, with its sign-up link.
  It records the day it went out. Pressing it again sends another.
- **Remind and lapse unused invites**, a switch, off until the admin turns it on, with two
  numbers (7 and 3 to start). While it is on and sign-up is paused, the hourly invite-sweep
  emails the same reminder to an invite still unused `warn_days` after it was added, and takes
  an invite off the list `revoke_days` after its reminder (whoever sent it), as Revoke would.

An invite is taken off only after a reminder went out: a mail that fails is retried and the
countdown does not start, so nobody loses an invite without having been told. With the switch
off nothing lapses, whatever reminders were sent. An invite made before dates were kept has no
start date; the first sweep with the switch on gives it that day's.

The switch is one app_setting row, `invite_expiry`. Invites are named by a short hash of the
address everywhere outside the database (Inngest's step history, logs), never by the address.
functions/invite_sweep.py runs the sweep.
"""

import hashlib
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from auth import accounts, sessions
from auth.accounts import Invite
from config import get_settings
from database.models import AppSetting
from pipeline.notify import Mail

INVITE_EXPIRY = "invite_expiry"


@dataclass(frozen=True)
class Rule:
    """The admin's switch. Off until turned on; the numbers are kept while it is off."""

    on: bool = False
    warn_days: int = 7  # from the invite to the automatic reminder
    revoke_days: int = 3  # from a reminder to the invite leaving the list


async def rule(session: AsyncSession) -> Rule:
    value = await session.scalar(select(AppSetting.value).where(AppSetting.key == INVITE_EXPIRY))
    if not isinstance(value, dict):
        return Rule()
    base = Rule()
    return Rule(
        on=bool(value.get("on", base.on)),
        warn_days=int(value.get("warn_days", base.warn_days)),
        revoke_days=int(value.get("revoke_days", base.revoke_days)),
    )


async def set_rule(session: AsyncSession, new: Rule) -> None:
    """Save the switch. The caller commits."""
    value = {"on": new.on, "warn_days": new.warn_days, "revoke_days": new.revoke_days}
    stmt = insert(AppSetting).values(key=INVITE_EXPIRY, value=value)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["key"], set_={"value": value, "updated_at": sessions.now()}
        )
    )


def key_of(email: str) -> str:
    return hashlib.sha256(email.encode()).hexdigest()[:12]


def lapses_at(invite: Invite, current: Rule) -> datetime | None:
    """When a reminded invite leaves the list; None while the switch is off or before any
    reminder."""
    if not current.on or invite.warned_at is None:
        return None
    return invite.warned_at + timedelta(days=current.revoke_days)


@dataclass
class Due:
    warn: list[str] = field(default_factory=list)  # keys of invites to remind now
    revoke: list[str] = field(default_factory=list)  # keys of invites to take off now


async def _active(session: AsyncSession) -> Rule | None:
    """The rule, when the sweep may act: the switch is on and sign-up is paused."""
    current = await rule(session)
    if current.on and await accounts.sign_up_paused(session):
        return current
    return None


async def date_undated(session: AsyncSession, now: datetime) -> int:
    """Give an invite made before dates were kept today's date, so its clock starts. Commits."""
    if await _active(session) is None:
        return 0
    found = await accounts.invite_list(session, lock=True)
    undated = [i for i in found if i.added_at is None]
    if undated:
        await accounts.save_invites(
            session, [replace(i, added_at=now) if i.added_at is None else i for i in found]
        )
    await session.commit()
    return len(undated)


def _due_to_warn(invite: Invite, now: datetime, current: Rule) -> bool:
    return (
        invite.warned_at is None
        and invite.added_at is not None
        and now - invite.added_at >= timedelta(days=current.warn_days)
    )


def _due_to_revoke(invite: Invite, now: datetime, current: Rule) -> bool:
    end = lapses_at(invite, current)
    return end is not None and now >= end


async def due(session: AsyncSession, now: datetime) -> Due:
    found = Due()
    current = await _active(session)
    if current is None:
        return found
    for invite in await accounts.invite_list(session):
        if _due_to_revoke(invite, now, current):
            found.revoke.append(key_of(invite.email))
        elif _due_to_warn(invite, now, current):
            found.warn.append(key_of(invite.email))
    return found


async def find(session: AsyncSession, key: str, *, lock: bool = False) -> Invite | None:
    for invite in await accounts.invite_list(session, lock=lock):
        if key_of(invite.email) == key:
            return invite
    return None


def _day(at: datetime) -> str:
    return at.astimezone(ZoneInfo(get_settings().jap_tz)).strftime("%-d %b %Y")


def reminder_mail(invite: Invite, now: datetime, current: Rule) -> Mail:
    """The reminder. It names the day the invite lapses only when the switch says it will."""
    link = f"{get_settings().jap_ui_url.rstrip('/')}/?invite={quote(invite.email)}"
    since = f" on {_day(invite.added_at)}" if invite.added_at else ""
    if current.on:
        end = _day(now + timedelta(days=current.revoke_days))
        when = (
            f"The invite stays open until {end}. After that it lapses, and you would need to "
            "ask whoever invited you for a new one.\n"
            "If you don't want an account, ignore this email and the invite will lapse by "
            "itself.\n"
        )
        subject = "Your JAP invite lapses soon"
    else:
        when = "If you don't want an account, ignore this email.\n"
        subject = "Your JAP invite is waiting"
    return Mail(
        to=invite.email,
        subject=subject,
        body=(
            f"You were invited to JAP{since}, and no account has been made with this address "
            "yet.\n\n"
            f"Create yours here, with this address or its Google account:\n{link}\n\n{when}"
        ),
    )


async def due_reminder(session: AsyncSession, key: str, now: datetime) -> Mail | None:
    """The sweep's reminder for this invite, or None when it is no longer due (used, revoked,
    already reminded, or the switch turned off since the sweep looked)."""
    invite = await find(session, key)
    current = await _active(session)
    if invite is None or current is None or not _due_to_warn(invite, now, current):
        return None
    return reminder_mail(invite, now, current)


async def mark_reminded(session: AsyncSession, key: str, now: datetime) -> bool:
    """Record that a reminder went out, which starts the countdown. Commits."""
    found = await accounts.invite_list(session, lock=True)
    hit = False
    for n, invite in enumerate(found):
        if key_of(invite.email) == key:
            found[n] = replace(invite, warned_at=now)
            hit = True
    if hit:
        await accounts.save_invites(session, found)
    await session.commit()
    return hit


async def revoke(session: AsyncSession, key: str, now: datetime) -> bool:
    """Take a reminded invite off the list once its time is up. Commits."""
    invite = await find(session, key, lock=True)
    current = await _active(session)
    if invite is None or current is None or not _due_to_revoke(invite, now, current):
        await session.commit()
        return False
    await accounts.uninvite(session, invite.email)
    await session.commit()
    return True
