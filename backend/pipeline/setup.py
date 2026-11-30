"""The first-time setup walkthrough (UI-2, Phase 8, decision 41).

A new account sees one card on Jobs that takes it through the one flow that makes JAP useful:
upload a resume, check the skills found in it, add job titles, follow a company, then save
and let the first search finish. Each step is read from the account's own data every time,
not stored, so the card resumes on any device, and someone who sets JAP up their own way
sees each step as done.

Whether the card shows at all is stored on the account (app_user.setup_outcome): it goes away
for good when every step is done or the person presses Skip setup. The admin never sees it.

The feedback pop-ups (pipeline/feedback.py) read the outcome too: while the card is still
showing, the "first company" question is held, and an account that finishes setup is asked
one "Was setting up clear?" question in its place.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AppUser, BoardFollow, Profile, ResumeVersion, Run

# The steps, in the order the card lists them.
STEPS = ("resume", "skills", "roles", "company", "search")

DONE = "done"
SKIPPED = "skipped"
BEFORE = "before"  # the account had started on its own when the walkthrough shipped


class NotFinished(ValueError):
    """Setup cannot be marked done while a step is still open."""


@dataclass(frozen=True)
class SetupState:
    show: bool
    outcome: str | None
    steps: dict[str, bool]

    @property
    def finished(self) -> bool:
        return all(self.steps.values())


async def steps(session: AsyncSession, user_id: uuid.UUID) -> dict[str, bool]:
    """Which steps this account has done, read from its own rows."""
    profile = await session.scalar(select(Profile).where(Profile.user_id == user_id))
    first_follow = await session.scalar(
        select(func.min(BoardFollow.created_at)).where(
            BoardFollow.user_id == user_id, BoardFollow.active
        )
    )
    # A search counts once it finished after the first company was followed: one before
    # that had nothing to look at.
    searched = first_follow is not None and bool(
        await session.scalar(
            select(
                exists().where(
                    Run.user_id == user_id,
                    Run.status == "succeeded",
                    Run.ended_at >= first_follow,
                )
            )
        )
    )
    has_resume = bool(
        await session.scalar(select(exists().where(ResumeVersion.user_id == user_id)))
    )
    return {
        "resume": has_resume,
        "skills": bool(profile and (profile.must_have_skills or profile.nice_to_have_skills)),
        "roles": bool(profile and profile.target_roles),
        "company": first_follow is not None,
        "search": searched,
    }


async def state(session: AsyncSession, user: AppUser) -> SetupState:
    return SetupState(
        show=not user.is_admin and user.setup_outcome is None,
        outcome=user.setup_outcome,
        steps=await steps(session, user.id),
    )


async def end(
    session: AsyncSession, user: AppUser, outcome: str, now: datetime | None = None
) -> SetupState:
    """Put the card away for good: done once every step is, or skipped at any time. Ending
    it twice keeps the first outcome."""
    current = await state(session, user)
    if user.setup_outcome is not None:
        return current
    if outcome == DONE and not current.finished:
        raise NotFinished
    user.setup_outcome = outcome
    user.setup_ended_at = now or datetime.now(UTC)
    await session.commit()
    return await state(session, user)
