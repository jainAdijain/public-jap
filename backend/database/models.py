"""SQLAlchemy mappings for the tables the app writes so far.

The schema itself lives in migrations/versions (0001_initial); these classes only map it.
Every table the app writes has its class here.
"""

import uuid
from datetime import datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB, UUID
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from database.base import Base
from database.tenant import USER_ID_SQL
from schemas.job import ATS as AtsName

# AUTH-14: an account's role, and a session's mode, take one of these two values.
MEMBER = "member"
ADMIN = "admin"

ATS = ENUM(*(a.value for a in AtsName), name="ats", create_type=False)
WORK_MODE = ENUM("remote", "hybrid", "onsite", name="work_mode", create_type=False)
APPLY_MODE = ENUM("review", "automatic", name="apply_mode", create_type=False)
POSTING_STATE = ENUM("open", "closed", name="posting_state", create_type=False)
RUN_TRIGGER = ENUM(
    "resume_updated", "manual", "scheduled", "profile_saved", name="run_trigger", create_type=False
)
RUN_MODE = ENUM("find_only", "find_and_apply", name="run_mode", create_type=False)
LISTING_STATUS = ENUM(
    "not_applied", "ready_for_review", "applying", "applied", "needs_input", "failed",
    "manual_apply", "skipped", "closed", name="listing_status", create_type=False,
)  # fmt: skip
APPLICATION_STATUS = ENUM(
    "preparing", "ready_for_review", "applying", "applied", "needs_input", "failed",
    "cancelled", name="application_status", create_type=False,
)  # fmt: skip
RUN_STATUS = ENUM("queued", "running", "succeeded", "failed", name="run_status", create_type=False)


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )


def _owner(**kw: Any) -> Mapped[uuid.UUID]:
    """The account a private row belongs to (PRD S7). Left unset, the database fills it
    from the transaction's app.user_id (database/tenant.py), and refuses the row without one."""
    return mapped_column(
        UUID(as_uuid=True), ForeignKey("app_user.id"), server_default=text(USER_ID_SQL), **kw
    )


class Profile(Timestamps, Base):
    __tablename__ = "profile"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner(unique=True)
    tz: Mapped[str | None] = mapped_column(Text)  # None: JAP_TZ
    full_name: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    links: Mapped[list[dict[str, str]]] = mapped_column(JSONB, server_default="[]")
    target_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    must_have_skills: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    nice_to_have_skills: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    locations: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    remote_regions: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    remote_any: Mapped[bool] = mapped_column(Boolean, server_default="false")  # all remote jobs
    match_rule: Mapped[list[list[str]]] = mapped_column(
        JSONB, server_default='[["location", "role"]]'
    )
    work_modes: Mapped[list[str]] = mapped_column(
        ARRAY(WORK_MODE), server_default="{remote,hybrid,onsite}"
    )
    excluded_companies: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    excluded_title_words: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    tone_note: Mapped[str | None] = mapped_column(Text)
    apply_mode: Mapped[str] = mapped_column(APPLY_MODE, server_default="review")
    daily_run: Mapped[bool] = mapped_column(Boolean, server_default="false")
    daily_run_at: Mapped[time] = mapped_column(Time, server_default="06:00")
    daily_run_last_at: Mapped[datetime | None]
    daily_cap: Mapped[int] = mapped_column(Integer, server_default="20")
    # IDEA-17: this account's sending stopped, without turning the account off or taking
    # back its consent. The global switch is JAP_SUBMIT_ENABLED.
    submit_paused: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # F6: Automatic mode applies only at or above this share of my required skills.
    auto_apply_min_skills: Mapped[int] = mapped_column(SmallInteger, server_default="60")
    spend_cap_usd: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))  # None: .env cap
    # Consent (PRD S14): JAP may apply in my name, and may do it without asking (Automatic).
    # Null means not agreed, and nothing is submitted.
    submit_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    auto_opt_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ResumeVersion(Timestamps, Base):
    __tablename__ = "resume_version"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner()
    file_path: Mapped[str] = mapped_column(Text)
    file_sha256: Mapped[str] = mapped_column(Text)
    original_name: Mapped[str] = mapped_column(Text)
    mime: Mapped[str] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    parsed: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    parse_error: Mapped[str | None] = mapped_column(Text)
    accepted_at: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="false")
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())


