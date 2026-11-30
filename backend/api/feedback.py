"""Tester feedback (Phase 8: FB-1 to FB-4, decision 40).

router is the signed-in account's: send an entry, and ask whether a pop-up is due. It works on
the account's own rows only (row-level security, PRD S7). admin_router is the admin's Feedback
page: every account's entries with their context, and marking one read or done. To anyone
else it is Not Found (auth/deps.py admin_user), like the rest of /api/admin.

Nothing here logs what a person wrote: the event line says that an entry arrived and of which
kind, never its text (observability/scrub.py, FB-4). There is no email alert, on purpose: the
admin reads the page (decision 40).
"""

import logging
import uuid
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Request
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from api.errors import ApiError
from auth.deps import AdminUser, AgreedUser
from database.models import AppUser, Feedback
from database.session import Session
from observability.logs import event
from pipeline import feedback
from schemas.feedback import (
    FeedbackIn,
    FeedbackList,
    FeedbackOut,
    NextPrompt,
    Sent,
    StatusIn,
    WeekScore,
)

router = APIRouter(prefix="/feedback", tags=["feedback"])
admin_router = APIRouter(prefix="/admin/feedback", tags=["feedback"])
log = logging.getLogger("jap.feedback")


@router.post("", response_model=Sent, status_code=201)
async def send(body: FeedbackIn, user: AgreedUser, request: Request, session: Session) -> Sent:
    """Keep one entry, with the screen, the version, the trace and the account's own recent
    errors. A moment answered twice (two tabs) keeps the first answer."""
    if body.kind == "moment" and body.prompt not in feedback.MOMENTS:
        raise ApiError(422, "unknown_prompt", "That question isn't one JAP asks")
    prompt = feedback.CHECKIN if body.kind == "checkin" else body.prompt
    if body.kind == "button":
        prompt = ""
    values = {
        "user_id": user.id,
        "kind": body.kind,
        "prompt": prompt,
        "skipped": body.skipped,
        "tag": body.tag if body.kind == "button" else None,
        "thumbs": None if body.skipped or body.kind != "moment" else body.thumbs,
        "score": None if body.skipped or body.kind != "checkin" else body.score,
        "message": "" if body.skipped else body.message.strip(),
        "page": feedback.clean_page(body.page),
        "app_version": str(request.app.version),
        "trace": feedback.clean_trace([s.model_dump() for s in body.trace]),
        "errors": await feedback.recent_errors(session, user.id),
    }
    stmt = insert(Feedback).values(**values)
    if body.kind == "moment":
        stmt = stmt.on_conflict_do_nothing(
            index_elements=["user_id", "prompt"], index_where=Feedback.kind == "moment"
        )
    await session.execute(stmt)
    await session.commit()
    event(log, "feedback.sent", "Feedback arrived", kind=body.kind, skipped=body.skipped)
    return Sent()


@router.get("/next", response_model=NextPrompt)
async def next_prompt(user: AgreedUser, session: Session) -> NextPrompt:
    """The pop-up due now, if any. The browser shows it only once the screen is calm."""
    due = await feedback.due(session, user)
    if due is None:
        return NextPrompt()
    return NextPrompt(kind=due.kind, prompt=due.prompt, question=due.question)  # type: ignore[arg-type]


def _out(row: Feedback, email: str) -> FeedbackOut:
    return FeedbackOut(
        id=row.id,
        created_at=row.created_at,
        user_id=row.user_id,
        email=email,
        kind=row.kind,  # type: ignore[arg-type]
        prompt=row.prompt,
        skipped=row.skipped,
        tag=row.tag,
        thumbs=row.thumbs,
        score=row.score,
        message=row.message,
        page=row.page,
        app_version=row.app_version,
        trace=row.trace,
        errors=row.errors,
        status=row.status,  # type: ignore[arg-type]
    )


def _weeks(scores: list[tuple[str, int]]) -> list[WeekScore]:
    by_week: dict[str, list[int]] = defaultdict(list)
    for week, score in scores:
        by_week[week].append(score)
    out = []
    for week in sorted(by_week, reverse=True):
        got = by_week[week]
        promoters = sum(1 for s in got if s >= 9)
        detractors = sum(1 for s in got if s <= 6)
        out.append(
            WeekScore(
                week=week,
                answers=len(got),
                average=round(sum(got) / len(got), 1),
                nps=round(100 * (promoters - detractors) / len(got)),
            )
        )
    return out


@admin_router.get("", response_model=FeedbackList)
async def all_feedback(
    admin: AdminUser,
    session: Session,
    kind: str | None = None,
    status: str | None = None,
    user_id: uuid.UUID | None = None,
    skipped: bool = False,
) -> FeedbackList:
    """Every account's entries, newest first, with who wrote them (FB-4). Closed pop-ups are
    left out unless asked for: they say only that a question was not answered."""
    q = select(Feedback, AppUser.email).join(AppUser, AppUser.id == Feedback.user_id)
    if kind:
        q = q.where(Feedback.kind == kind)
    if status:
        q = q.where(Feedback.status == status)
    if user_id:
        q = q.where(Feedback.user_id == user_id)
    if not skipped:
        q = q.where(Feedback.skipped.is_(False))
    rows = (await session.execute(q.order_by(Feedback.created_at.desc()).limit(300))).all()
    new = await session.scalar(
        select(func.count())
        .select_from(Feedback)
        .where(Feedback.status == "new", Feedback.skipped.is_(False))
    )
    week = func.to_char(func.date_trunc("week", Feedback.created_at), "YYYY-MM-DD")
    scores = await session.execute(
        select(week, Feedback.score).where(
            Feedback.kind == feedback.CHECKIN,
            Feedback.score.is_not(None),
            Feedback.created_at >= func.now() - timedelta(weeks=12),
        )
    )
    return FeedbackList(
        entries=[_out(row, email) for row, email in rows],
        new=new or 0,
        weeks=_weeks([(w, s) for w, s in scores if s is not None]),
    )


@admin_router.put("/{feedback_id}", response_model=FeedbackOut)
async def set_status(
    feedback_id: uuid.UUID, body: StatusIn, admin: AdminUser, session: Session
) -> FeedbackOut:
    """Mark one entry read or done (or new again)."""
    found = (
        await session.execute(
            select(Feedback, AppUser.email)
            .join(AppUser, AppUser.id == Feedback.user_id)
            .where(Feedback.id == feedback_id)
        )
    ).first()
    if found is None:
        raise ApiError(404, "not_found", "No such feedback")
    row, email = found
    row.status = body.status
    await session.commit()
    await session.refresh(row)
    return _out(row, email)
