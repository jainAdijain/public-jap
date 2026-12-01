"""The database steps of apply-listing (design doc: apply-listing, step by step).

Each function is one Inngest step and returns ids, statuses or times only, never answers
or resume text (Inngest stores step output). The application row is the record: the API
changes it (Approve, an answer, Skip) and then sends an event, and apply-listing reads the
row when it wakes, so a press that lands before the function starts waiting is not lost.

Every step works for one user (PRD S7, S13): the one the event names, which is the
session's (database/tenant.py). Their profile, resume, answer bank, daily cap and files are
the ones used, and an application that is not theirs is not found.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from auth import consent
from config import get_settings
from database import tenant
from database.models import (
    Application,
    AppUser,
    Company,
    Listing,
    Posting,
    Profile,
    ResumeVersion,
    Run,
    UserListing,
)
from llm import PersonalDataBlocked, SpendCapReached
from llm.client import ModelCallError, OutOfCredits
from observability import context
from observability.logs import event
from pipeline import storage
from pipeline.apply import fields as rules
from pipeline.apply import security_code
from pipeline.apply.answers import bank_answer, draft_answer, pick_option
from pipeline.apply.form import FormError, FormField, FormRead, Upload, read_form, submit_form
from pipeline.cover_letter import LetterFailed, generate, upload_name, write_pdf
from pipeline.limits import automatic_allowed, limits_for
from pipeline.resume import sensitive_from_profile
from pipeline.runs import in_scope, role_matcher
from pipeline.workspace import follows, profile_of, set_status
from pipeline.workspace import status_of as listing_status

ACTIVE = ("preparing", "ready_for_review", "applying", "needs_input")
CHOICE = ("select", "radio", "checkbox", "checkboxes")

log = logging.getLogger(__name__)


class Stop(Exception):
    """Nothing to do for this listing (already applied, skipped, closed or busy)."""


async def _app(session: AsyncSession, app_id: str, *, lock: bool = False) -> Application:
    query = select(Application).where(
        Application.id == uuid.UUID(app_id), Application.user_id == tenant.user_id(session)
    )
    app = await session.scalar(query.with_for_update() if lock else query)
    if app is None:
        raise Stop(f"application {app_id} not found")
    _bind(app)
    return app


def _bind(app: Application) -> None:
    """Every log line and model call from here on names this application (O1, O8)."""
    context.bind(
        application_id=app.id,
        posting_id=app.posting_id,
        run_id=app.run_id,
        listing_id=app.listing_id,
    )


MAYBE_SENT = (
    "Submit was pressed on this job before and JAP couldn't tell whether it went through. "
    "Check the employer's site or your email first, then confirm to try again"
)


async def maybe_sent(session: AsyncSession, listing_id: uuid.UUID) -> bool:
    """The latest attempt failed after Submit was pressed, without knowing the outcome:
    trying again could apply twice, so I confirm I checked first."""
    uid = tenant.user_id(session)
    last = await session.scalar(
        select(Application)
        .where(Application.listing_id == listing_id, Application.user_id == uid)
        .order_by(Application.created_at.desc())
        .limit(1)
    )
    return last is not None and last.status == "failed" and last.submit_started_at is not None


async def why_not(session: AsyncSession, listing_id: uuid.UUID) -> str | None:
    """None when the listing may be prepared now, else the reason it may not."""
    uid = tenant.user_id(session)
    listing = await session.get(Listing, listing_id)
    if listing is None:
        return "No such listing"
    status = await listing_status(session, listing_id)
    if status in ("applied", "skipped", "closed"):
        return f"The job is {status}"
    mine = [Application.listing_id == listing_id, Application.user_id == uid]
    applied = await session.scalar(
        select(Application.id).where(*mine, Application.status == "applied")
    )
    if applied is not None:  # one company and role is one listing, reposts included
        return "You already applied for this job"
    busy = await session.scalar(select(Application.id).where(*mine, Application.status.in_(ACTIVE)))
    if busy is not None:
        return "This job is already being prepared"
    primary = (
        await session.get(Posting, listing.primary_posting_id)
        if listing.primary_posting_id
        else None
    )
    if primary is None or primary.state != "open":
        return "The posting is closed"
    if not consent.may_submit(await profile_of(session, uid)):  # S14
        return consent.NEEDS_SUBMIT
    if await active_resume(session) is None:
        return "Upload a resume in Profile first"
    return None


async def active_resume(session: AsyncSession) -> ResumeVersion | None:
    """The session user's resume that goes out with applications."""
    found: ResumeVersion | None = await session.scalar(
        select(ResumeVersion).where(
            ResumeVersion.user_id == tenant.user_id(session), ResumeVersion.is_active
        )
    )
    return found