class WatchedBoard(Timestamps, Base):
    __tablename__ = "watched_board"

    id: Mapped[uuid.UUID] = _id()
    ats: Mapped[str] = mapped_column(ATS)
    board_token: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    company_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    origin: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    last_checked_at: Mapped[datetime | None]
    last_ok: Mapped[bool | None]
    # JOBS-10: open jobs at the last read, and whether "Add a company" suggests it to everyone
    # (the starter list, or two or more accounts have followed it; migration 0030).
    job_count: Mapped[int | None]
    listed: Mapped[bool] = mapped_column(Boolean, server_default="false")


class Company(Timestamps, Base):
    """Canonical company: one row however many boards and spellings it has."""

    __tablename__ = "company"

    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(Text)
    canonical_name: Mapped[str] = mapped_column(Text, unique=True)
    careers_domain: Mapped[str | None] = mapped_column(Text, unique=True)


class CompanyAlias(Timestamps, Base):
    __tablename__ = "company_alias"

    alias: Mapped[str] = mapped_column(Text, primary_key=True)
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    origin: Mapped[str] = mapped_column(Text)  # auto or user


class Listing(Timestamps, Base):
    """One company plus one role (D1 to D4); what the dashboard shows."""

    __tablename__ = "listing"

    id: Mapped[uuid.UUID] = _id()
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    canonical_role: Mapped[str] = mapped_column(Text)
    title_display: Mapped[str] = mapped_column(Text)
    locations: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    work_mode: Mapped[str | None] = mapped_column(WORK_MODE)
    remote_regions: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    skills: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    seniority: Mapped[str | None] = mapped_column(Text)
    primary_posting_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    first_posted_at: Mapped[datetime | None]
    last_posted_at: Mapped[datetime | None]
    closed_at: Mapped[datetime | None]  # when its last open posting closed; None while open


class UserListing(Timestamps, Base):
    """What one listing is to one user (PRD S7): whether it matches their profile, how it
    fits their skills, and where their application stands. The listing itself holds only
    facts about the job. A row exists only for a listing that matches or has a status."""

    __tablename__ = "user_listing"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app_user.id"),
        primary_key=True,
        server_default=text(USER_ID_SQL),
    )
    listing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("listing.id"), primary_key=True
    )
    status: Mapped[str] = mapped_column(LISTING_STATUS, server_default="not_applied")
    matched: Mapped[list[str] | None] = mapped_column(ARRAY(Text))  # null = not listed (F3)
    matched_role: Mapped[str | None] = mapped_column(Text)  # target role it counts under (U2)
    # Skills match (F5), written with matched: my skills the job asks for, and the share of
    # my required ones (null = unknown: the job states no skills, or I have none required).
    required_hit: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    nice_hit: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    required_pct: Mapped[int | None] = mapped_column(SmallInteger)
    applied_at: Mapped[datetime | None]


class BoardFollow(Timestamps, Base):
    """A company one user follows (I8, PRD S7). The board itself is shared and is fetched
    while at least one follow of it is active (watched_board.active)."""

    __tablename__ = "board_follow"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app_user.id"),
        primary_key=True,
        server_default=text(USER_ID_SQL),
    )
    board_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("watched_board.id"), primary_key=True
    )
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")


class DedupOverride(Timestamps, Base):
    """A merge or split I chose (D5), remembered by posting so it survives later runs."""

    __tablename__ = "dedup_override"

    id: Mapped[uuid.UUID] = _id()
    kind: Mapped[str] = mapped_column(Text)  # merge or split
    posting_source: Mapped[str] = mapped_column(ATS)
    posting_external_id: Mapped[str] = mapped_column(Text)
    listing_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))


