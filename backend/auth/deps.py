"""The dependencies every non-public route carries (PRD S6, S7, S12, S14).

current_user: a live signed-in session of an account that is confirmed and not turned off.
It also makes the request's database session that user's (database/tenant.py), so from here
on the session reads and writes only their rows, in the code and again in Postgres.

agreed_user: the same, and the account has agreed to the notice as it stands (S14). Every
route that works on a user's own data carries this one, not current_user, so an old browser
tab or anything calling the API directly is refused until the tick is given. /api/auth is
left out of it, because /api/auth/terms is how the tick is given.

member_user: agreed_user, in member mode (AUTH-14). Every job-seeking route carries it, so a
browser in admin mode cannot look for jobs or apply until it switches back.

admin_user: agreed_user, an admin account, in admin mode (AUTH-14). Anyone who is not the
admin gets Not Found, as for a route that does not exist. The admin in member mode, or
whose admin mode lapsed after JAP_ADMIN_IDLE_MINUTES idle, gets admin_mode_off, so the
console can offer the switch again. An admin route works on the service as a whole (every
user's runs, the shared listings), so its session is the service's; it names a user where
it needs one.
"""

from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request

from api.errors import ApiError
from auth import consent, sessions
from config import get_settings
from database import tenant
from database.models import ADMIN, MEMBER, AppUser, AuthSession
from database.session import Session
from observability import context


async def current_session(request: Request, session: Session) -> AuthSession:
    row = await sessions.find(session, request, sessions.SIGNED_IN)
    if row is None:
        raise ApiError(401, "signed_out", "Sign in to continue")
    await sessions.touch(session, row)
    return row


async def current_user(
    row: Annotated[AuthSession, Depends(current_session)], session: Session
) -> AppUser:
    user = await session.get(AppUser, row.user_id)
    if user is None or user.disabled_at is not None or user.email_verified_at is None:
        raise ApiError(401, "signed_out", "Sign in to continue")
    await tenant.use(session, tenant.user(user.id))
    context.bind(user_id=user.id)
    return user


async def agreed_user(user: Annotated[AppUser, Depends(current_user)]) -> AppUser:
    """Signed in, and agreed to the terms and the privacy notice as they stand (S14). A
    notice that has changed since takes every account back through the tick, so what JAP
    does for someone is always something they have been told about and agreed to."""
    if not consent.accepted_terms(user):
        raise ApiError(403, "terms_not_accepted", consent.NEEDS_TERMS)
    return user


ADMIN_MODE_OFF = "Admin mode has ended. Switch to admin again to carry on."


def admin_mode_on(row: AuthSession) -> bool:
    """Whether this session is in admin mode now: switched on and not left idle too long."""
    until = row.admin_until
    return row.mode == ADMIN and until is not None and until > sessions.now()


async def member_user(
    user: Annotated[AppUser, Depends(agreed_user)],
    row: Annotated[AuthSession, Depends(current_session)],
) -> AppUser:
    """Signed in, agreed, and looking for jobs rather than running the service (AUTH-14)."""
    if admin_mode_on(row):
        raise ApiError(404, "not_found", "Not Found")
    return user


async def admin_user(
    user: Annotated[AppUser, Depends(agreed_user)],
    row: Annotated[AuthSession, Depends(current_session)],
    session: Session,
) -> AppUser:
    if not user.is_admin:
        raise ApiError(404, "not_found", "Not Found")
    if not admin_mode_on(row):
        if row.mode != MEMBER:  # lapsed: say so once, and look for jobs again
            row.mode, row.admin_until = MEMBER, None
            await session.commit()
        raise ApiError(403, "admin_mode_off", ADMIN_MODE_OFF)
    until = sessions.now() + timedelta(minutes=get_settings().jap_admin_idle_minutes)
    # Moved on at most once a minute, like a session's last_seen_at.
    if row.admin_until is None or until - row.admin_until >= sessions.TOUCH_EVERY:
        row.admin_until = until
        await session.commit()
    await tenant.use(session, tenant.SYSTEM)
    return user


CurrentSession = Annotated[AuthSession, Depends(current_session)]
CurrentUser = Annotated[AppUser, Depends(current_user)]
AgreedUser = Annotated[AppUser, Depends(agreed_user)]
MemberUser = Annotated[AppUser, Depends(member_user)]
AdminUser = Annotated[AppUser, Depends(admin_user)]