async def create_attempt(session: AsyncSession, listing_id: str, run_id: str | None) -> str:
    """check and create-attempt: the new application's id, or Stop."""
    lid = uuid.UUID(listing_id)
    account = await session.get(AppUser, tenant.user_id(session))
    if account is None or account.disabled_at is not None:  # turned off since it was queued
        raise Stop("This account is turned off")
    reason = await why_not(session, lid)
    if reason:
        raise Stop(reason)
    listing = await session.get(Listing, lid)
    profile = await profile_of(session)
    resume = await active_resume(session)
    assert listing is not None and listing.primary_posting_id and resume is not None
    # Mode is fixed here. Automatic needs the admin's say-so for this account (launch
    # decision D2); without it the job is prepared in Review mode and waits for the person.
    mode = profile.apply_mode if profile else "review"
    if mode == "automatic" and not await automatic_allowed(session, tenant.user_id(session)):
        mode = "review"
    app = Application(
        user_id=tenant.user_id(session),
        listing_id=lid,
        posting_id=listing.primary_posting_id,
        run_id=uuid.UUID(run_id) if run_id else None,
        mode=mode,
        resume_version_id=resume.id,
        attempts=1,
    )
    session.add(app)
    await set_status(session, lid, "applying")
    try:
        await session.commit()
    except IntegrityError as exc:  # one_active_attempt: another attempt got there first
        await session.rollback()
        raise Stop("This job is already being prepared") from exc
    _bind(app)
    event(log, "apply.created", f"Application started in {app.mode} mode", keep=True, mode=app.mode)
    return str(app.id)


async def snapshot(session: AsyncSession, app_id: str) -> str:
    """Freeze the JD (G5) and return the form's URL."""
    app = await _app(session, app_id)
    posting = await session.get(Posting, app.posting_id)
    assert posting is not None
    app.jd_snapshot = {
        "title": posting.title_raw,
        "text": posting.description_text,
        "html": posting.description_html,
        "posting_url": posting.posting_url,
        "apply_url": posting.apply_url,
        "source": posting.source,
        "locations": posting.locations,
    }
    app.captured_at = datetime.now(UTC)
    await session.commit()
    return posting.apply_url


def form_of(app: Application) -> list[FormField]:
    return [
        FormField(
            key=f["key"],
            label=f["label"],
            type=f["type"],
            required=bool(f["required"]),
            options=list(f.get("options") or []),
            max_chars=f.get("max_chars"),
            widget=str(f.get("widget") or ""),
        )
        for f in app.form_fields or []
    ]


async def save_form(session: AsyncSession, app_id: str, read: FormRead) -> None:
    app = await _app(session, app_id)
    app.form_fields = [{**f.as_dict(), "filled_from": ""} for f in read.fields]
    app.answers = {}
    if read.captcha:
        app.pending_questions = [
            {"key": "captcha", "label": "CAPTCHA", "reason": "The form shows a CAPTCHA, which JAP "
             "does not solve. Open the posting and apply by hand, or Skip.", "blocked": True}
        ]  # fmt: skip
    await session.commit()


@dataclass
class Mapped:
    # ready_for_review, needs_input, applying (Automatic mode), or cover_letter: a required
    # cover letter field has no letter yet, so the cover-letter step runs next
    status: str
    drafted: int
    pending: int