class PossibleDuplicate(Timestamps, Base):
    """A borderline pair (Near match) that the extract model merges or keeps apart."""

    __tablename__ = "possible_duplicate"

    id: Mapped[uuid.UUID] = _id()
    kind: Mapped[str] = mapped_column(Text)  # company or listing
    a_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    b_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    scores: Mapped[dict[str, Any]] = mapped_column(JSONB)
    decision: Mapped[str] = mapped_column(Text, server_default="open")


class Posting(Timestamps, Base):
    """One job found on one board (I2, I5, I6)."""

    __tablename__ = "posting"

    id: Mapped[uuid.UUID] = _id()
    source: Mapped[str] = mapped_column(ATS)
    external_id: Mapped[str] = mapped_column(Text)
    watched_board_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    listing_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    company_name_raw: Mapped[str] = mapped_column(Text)
    title_raw: Mapped[str] = mapped_column(Text)
    canonical_role: Mapped[str | None] = mapped_column(Text)
    requisition_id: Mapped[str | None] = mapped_column(Text)
    locations: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    department: Mapped[str | None] = mapped_column(Text)
    employment_type: Mapped[str | None] = mapped_column(Text)
    posted_at: Mapped[datetime | None]
    posting_url: Mapped[str] = mapped_column(Text)
    apply_url: Mapped[str] = mapped_column(Text)
    description_html: Mapped[str] = mapped_column(Text)
    description_text: Mapped[str] = mapped_column(Text)
    description_hash: Mapped[str] = mapped_column(Text)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    extracted: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    extracted_hash: Mapped[str | None] = mapped_column(Text)
    # embedding (vector(768)) is written and read with plain SQL in pipeline/enrich.py.
    embedded_hash: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(POSTING_STATE, server_default="open")
    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    closed_at: Mapped[datetime | None]
    # Why it is closed (I10): gone_from_board or unfollowed. Null while open.
    close_reason: Mapped[str | None] = mapped_column(Text)


class Run(Timestamps, Base):
    """One pipeline run (T4, T5)."""

    __tablename__ = "run"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner()
    trigger: Mapped[str] = mapped_column(RUN_TRIGGER)
    mode: Mapped[str] = mapped_column(RUN_MODE)
    scope: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    status: Mapped[str] = mapped_column(RUN_STATUS, server_default="queued")
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    counts: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    error: Mapped[str | None] = mapped_column(Text)
    inngest_run_id: Mapped[str | None] = mapped_column(Text)
    alert_sent_at: Mapped[datetime | None]


class Application(Timestamps, Base):
    """One apply attempt on a listing (Apply flow, A2). Frozen once Applied (a trigger)."""

    __tablename__ = "application"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner()
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    posting_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    status: Mapped[str] = mapped_column(APPLICATION_STATUS, server_default="preparing")
    mode: Mapped[str] = mapped_column(APPLY_MODE)
    resume_version_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    jd_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    captured_at: Mapped[datetime | None]
    form_fields: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    answers: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    cover_letter_text: Mapped[str | None] = mapped_column(Text)
    cover_letter_path: Mapped[str | None] = mapped_column(Text)
    claim_check: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    pending_questions: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    screenshot_path: Mapped[str | None] = mapped_column(Text)
    trace_path: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    submit_started_at: Mapped[datetime | None]
    submitted_at: Mapped[datetime | None]
    email_sent_at: Mapped[datetime | None]
    # A5, IDEA-16: when the site asked for the code it emailed, and the code itself while
    # the form waits for it. Cleared the moment the form takes it, and never logged.
    code_wanted_at: Mapped[datetime | None]
    security_code: Mapped[str | None] = mapped_column(Text)
    review_reason: Mapped[str | None] = mapped_column(Text)  # why Automatic mode still waits
    alert_sent_at: Mapped[datetime | None]
    inngest_run_id: Mapped[str | None] = mapped_column(Text)


