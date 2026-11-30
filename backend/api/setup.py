"""GET and POST /api/setup (UI-2, Phase 8): the first-time setup card on Jobs.

GET says whether the card still shows and which steps the account has done, read from its own
data (pipeline/setup.py). POST puts it away for good: done, once every step is, or skipped.
"""

import logging

from fastapi import APIRouter

from api.errors import ApiError
from auth.deps import AgreedUser
from database.session import Session
from observability.logs import event
from pipeline import setup
from schemas.setup import SetupEnd, SetupOut, SetupSteps

router = APIRouter(prefix="/setup", tags=["setup"])
log = logging.getLogger("jap.setup")


def _out(found: setup.SetupState) -> SetupOut:
    return SetupOut(
        show=found.show,
        outcome=found.outcome,  # type: ignore[arg-type]
        steps=SetupSteps(**found.steps),
    )


@router.get("", response_model=SetupOut)
async def get_setup(user: AgreedUser, session: Session) -> SetupOut:
    return _out(await setup.state(session, user))


@router.post("", response_model=SetupOut)
async def end_setup(body: SetupEnd, user: AgreedUser, session: Session) -> SetupOut:
    try:
        found = await setup.end(session, user, body.outcome)
    except setup.NotFinished as exc:
        raise ApiError(409, "not_finished", "Finish every step first, or skip setup") from exc
    event(log, "setup.ended", "Setup card put away", outcome=found.outcome)
    return _out(found)