async def map_fields(session: AsyncSession, app_id: str) -> Mapped:
    """map-fields and draft-answers. Contact fields come from My profile by code, the
    resume file from the active resume, other questions from the answer bank; a required
    free-text question with no stored answer is drafted. A fact only I know, a required
    choice with no saved answer, or a file JAP doesn't have makes it Needs input."""
    app = await _app(session, app_id)
    if app.status not in ("preparing",):
        raise Stop(f"application is {app.status}")
    profile = await profile_of(session)
    listing = await session.get(Listing, app.listing_id)
    resume = await session.get(ResumeVersion, app.resume_version_id)
    assert listing is not None and resume is not None
    company = await session.get(Company, listing.company_id)
    jd = app.jd_snapshot or {}
    sensitive = sensitive_from_profile(profile)
    captcha = [q for q in app.pending_questions or [] if q.get("key") == "captcha"]

    old = {f["key"]: f for f in app.form_fields or []}
    answers: dict[str, str] = {}
    out: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    drafted = 0
    draft_failed = 0
    no_credits: str | None = None  # set once OpenRouter answers 402
    need_letter = False
    for f in form_of(app):
        prev = old.get(f.key, {})
        entry: dict[str, Any] = {**f.as_dict(), "filled_from": ""}
        value: str | None = None
        source = ""
        if rules.is_cover_letter_field(f):
            # Only a mandatory field gets a letter (C1); an optional one stays empty.
            if f.required and app.cover_letter_text:
                value = letter_value(f, app, company.name if company else "", profile)
                source = "you" if prev.get("filled_from") == "you" else "cover_letter"
            elif f.required:
                need_letter = True
        elif prev.get("filled_from") == "you" and (app.answers or {}).get(f.key):
            value, source = str((app.answers or {})[f.key]), "you"
        elif contact := (rules.contact_value(f, profile) if profile else None):
            source, value = f"profile:{contact[0]}", contact[1]
        elif rules.is_resume_field(f):
            value, source = resume.original_name, "resume"
        elif f.type == "file":
            if f.required:
                pending.append({"key": f.key, "label": f.label, "blocked": True,
                                "reason": "The form needs a file JAP doesn't have"})  # fmt: skip
        elif (saved := await bank_answer(session, f.label)) is not None:
            choice = f.type in CHOICE and bool(f.options)
            picked = pick_option(saved.answer, f.options) if choice else None
            if choice and picked is None and f.type != "checkbox":
                if f.required:
                    pending.append({"key": f.key, "label": f.label, "options": f.options,
                                    "reason": f'Your saved answer "{saved.answer}" is not one of '
                                    "the choices"})  # fmt: skip
            else:
                value, source = (picked or saved.answer), "answer_bank"
                saved.last_used_at = datetime.now(UTC)
        elif not f.required:
            pass  # optional fields only when an answer already exists
        elif rules.needs_my_fact(f):
            pending.append({"key": f.key, "label": f.label, "options": f.options,
                            "reason": "Only you know this"})  # fmt: skip
        elif f.type in CHOICE:
            pending.append({"key": f.key, "label": f.label, "options": f.options,
                            "reason": "A required choice with no saved answer"})  # fmt: skip
        elif rules.is_free_text(f) and no_credits is not None:
            # Out of credits earlier in this form: don't ask again for every question.
            pending.append({"key": f.key, "label": f.label, "draft_failed": True,
                            "reason": f"JAP couldn't draft an answer: {no_credits}"})  # fmt: skip
            draft_failed += 1
        elif rules.is_free_text(f):
            try:
                draft = await draft_answer(
                    session,
                    label=f.label,
                    max_chars=f.max_chars,
                    company=company.name if company else "",
                    title=str(jd.get("title") or listing.title_display),
                    jd_text=str(jd.get("text") or ""),
                    resume_text=resume.text or "",
                    profile=profile,
                    sensitive=sensitive,
                )
            except (ModelCallError, SpendCapReached, PersonalDataBlocked) as exc:
                if isinstance(exc, OutOfCredits):
                    no_credits = str(exc)
                log.warning("draft failed for %s (%s): %s", app.id, f.label, exc)
                pending.append({"key": f.key, "label": f.label, "draft_failed": True,
                                "reason": f"JAP couldn't draft an answer: {exc}"})  # fmt: skip
                draft_failed += 1
            else:
                if draft.answer is None:
                    reason = f"Only you know this ({draft.missing_fact})"
                    pending.append({"key": f.key, "label": f.label, "reason": reason})
                else:
                    value, source = draft.answer, "drafted"
                    drafted += 1
        else:  # a required number or date with nothing stored
            pending.append({"key": f.key, "label": f.label, "reason": "Only you know this"})
        if value:
            answers[f.key] = value
            entry["filled_from"] = source
        out.append(entry)

    pending = captcha + pending
    event(
        log,
        "apply.mapped",
        f"Mapped {len(out)} fields: {drafted} drafted, {len(pending)} need input",
        keep=True,
        fields=len(out),
        drafted=drafted,
        pending=len(pending),
        cover_letter=need_letter,
    )
    if draft_failed and app.run_id:
        await bump(session, app.run_id, "draft_failed", draft_failed)
    app.form_fields = out
    app.answers = answers
    if need_letter:  # the cover-letter step writes it, then settles the status
        app.pending_questions = pending or None
        await session.commit()
        return Mapped(status="cover_letter", drafted=drafted, pending=len(pending))
    await settle(session, app, pending)
    return Mapped(status=app.status, drafted=drafted, pending=len(pending))