class AnswerBank(Timestamps, Base):
    __tablename__ = "answer_bank"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner()
    question_pattern: Mapped[str] = mapped_column(Text)
    question_norm: Mapped[str] = mapped_column(Text)  # unique per user
    answer: Mapped[str] = mapped_column(Text)
    last_used_at: Mapped[datetime | None]


class SkillAlias(Timestamps, Base):
    __tablename__ = "skill_alias"

    alias: Mapped[str] = mapped_column(Text, primary_key=True)
    canonical: Mapped[str] = mapped_column(Text)


class LlmCall(Timestamps, Base):
    __tablename__ = "llm_call"

    id: Mapped[uuid.UUID] = _id()
    purpose: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(Text)
    input_sha256: Mapped[str] = mapped_column(Text)
    blocked: Mapped[bool] = mapped_column(Boolean, server_default="false")
    tokens_in: Mapped[int | None]
    tokens_out: Mapped[int | None]
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    latency_ms: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(Text)
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    application_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    # Whose allowance paid (PRD S12): None and system for reading shared job postings.
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    billed_to: Mapped[str] = mapped_column(Text, server_default="system")
    # PRIV-4: true only when the request passed redaction and the guard before it left
    # (llm/redact.py GuardedBody); how many personal values were replaced in it.
    guarded: Mapped[bool] = mapped_column(Boolean, server_default="false")
    redactions: Mapped[int] = mapped_column(Integer, server_default="0")
    # Phase 7: which provider the call went to (llm/providers.py ids).
    provider: Mapped[str] = mapped_column(Text, server_default="openrouter")


class UserSecret(Timestamps, Base):
    """One account's own API key, sealed (IDEA-19). The key is never here in the clear:
    llm/secrets.py opens it with the master key from the environment. `kind` is the
    provider (llm/providers.py); an account has one row at most (Phase 7)."""

    __tablename__ = "user_secret"

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    kind: Mapped[str] = mapped_column(Text, primary_key=True, server_default="openrouter")
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    # The last four characters, so a person can tell which key is saved.
    hint: Mapped[str] = mapped_column(Text, server_default="")
    # BILL-7: the models this account picked from its provider's list, for work on this
    # key only. None means the server's JAP_MODEL_EXTRACT / JAP_MODEL_WRITE.
    model_extract: Mapped[str | None] = mapped_column(Text)
    model_write: Mapped[str | None] = mapped_column(Text)
    # Phase 7: the OpenAI-compatible address, for the Other provider only.
    base_url: Mapped[str | None] = mapped_column(Text)


class FormCheck(Timestamps, Base):
    """One weekly live form test: a real open posting's form read, nothing submitted."""

    __tablename__ = "form_check"

    id: Mapped[uuid.UUID] = _id()
    ats: Mapped[str] = mapped_column(ATS)
    posting_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    url: Mapped[str | None] = mapped_column(Text)
    ok: Mapped[bool] = mapped_column(Boolean)
    fields: Mapped[int] = mapped_column(Integer, server_default="0")
    required: Mapped[int] = mapped_column(Integer, server_default="0")
    error: Mapped[str | None] = mapped_column(Text)
    screenshot_path: Mapped[str | None] = mapped_column(Text)


