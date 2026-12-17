"""The admin's view of the service (PRD S12): accounts, the sign-up switch and the invite list
(launch decision D4)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from schemas.profile import AiSource, Plan, Spend


class AccountOut(BaseModel):
    id: UUID
    email: str
    is_admin: bool
    joined_at: datetime
    last_sign_in_at: datetime | None
    # active, unverified (the emailed link not opened yet) or off (turned off by the admin)
    state: str
    spend: Spend  # this month, against the account's own allowance
    plan: Plan  # its limits, with custom=True when the admin set any of them
    ai_source: AiSource = "none"  # own key, credit on JAP's key, or neither (D1)
    may_automatic: bool = False  # the admin lets it use Automatic mode (D2)


class LimitsIn(BaseModel):
    """The admin's numbers for one account. None puts that one back on the plan's."""

    ai_usd: float | None = Field(default=None, ge=0, le=1000)
    boards: int | None = Field(default=None, ge=0, le=10000)
    applications_per_day: int | None = Field(default=None, ge=0, le=100)


class InviteOut(BaseModel):
    """One address on the invite list (D4), for the admin's Invites tab."""

    email: str
    added_at: datetime | None  # None: added before the date was kept
    warned_at: datetime | None = None  # when the last reminder was emailed (AUTH-15)
    lapses_at: datetime | None = None  # when it leaves the list unless used; None: no reminder


class InviteExpiry(BaseModel):
    """AUTH-15: while on (and sign-up is paused), an unused invite is reminded warn_days after
    it was added and leaves the list revoke_days after a reminder. Off until the admin says."""

    on: bool = False
    warn_days: int = Field(default=7, ge=1, le=90)
    revoke_days: int = Field(default=3, ge=1, le=90)


class Accounts(BaseModel):
    accounts: list[AccountOut]
    sign_up_paused: bool
    # Addresses that may sign up while sign-up is paused (D4); each leaves once it is used.
    invites: list[str] = []
    invite_list: list[InviteOut] = []  # the same addresses, with the date each was added
    invite_expiry: InviteExpiry  # the admin's remind-and-lapse switch (AUTH-15)
    spend_total: Spend  # every account and the shared job postings together
    spend_shared: Spend  # reading shared job postings, against the service's budget


class SignUpSwitch(BaseModel):
    paused: bool


class AutomaticSwitch(BaseModel):
    allowed: bool


class InviteIn(BaseModel):
    email: EmailStr


class AiRuleIn(BaseModel):
    """BILL-9: allow or block a provider, or one of its models, for one account or everyone."""

    account_id: UUID | None = None  # None: everyone
    provider: str = Field(min_length=1, max_length=40)
    model: str | None = Field(default=None, max_length=200)  # None: the whole provider
    effect: Literal["allow", "block"]
    note: str = Field(default="", max_length=300)  # what the account is shown with a block


class AiRuleOut(BaseModel):
    id: UUID
    account_id: UUID | None
    email: str | None  # None: everyone
    provider: str
    provider_label: str
    model: str | None
    effect: str
    note: str
    created_at: datetime


class AiProviderRow(BaseModel):
    id: str
    label: str
    on_here: bool  # on JAP_AI_PROVIDERS (or its defaults) before any rule


class AiRules(BaseModel):
    rules: list[AiRuleOut]
    providers: list[AiProviderRow]