async def unclear(session: AsyncSession, app: Application) -> str | None:
    """Why Automatic mode must not submit this job on its own (A3), or None. A job whose
    work mode the posting doesn't state (Work mode unclear) waits for me."""
    listing = await session.get(Listing, app.listing_id)
    if listing is not None and listing.work_mode is None:
        return "Work mode unclear: the posting doesn't say remote, hybrid or onsite"
    return None


async def settle(session: AsyncSession, app: Application, pending: list[dict[str, Any]]) -> None:
    """Needs input when anything is pending, else Ready for review, or applying in
    Automatic mode when nothing about the job is unclear (A3)."""
    app.pending_questions = pending or None
    app.review_reason = await unclear(session, app) if app.mode == "automatic" else None
    if pending:
        app.status = "needs_input"
    elif app.mode == "automatic" and app.review_reason is None:
        app.status = "applying"
    else:
        app.status = "ready_for_review"
    await set_status(session, app.listing_id, app.status)
    if app.status == "needs_input" and app.run_id:
        await bump(session, app.run_id, "needs_input")
    elif app.status == "ready_for_review" and app.run_id:
        await bump(session, app.run_id, "ready_for_review")
    await session.commit()


def letter_fields(app: Application) -> list[dict[str, Any]]:
    return [f for f in app.form_fields or []
            if f["required"] and rules.is_cover_letter_field(FormField(
                key=f["key"], label=f["label"], type=f["type"], required=True))]  # fmt: skip


def letter_value(f: FormField, app: Application, company: str, profile: Profile | None) -> str:
    """What a cover letter field holds: the text itself, or the PDF's file name."""
    if f.type == "file":
        return upload_name(profile.full_name if profile else None, company)
    return app.cover_letter_text or ""


async def set_letter(session: AsyncSession, app: Application, text: str, *, source: str) -> None:
    """Keep a letter on the application (written by JAP, or mine): its text, the PDF built
    from it, and every cover letter field filled with it. The caller commits."""
    listing = await session.get(Listing, app.listing_id)
    assert listing is not None
    company = await session.get(Company, listing.company_id)
    profile = await profile_of(session)
    company_name = company.name if company else ""
    title = str((app.jd_snapshot or {}).get("title") or listing.title_display)
    app.cover_letter_text = text.strip()
    contact = " · ".join(v for v in [profile.email, profile.phone] if v) if profile else ""
    path = await write_pdf(
        storage.user_path(app.user_id, "cover_letters", f"{app.id}.pdf"),
        app.cover_letter_text,
        name=(profile.full_name if profile else None) or "",
        contact=contact,
        company=company_name,
        title=title,
    )
    app.cover_letter_path = str(path)
    answers = dict(app.answers or {})
    out = []
    keys = {f["key"] for f in letter_fields(app)}
    for f in app.form_fields or []:
        if f["key"] in keys:
            ff = FormField(key=f["key"], label=f["label"], type=f["type"], required=True)
            answers[f["key"]] = letter_value(ff, app, company_name, profile)
            f = {**f, "filled_from": source}
        out.append(f)
    app.form_fields = out
    app.answers = answers