class AppUser(Timestamps, Base):
    """An account (PRD S1). The first one is the admin."""

    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = _id()
    email: Mapped[str] = mapped_column(Text)
    # Empty when this account signs in with Google only (S16). auth/passwords.py answers an
    # empty hash exactly as it answers a wrong password, so there is nothing to sign in to.
    password_hash: Mapped[str] = mapped_column(Text)
    # AUTH-14: 'member' or 'admin' (0031_admin_mode). An admin account looks for jobs like
    # anyone else in member mode, and runs the service only in admin mode (AuthSession.mode).
    role: Mapped[str] = mapped_column(Text, server_default="member")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_sign_ins: Mapped[int] = mapped_column(Integer, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    totp_secret: Mapped[str | None] = mapped_column(Text)
    totp_pending_secret: Mapped[str | None] = mapped_column(Text)
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    recovery_codes: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    # IDEA-16: this account's own forwarding address for the codes a job site emails,
    # jap+<code_token>@... None until they ask for one.
    code_token: Mapped[str | None] = mapped_column(Text)
    # TEN-9: Gmail's confirmation for that address, posted to the code domain where nobody
    # can read it, shown on Settings until the person is done with it.
    forward_confirm_code: Mapped[str | None] = mapped_column(Text)
    forward_confirm_link: Mapped[str | None] = mapped_column(Text)
    forward_confirm_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_sign_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The terms and privacy notice this account agreed to at sign-up (PRD S14). Null on an
    # account made before consent existed: it is asked once on its next visit.
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_version: Mapped[str | None] = mapped_column(Text)
    # What the admin set for this account in place of the plan's numbers (None: the plan's).
    limit_ai_usd: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    limit_boards: Mapped[int | None] = mapped_column(Integer)
    limit_applications: Mapped[int | None] = mapped_column(Integer)
    # Whether the admin lets this account use Automatic mode (launch decision D2). The
    # admin's own account needs no switch (pipeline/limits.py: automatic_allowed).
    may_automatic: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # UI-2: when the first-time setup card went away, and why (done, skipped, or before:
    # the account had started on its own when the walkthrough shipped). Null: it still shows.
    setup_ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    setup_outcome: Mapped[str | None] = mapped_column(Text)

    @hybrid_property
    def is_admin(self) -> bool:
        """Whether this account may switch to admin mode (AUTH-14). Kept as a name because
        "the admin" is how the rest of JAP speaks of this account."""
        return self.role == ADMIN

    @is_admin.inplace.setter
    def _is_admin_set(self, value: bool) -> None:
        self.role = ADMIN if value else MEMBER

    @is_admin.inplace.expression
    @classmethod
    def _is_admin_expr(cls) -> Any:
        return cls.role == ADMIN


class UserIdentity(Timestamps, Base):
    """An account somewhere else that signs in to this one (PRD S16). Found by
    (provider, subject): the provider's own id for the person, never their email."""

    __tablename__ = "user_identity"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    provider: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)  # what they said then; never looked up by


class Subscription(Timestamps, Base):
    """What an account pays for (IDEA-21), and the state the provider says it is in.

    Private to the account (migration 0018_billing): user_id is filled by the database from
    the transaction's app.user_id, and the policy hides every other row. One live row an
    account; cancelled and expired ones stay as history."""

    __tablename__ = "subscription"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner()
    provider: Mapped[str] = mapped_column(Text)
    provider_ref: Mapped[str] = mapped_column(Text)  # the provider's id for this subscription
    plan_code: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # The provider's own time for the state above: an event older than this is discarded.
    state_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BillingEvent(Timestamps, Base):
    """One webhook from a payment provider, handled exactly once (IDEA-21).

    No user_id: an event can name a subscription this database does not have, and the
    webhook inserts it before it knows whose it is. UNIQUE (provider, event_id) is the
    idempotency. The raw body is never kept — it carries the payer's name and address."""

    __tablename__ = "billing_event"

    id: Mapped[uuid.UUID] = _id()
    provider: Mapped[str] = mapped_column(Text)
    event_id: Mapped[str] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(Text)
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider_ref: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(Text)
    handled: Mapped[str | None] = mapped_column(Text)  # what it did, or why it did nothing
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AuthSession(Timestamps, Base):
    """A signed-in browser (stage signed_in) or a sign-in waiting for its code (two_step)."""

    __tablename__ = "auth_session"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_user.id"))
    token_hash: Mapped[str] = mapped_column(Text)
    stage: Mapped[str] = mapped_column(Text)
    code_tries: Mapped[int] = mapped_column(Integer, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    user_agent: Mapped[str | None] = mapped_column(Text)
    # AUTH-14: what this browser is doing now, 'member' or 'admin', and when admin mode
    # lapses back to member if left idle (0031_admin_mode).
    mode: Mapped[str] = mapped_column(Text, server_default="member")
    admin_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PasswordReset(Timestamps, Base):
    """An emailed reset link (PRD S4): single use, 30 minutes."""

    __tablename__ = "password_reset"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_user.id"))
    token_hash: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmailVerification(Timestamps, Base):
    """An emailed link that proves a new account's address (PRD S10): single use, 24 hours."""

    __tablename__ = "email_verification"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_user.id"))
    token_hash: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RateLimit(Base):
    """Tries per key (an address or an email, per route) in one time window (auth/limits.py)."""

    __tablename__ = "rate_limit"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, server_default="0")


