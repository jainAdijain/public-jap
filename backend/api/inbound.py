"""Mail posted to JAP by an inbound-email service (IDEA-16 route B, TEN-9).

Some mail providers drop the address a message was originally sent to when they forward
it, which is exactly the thing that tells two people's security codes apart. An inbound
service does not: it takes delivery of jap+<token>@... itself and posts the message here
with the recipient named, so the match is certain.

This is the one route under /api that no browser session reaches. A mail service cannot
sign in, so it carries a shared secret instead (JAP_INBOUND_SECRET), compared in constant
time; with no secret set the route is off and answers 404 exactly as if it did not exist.
It is registered in main.py outside the signed-in loop for that reason.

It is also the whole mail route on a stack with a code domain (JAP_CODE_DOMAIN, TEN-9),
for a mailbox such as GoDaddy's that bounces jap-admin+<token>@: Cloudflare Email Routing
takes every jap+<token>@<code domain> and its Worker (infra/cloudflare/code-mail-worker.js)
posts the message here as it arrived.

What it does is deliberately small: find the account by the token in the recipient. If the
mail is Gmail asking to confirm the address, keep its code and link on the account for
Settings, since nobody has a mailbox to read it in. Otherwise find that account's one
application waiting for a code, read the code out of the text with the same parser the
mailbox path uses, and park it. It never creates or changes anything else, and it logs no
part of the message.
"""

import email
import hmac
import logging
from datetime import UTC, datetime
from email import policy

from fastapi import APIRouter, Header
from sqlalchemy import select

from api.errors import ApiError
from config import get_settings
from database import tenant
from database.models import Application, AppUser
from database.session import Session
from observability.logs import event
from pipeline.apply.security_code import code_in, forwarding_confirmation, text_of
from schemas.inbound import InboundEmail, InboundTaken

router = APIRouter(prefix="/inbound", tags=["inbound"])
log = logging.getLogger("jap.inbound")

OFF = "No such route"


def _token_in(recipient: str) -> str | None:
    """The token out of jap+<token>@domain."""
    name, _, _domain = recipient.strip().lower().partition("@")
    _, plus, token = name.partition("+")
    return token or None if plus else None


@router.post("/email", response_model=InboundTaken)
async def inbound_email(
    body: InboundEmail, session: Session, x_jap_inbound: str = Header(default="")
) -> InboundTaken:
    expected = get_settings().jap_inbound_secret
    if not expected:
        raise ApiError(404, "not_found", OFF)
    if not hmac.compare_digest(x_jap_inbound, expected):
        raise ApiError(401, "unauthorized", "Wrong or missing inbound secret")
    token = _token_in(body.to)
    if token is None:
        raise ApiError(422, "no_token", "The recipient carries no +token")
    user_id = await session.scalar(select(AppUser.id).where(AppUser.code_token == token))
    if user_id is None:
        raise ApiError(404, "not_found", "No account has that address")
    text, sender, subject = body.text, body.sender, body.subject
    links = text
    if body.raw:
        msg = email.message_from_string(body.raw, policy=policy.compat32)
        text = text_of(msg)
        links = f"{text} {text_of(msg, keep_tags=True)}"  # a link may be only in an href
        sender = sender or str(msg.get("From", ""))
        subject = subject or str(msg.get("Subject", ""))
    confirm = forwarding_confirmation(sender, subject, links)
    if confirm is not None:
        user = await session.get(AppUser, user_id)
        assert user is not None
        user.forward_confirm_code, user.forward_confirm_link = confirm
        user.forward_confirm_at = datetime.now(UTC)
        await session.commit()
        event(log, "inbound.forward_confirm", "Gmail's forwarding confirmation was kept")
        return InboundTaken(taken=False, confirmation=True)
    code = code_in(text, body.length)
    if code is None:
        return InboundTaken(taken=False)
    # As that account from here on, so row-level security is what keeps this to their own
    # application rather than the care taken writing the query.
    await tenant.use(session, tenant.user(user_id))
    app = await session.scalar(
        select(Application)
        .where(Application.code_wanted_at.is_not(None), Application.status == "applying")
        .order_by(Application.code_wanted_at.desc())
        .limit(1)
        .with_for_update()
    )
    if app is None:
        return InboundTaken(taken=False)
    app.security_code = code
    await session.commit()
    event(log, "inbound.code", "A security code arrived for an application waiting on one")
    return InboundTaken(taken=True)