async def write_cover_letter(session: AsyncSession, app_id: str) -> dict[str, Any]:
    """cover-letter (C1 to C6): write the letter for the mandatory field, check its claims
    against the resume, regenerate once, then settle the status. Two failures add a Needs
    input question instead, so nothing is sent without the required letter. Returns what
    the Inngest UI may show: the redacted prompt's start, never the letter or my name."""
    app = await _app(session, app_id)
    if app.status != "preparing":
        raise Stop(f"application is {app.status}")
    fields = letter_fields(app)
    pending = list(app.pending_questions or [])
    if not fields or app.cover_letter_text:
        await settle(session, app, pending)
        return {"status": app.status, "letter": "not needed"}
    profile = await profile_of(session)
    listing = await session.get(Listing, app.listing_id)
    resume = await session.get(ResumeVersion, app.resume_version_id)
    assert listing is not None and resume is not None
    company = await session.get(Company, listing.company_id)
    jd = app.jd_snapshot or {}
    try:
        letter = await generate(
            session,
            company=company.name if company else "",
            title=str(jd.get("title") or listing.title_display),
            role=listing.canonical_role,
            jd_text=str(jd.get("text") or ""),
            resume_text=resume.text or "",
            tone_note=profile.tone_note if profile else None,
            sensitive=sensitive_from_profile(profile),
        )
    except LetterFailed as exc:
        app = await _app(session, app_id)
        f = fields[0]
        if str(exc).startswith("Spend cap reached"):  # no model call was made (Phase 8)
            reason = (
                f"{exc}, so JAP wrote no cover letter, and nothing is sent without one. "
                "Paste your own letter here, raise the AI limit in Settings, or Skip."
            )
        else:
            reason = (
                "JAP could not write a cover letter that passed the resume check twice "
                f"({exc}). Paste your own letter here, or Skip."
            )
        pending.append({"key": f["key"], "label": f["label"], "reason": reason})
        await settle(session, app, pending)
        return {"status": app.status, "letter": "failed twice", "error": str(exc)[:500]}
    app = await _app(session, app_id)
    app.claim_check = letter.claims
    await set_letter(session, app, letter.text, source="cover_letter")
    await settle(session, app, pending)
    return {
        "status": app.status,
        "letter": "written",
        "attempts": letter.attempts,
        "words": len(letter.text.split()),
        "claims_checked": len(letter.claims),
        "format": "pdf" if any(f["type"] == "file" for f in fields) else "text",
        "prompt_sent_to_model": letter.prompt_excerpt,
        "placeholders_in_prompt": letter.placeholders,
        "name_filled_in_locally": "[NAME]" not in letter.text,
    }


async def status_of(session: AsyncSession, app_id: str) -> str:
    return (await _app(session, app_id)).status


async def bump(session: AsyncSession, run_id: uuid.UUID, key: str, by: int = 1) -> None:
    """Add to a run's count (applied, failed, needs input, answers not drafted), as each
    attempt ends."""
    run = await session.scalar(
        select(Run)
        .where(Run.id == run_id, Run.user_id == tenant.user_id(session))
        .with_for_update()
    )
    if run is not None:
        counts = dict(run.counts or {})
        counts[key] = int(counts.get(key) or 0) + by
        run.counts = counts


def local_midnight(now: datetime, tz: str) -> datetime:
    local = now.astimezone(ZoneInfo(tz))
    return local.replace(hour=0, minute=0, second=0, microsecond=0)


async def my_tz(session: AsyncSession) -> str:
    """The zone the session user's day (and so their daily cap) is counted in."""
    profile = await profile_of(session)
    return (profile.tz if profile else None) or get_settings().jap_tz


async def applied_today(session: AsyncSession, now: datetime) -> int:
    """How many applications the session user has sent since their midnight."""
    since = local_midnight(now, await my_tz(session))
    n = await session.scalar(
        select(func.count())
        .select_from(Application)
        .where(
            Application.user_id == tenant.user_id(session),
            Application.status == "applied",
            Application.submitted_at >= since,
        )
    )
    return int(n or 0)


