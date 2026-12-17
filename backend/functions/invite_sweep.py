"""invite-sweep (AUTH-15): every hour, while the admin's "Remind and lapse unused invites"
switch is on, remind the invites nobody has used, and take off the ones whose reminder went
unanswered. With the switch off it does nothing. The rules are in pipeline/invite_expiry.py.

Steps: date (give undated invites today's date), find (keys due a reminder or removal), then
one step per invite. A remind step sends and then records the reminder; a retry finds it
recorded and sends nothing more. Step data carries a hash of the address, never the address.
"""

import logging
from typing import Any

import inngest

from auth import sessions
from config import get_settings
from database.session import get_sessionmaker
from functions.client import inngest_client
from observability.logs import event
from pipeline import invite_expiry, notify

log = logging.getLogger(__name__)


async def date_step() -> int:
    async with get_sessionmaker()() as session:
        return await invite_expiry.date_undated(session, sessions.now())


async def find_step() -> dict[str, list[str]]:
    async with get_sessionmaker()() as session:
        found = await invite_expiry.due(session, sessions.now())
    return {"warn": found.warn, "revoke": found.revoke}


async def remind_step(key: str) -> str:
    now = sessions.now()
    async with get_sessionmaker()() as session:
        mail = await invite_expiry.due_reminder(session, key, now)
    if mail is None:
        return "not due"
    await notify.send(mail)
    async with get_sessionmaker()() as session:
        await invite_expiry.mark_reminded(session, key, now)
    event(log, "invite.reminded", "Reminded an unused invite that it lapses soon", invite=key)
    return "reminded"


async def revoke_step(key: str) -> str:
    async with get_sessionmaker()() as session:
        gone = await invite_expiry.revoke(session, key, sessions.now())
    if not gone:
        return "not due"
    event(log, "invite.lapsed", "An unused invite lapsed after its reminder", invite=key)
    return "revoked"


@inngest_client.create_function(
    fn_id="invite-sweep",
    trigger=[
        inngest.TriggerCron(cron=f"TZ={get_settings().jap_tz} 50 * * * *"),
        inngest.TriggerEvent(event="invites/sweep-requested"),
    ],
    concurrency=[inngest.Concurrency(limit=1)],
    retries=2,
)
async def invite_sweep(ctx: inngest.Context) -> dict[str, Any]:
    dated = await ctx.step.run("date", date_step)
    due = await ctx.step.run("find", find_step)
    results: dict[str, str] = {}
    for key in due["revoke"]:
        results[key] = await ctx.step.run(f"revoke-{key}", revoke_step, key)
    for key in due["warn"]:
        results[key] = await ctx.step.run(f"remind-{key}", remind_step, key)
    return {"dated": dated, "done": results}