class AppSetting(Base):
    """A switch the admin sets for the whole service (PRD S12), such as sign_up_paused."""

    __tablename__ = "app_setting"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class LogEvent(Base):
    """A warning or error, or a step line kept for an application timeline (PRD O3, O8)."""

    __tablename__ = "log_event"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    level: Mapped[str] = mapped_column(Text)
    event: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    logger: Mapped[str] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    application_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    posting_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    inngest_run_id: Mapped[str | None] = mapped_column(Text)
    fields: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")


class RouteStat(Base):
    """API requests per route per hour (PRD O4, O5)."""

    __tablename__ = "route_stat"

    hour: Mapped[datetime] = mapped_column(primary_key=True)
    method: Mapped[str] = mapped_column(Text, primary_key=True)
    route: Mapped[str] = mapped_column(Text, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, server_default="0")
    errors: Mapped[int] = mapped_column(Integer, server_default="0")
    total_ms: Mapped[int] = mapped_column(BigInteger, server_default="0")
    max_ms: Mapped[int] = mapped_column(Integer, server_default="0")


class AlertState(Base):
    """When a health alert was last emailed (PRD O6): at most once a day per key."""

    __tablename__ = "alert_state"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    last_sent_at: Mapped[datetime]
    detail: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # None: the service


class AiRule(Timestamps, Base):
    """The admin allows or blocks an AI provider, or one of its models, for one account or for
    everyone (Phase 7, PR 4: BILL-9). account_id None is everyone; model None is the whole
    provider. Not private data: every account reads the rules for everyone (0025_ai_rules)."""

    __tablename__ = "ai_rule"

    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    provider: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    effect: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, server_default="")


class Feedback(Timestamps, Base):
    """What one account told the admin from inside JAP (Phase 8: FB-1 to FB-4, 0026_feedback).

    kind is button (the sidebar), moment (a pop-up after a first step, prompt names it) or
    checkin (the recommend question). A pop-up closed without an answer is a row with skipped
    true, so it is never asked again on any device. trace and errors are context for the
    admin, recorded with no typed text and no ids (pipeline/feedback.py)."""

    __tablename__ = "feedback"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _owner()
    kind: Mapped[str] = mapped_column(Text)
    prompt: Mapped[str] = mapped_column(Text, server_default="")
    skipped: Mapped[bool] = mapped_column(Boolean, server_default="false")
    tag: Mapped[str | None] = mapped_column(Text)  # button: bug, idea or praise
    thumbs: Mapped[str | None] = mapped_column(Text)  # moment: up or down
    score: Mapped[int | None] = mapped_column(Integer)  # checkin: 0 to 10
    message: Mapped[str] = mapped_column(Text, server_default="")
    page: Mapped[str] = mapped_column(Text, server_default="")
    app_version: Mapped[str] = mapped_column(Text, server_default="")
    trace: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    status: Mapped[str] = mapped_column(Text, server_default="new")  # new, read or done