async def daily_cap(session: AsyncSession) -> int:
    return (await limits_for(session, tenant.user_id(session))).applications_per_day


async def ats_of(session: AsyncSession, app: Application) -> str | None:
    """Which job site this application is to, for the pacing that is per site."""
    return await session.scalar(select(Posting.source).where(Posting.id == app.posting_id))


async def wait_before_submit(
    session: AsyncSession, now: datetime, ats: str | None = None
) -> datetime | None:
    """When submitting must wait until, or None to go now.

    Four things can say no. Two are this account's own (A1): its daily cap, and 30 seconds
    since its own last application. Two are the service's, because a job site sees the
    service and not one user (IDEA-17): a gap between any two applications to the same
    site, and a ceiling on what everyone together sends in a day. The service-wide pair
    read through functions that return a number and never a row (migration 0020), so one
    account still cannot see another's applications."""
    settings = get_settings()
    tomorrow = local_midnight(now, await my_tz(session)) + timedelta(days=1, minutes=1)
    if await applied_today(session, now) >= await daily_cap(session):
        return tomorrow
    last: datetime | None = await session.scalar(
        select(func.max(Application.submitted_at)).where(
            Application.user_id == tenant.user_id(session)
        )
    )
    gap = timedelta(seconds=settings.jap_apply_gap_seconds)
    if last is not None and now - last < gap:
        return last + gap

    ceiling = settings.jap_daily_applications_total
    if ceiling > 0:
        since = local_midnight(now, get_settings().jap_tz)
        sent = await session.scalar(text("SELECT jap_applied_today(:since)"), {"since": since})
        if int(sent or 0) >= ceiling:
            return tomorrow
    site_gap = timedelta(seconds=settings.jap_apply_ats_gap_seconds)
    if ats and site_gap:
        site_last: datetime | None = await session.scalar(
            text("SELECT jap_last_submit(:ats)"), {"ats": ats}
        )
        if site_last is not None and now - site_last < site_gap:
            return site_last + site_gap
    return None


def _file_letters(app: Application) -> list[str]:
    return [f["key"] for f in letter_fields(app) if f["type"] == "file"]


class SubmitRetry(Exception):
    """Submit failed before the button was pressed: safe to try again."""


async def submit(session: AsyncSession, app_id: str) -> dict[str, Any]:
    """submit: {"wait_until": iso} when the cap or the gap says not yet, else
    {"status": "applied" | "failed"}. Submit is pressed at most once per attempt: a retry
    that finds submit_started_at set without a confirmation fails the attempt as "submit
    outcome unknown", so I check by hand. submit_started_at stays set on a Failed attempt
    whose Submit may have gone through, and Retry asks me to check first."""
    now = datetime.now(UTC)
    app = await _app(session, app_id, lock=True)
    if app.status != "applying":
        raise Stop(f"application is {app.status}")
    # The opt-in again, here rather than only at create-attempt (S14): Approve moves a
    # waiting attempt straight to applying, so this is the last point before Submit.
    if not await consent.may_submit_for(session, app.user_id):
        await fail(session, app, consent.NEEDS_SUBMIT)
        return {"status": "failed"}
    ats = await ats_of(session, app)
    until = await wait_before_submit(session, now, ats)
    if until is not None:
        await session.rollback()
        return {"wait_until": until.isoformat()}
    # IDEA-17: this account's own sending is paused. Not a failure and not a refusal of
    # consent — it waits, the same as the daily cap does.
    profile = await profile_of(session)
    if profile is not None and profile.submit_paused:
        await session.rollback()
        return {"wait_until": (now + timedelta(hours=1)).isoformat(), "paused": True}
    if app.submit_started_at is not None:
        await fail(session, app, "Submit outcome unknown: check the employer's site by hand")
        return {"status": "failed"}
    settings = get_settings()
    if not settings.jap_submit_enabled:  # H4: only prod sends
        await fail(session, app, f"Sending is off in {settings.jap_env}: nothing was sent")
        return {"status": "failed"}
    app.submit_started_at = now
    fields = form_of(app)
    answers = {k: str(v) for k, v in (app.answers or {}).items()}
    resume = await session.get(ResumeVersion, app.resume_version_id)
    url = str((app.jd_snapshot or {}).get("apply_url") or "")
    await session.commit()
    assert resume is not None
    upload = Upload(Path(resume.file_path), resume.original_name, resume.mime)
    files = {f["key"]: upload for f in app.form_fields or [] if f.get("filled_from") == "resume"}
    for key in _file_letters(app) if app.cover_letter_path else []:
        assert app.cover_letter_path is not None
        name = answers.get(key) or "Cover-Letter.pdf"
        files[key] = Upload(Path(app.cover_letter_path), name, "application/pdf")
    shot = storage.user_path(app.user_id, "screenshots", f"{app_id}.png")
    trace = storage.user_path(app.user_id, "traces", f"{app_id}.zip")
    site = security_code.site_of(url)
    settings = get_settings()
    # A5, IDEA-16: every account can finish a form that asks for a code, not only the
    # admin. The mailbox is read when there is one, and only for mail addressed to this
    # account's own forwarding token so two people waiting cannot be crossed; an account
    # with no token reads the mailbox unfiltered, which is right only on a single-user
    # stack and is why the admin keeps working as before. Whatever the mailbox does, the
    # person can type the code in, so get_code is always given.
    account = await session.get(AppUser, app.user_id)
    token = account.code_token if account else None
    # With a code domain (TEN-9) a token's mail never reaches the mailbox: it is posted to
    # /api/inbound/email and parked on the row, which the waiter watches anyway.
    by_service = token is not None and security_code.code_domain() is not None
    reads_mail = (
        bool(settings.email_from and settings.email_password)
        and not by_service
        and (token is not None or bool(account and account.is_admin))
    )
    get_code = (
        security_code.waiter(site, app_id, token, reads_mail=reads_mail)
        if site is not None
        else None
    )
    result = await submit_form(url, fields, answers, files, shot, trace, get_code)
    # IDEA-17: what each job site did with it. These rates are what say whether the
    # service is being treated as a bot, and so whether IDEA-18 is needed.
    event(log, "apply.outcome", f"{ats or 'unknown'} answered the submission", keep=True,
          ats=ats or "unknown", confirmed=result.confirmed, rejected=result.rejected,
          needs_code=result.needs_code, clicked=result.clicked)  # fmt: skip
    app = await _app(session, app_id, lock=True)
    if not result.clicked:
        event(log, "apply.submit_retry", f"Submit not pressed: {result.error}",
              level=logging.WARNING, keep=True)  # fmt: skip
        app.submit_started_at = None
        await session.commit()
        raise SubmitRetry(result.error or "Could not fill the form")
    if not result.confirmed:
        app.screenshot_path = str(shot) if result.screenshot else None
        app.trace_path = str(trace) if trace.exists() else None
        if result.rejected:  # the form kept its invalid fields: nothing was sent
            app.submit_started_at = None
        await fail(session, app, result.error or "No confirmation after submit")
        return {"status": "failed"}
    submitted = datetime.now(UTC)
    app.status = "applied"
    app.submitted_at = submitted
    # The code has done its work. This is the same statement that freezes the row, so it
    # is the last chance to take it off (A5, IDEA-16).
    app.security_code = None
    app.code_wanted_at = None
    app.screenshot_path = str(shot) if result.screenshot else None
    app.trace_path = str(trace) if trace.exists() else None
    app.pending_questions = None
    app.error = None
    await set_status(session, app.listing_id, "applied", applied_at=submitted)
    if app.run_id:
        await bump(session, app.run_id, "applied")
    await session.commit()
    event(log, "apply.submitted", "Submitted and confirmed", keep=True)
    return {"status": "applied"}


async def fail(session: AsyncSession, app: Application, error: str) -> None:
    if app.status in ("applied", "cancelled", "failed"):
        return
    _bind(app)
    event(log, "apply.failed", f"Application failed: {error}", level=logging.WARNING, keep=True)
    app.status = "failed"
    app.error = error[:1000]
    app.security_code = None  # it is no use now, and it is not ours to keep (IDEA-16)
    app.code_wanted_at = None
    await set_status(session, app.listing_id, "failed")
    if app.run_id:
        await bump(session, app.run_id, "failed")
    await session.commit()


async def fail_by_id(session: AsyncSession, app_id: str, error: str) -> None:
    try:
        app = await _app(session, app_id, lock=True)
    except Stop:
        return
    await fail(session, app, error)


async def expire(session: AsyncSession, app_id: str, what: str) -> None:
    """A wait ran out (14 days): the attempt fails so the listing can be tried again."""
    await fail_by_id(session, app_id, f"No {what} within 14 days")


async def read_and_save(session: AsyncSession, app_id: str, url: str) -> int:
    """read-form: open the form with Playwright and keep its fields. A FormError keeps a
    screenshot of the page on the application (U15), then Inngest retries the step."""
    shot = storage.user_path(tenant.user_id(session), "screenshots", f"{app_id}.png")
    try:
        read = await read_form(url, shot)
    except FormError:
        if shot.exists():
            app = await _app(session, app_id)
            app.screenshot_path = str(shot)
            await session.commit()
        raise
    await save_form(session, app_id, read)
    event(log, "apply.form_read", f"Read the form: {len(read.fields)} fields", keep=True,
          fields=len(read.fields))  # fmt: skip
    return len(read.fields)


def skills_bar(profile: Profile | None) -> int:
    """The % of my required skills a job needs before Automatic mode applies on its own
    (F6); 0 when there is no bar: Review mode, no required skills, or the bar set to 0."""
    if profile is None or profile.apply_mode != "automatic" or not profile.must_have_skills:
        return 0
    return int(profile.auto_apply_min_skills)


async def pick(session: AsyncSession, run_id: str) -> list[str]:
    """pick (Find and apply): listed, Not applied listings with an open primary posting,
    newest first, up to what is left of today's cap. A run scoped to some roles picks
    only the listings counted under those roles.

    In Automatic mode JAP sends on its own, so it picks only jobs at or above the auto-apply
    bar (F6): at least auto_apply_min_skills % of my required skills. A job below the bar,
    or with Skills not stated, stays Not applied on the list for me to apply by hand. With
    no required skills, or a bar of 0, there is nothing to measure and every job is picked.
    Review mode prepares for me to read first, so the bar does not apply there."""
    uid = tenant.user_id(session)
    run = await session.scalar(select(Run).where(Run.id == uuid.UUID(run_id), Run.user_id == uid))
    profile = await profile_of(session)
    if run is None or run.mode != "find_and_apply":
        return []
    # Consent (S14). Preparing needs the opt-in to apply at all, or every attempt would
    # Stop at create-attempt; Automatic mode, which sends without asking, needs its own.
    if not consent.may_submit(profile):
        return []
    if profile is not None and profile.apply_mode == "automatic":
        if not consent.may_apply_automatically(profile):
            return []
    if await active_resume(session) is None:
        return []
    left = await daily_cap(session) - await applied_today(session, datetime.now(UTC))
    if left <= 0:
        return []
    watched = select(Posting.listing_id).where(Posting.watched_board_id.in_(follows(uid)))
    where = [
        UserListing.user_id == uid,
        UserListing.matched.is_not(None),
        UserListing.status == "not_applied",
        Listing.id.in_(watched),
        Posting.state == "open",
    ]
    bar = skills_bar(profile)
    if bar:
        where.append(UserListing.required_pct >= bar)
    rows = await session.scalars(
        select(Listing)
        .join(UserListing, UserListing.listing_id == Listing.id)
        .join(Posting, Posting.id == Listing.primary_posting_id)
        .where(*where)
        .order_by(Listing.last_posted_at.desc().nulls_last())
    )
    matcher = role_matcher((run.scope or {}).get("roles"))
    out: list[str] = []
    for listing in rows:
        if len(out) >= left:
            break
        if not in_scope(listing.title_display, matcher) or await why_not(session, listing.id):
            continue
        out.append(str(listing.id))
    return out
