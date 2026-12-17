import { traceApi, type TraceStep } from '../trace'

// Same origin by default (H2): Caddy in test and prod, Vite's proxy in dev, pass /api to the app.
const API_URL = import.meta.env.VITE_API_URL ?? ''

export class ApiError extends Error {
  code: string
  status: number
  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

/** Fired when the API says the session has ended (PRD S5), so the app shows sign-in again. */
export const SIGNED_OUT_EVENT = 'jap:signed-out'
/** Fired when the API refuses because the notice has changed (S14): the app asks for the tick. */
export const NEEDS_TERMS_EVENT = 'jap:needs-terms'
/** Fired when an admin call finds admin mode off or lapsed (AUTH-14): the console offers the switch again. */
export const ADMIN_MODE_OFF_EVENT = 'jap:admin-mode-off'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // The session cookie rides along (PRD S5); it is HttpOnly, so scripts never see it.
  const resp = await fetch(`${API_URL}${path}`, { credentials: 'include', ...init })
  traceApi(init?.method ?? 'GET', path, resp.status, resp.headers.get('X-Request-ID')) // FB-4
  if (resp.status === 204) return undefined as T
  const body = await resp.json().catch(() => null)
  if (!resp.ok) {
    const err = body?.error
    if (resp.status === 401 && err?.code === 'signed_out') window.dispatchEvent(new Event(SIGNED_OUT_EVENT))
    if (resp.status === 403 && err?.code === 'terms_not_accepted') window.dispatchEvent(new Event(NEEDS_TERMS_EVENT))
    if (resp.status === 403 && err?.code === 'admin_mode_off') window.dispatchEvent(new Event(ADMIN_MODE_OFF_EVENT))
    throw new ApiError(resp.status, err?.code ?? 'error', err?.message ?? `API answered ${resp.status}`)
  }
  return body as T
}

const json = (method: string, data: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

export type Check = { ok: boolean; detail: string }
export type Health = { ok: boolean; env?: string; checks: Record<string, Check> }

export type WorkMode = 'remote' | 'hybrid' | 'onsite'
/** What a job can fit on. Skills never hide a job (PRD 1.21), so they are not a condition. */
export type Condition = 'role' | 'location'
export type Link = { label: string; url: string }
export type Spend = { month_usd: number; cap_usd: number; reached: boolean }
/** This account's own OpenRouter key (IDEA-19). Never the key: `hint` is its last 4 characters.
 *  `available` is false when the service has no master key, so none can be saved at all. */
export type ApiKey = {
  available: boolean
  set: boolean
  hint: string
  saved_at: string | null
  /** The models picked for this key (BILL-7); null is the server's default, named beside it. */
  model_extract: string | null
  model_write: string | null
  default_extract: string
  default_write: string
  /** BILL-8: the provider the key is for; provider_offered is false once the admin turns it off. */
  provider: string
  provider_label: string
  base_url: string | null
  provider_offered: boolean
  /** BILL-9: why AI on this key has stopped (the admin blocked the provider or a model), or ''. */
  stopped: string
}
/** A provider an account may bring its own key for (BILL-8). */
export type AiProvider = { id: string; label: string; key_url: string; key_hint: string; note: string; needs_base_url: boolean; blocked: string }
/** What one tiny call through the account's own key and writing model said. */
export type KeyTest = { ok: boolean; model: string; seconds: number; message: string }
/** One model the account's own key can use, from OpenRouter, priced per million tokens. */
export type OwnModel = { id: string; name: string; prompt_usd_per_mtok: number | null; completion_usd_per_mtok: number | null; blocked: string }
export type OwnModels = { models: OwnModel[]; default_extract: string; default_write: string }
/** Where this account's mail filter should forward security-code emails (IDEA-16).
 *  `address` is null until asked for, or when the service has no mailbox at all. */
export type CodeAddress = {
  address: string | null
  mailbox: boolean
  /** TEN-9: the address is on a code domain, so mail reaches JAP by itself and Gmail's
   *  confirmation for it arrives here instead of in a mailbox. */
  code_domain: boolean
  confirmation: { code: string | null; link: string | null; at: string } | null
}
/** What this account may use (S12). boards null: no limit. custom: the admin set one of them. */
export type Plan = { name: string; code: string; boards: number | null; applications_per_day: number; ai_usd: number; custom: boolean }

export type ProfileFields = {
  full_name: string | null
  email: string | null
  phone: string | null
  address: string | null
  links: Link[]
  target_roles: string[]
  must_have_skills: string[]
  nice_to_have_skills: string[]
  locations: string[]
  remote_regions: string[]
  remote_any: boolean
  match_rule: Condition[][]
  work_modes: WorkMode[]
  excluded_companies: string[]
  excluded_title_words: string[]
  tone_note: string | null
}

export type AiSource = 'own_key' | 'jap' | 'none'
export type Profile = ProfileFields & {
  apply_mode: 'review' | 'automatic'
  daily_run: boolean
  daily_run_at: string // HH:MM:SS in JAP_TZ
  daily_cap: number
  /** Automatic mode sends only at or above this % of my required skills (F6); 0 is off. */
  auto_apply_min_skills: number
  spend: Spend
  plan: Plan
  /** Whose money this account's AI runs on (launch decision D1): its own key, credit on
   *  JAP's key, or nothing yet. */
  ai_source: AiSource
  /** BILL-9: why AI on the account's own key has stopped, in the admin's words, or ''. */
  ai_stopped: string
  /** The admin lets this account use Automatic mode (launch decision D2). */
  automatic_allowed: boolean
  /** Consent (S14). Without submit_opt_in nothing is ever sent; auto_opt_in gates Automatic. */
  submit_opt_in: boolean
  auto_opt_in: boolean
  /** IDEA-17: sending paused for this account; applications wait instead of going out. */
  submit_paused: boolean
  /** The zone daily_run_at is read in (U22). null: the service's own, shown as a fallback. */
  tz: string | null
}

export type Resume = {
  id: string
  original_name: string
  mime: string
  uploaded_at: string
  is_active: boolean
  accepted_at: string | null
  status: 'parsing' | 'parsed' | 'failed'
  parse_error: string | null
  suggested_skills: string[]
  titles: string[]
  years_experience: number | null
  links_found: string[]
}

export type Ats = 'greenhouse' | 'lever' | 'ashby' | 'workable' | 'smartrecruiters' | 'recruitee'
export type Board = {
  id: string
  ats: Ats
  board_token: string
  display_name: string
  origin: string
  last_checked_at: string | null
  last_ok: boolean | null
  job_count: number | null
}
/** A company in Add a company's list (JOBS-10): from JAP's own shared list, never live. */
export type Suggestion = {
  ats: Ats
  board_token: string
  display_name: string
  job_count: number | null
  last_checked_at: string | null
  already_watched: boolean
}
export type Detected = {
  ats: Ats
  board_token: string
  display_name: string
  job_count: number
  already_watched: boolean
}

/** What stopping following a company does, counted in jobs as Jobs shows them. */
export type UnfollowEffect = { display_name: string; hidden: number; kept: number; unread: number }

export type RunCounts = {
  listed?: number
  merged?: number
  new_listings?: number
  possible_duplicates?: number
  boards?: number
  boards_failed?: number
  /** Companies whose jobs another user's search had just fetched, so this one reused them (T6). */
  boards_fresh?: number
  board_errors?: string[]
  fetched?: number
  new?: number
  changed?: number
  unchanged?: number
  reopened?: number
  closed?: number
  enrich_queued?: number
  apply_queued?: number
  ready_for_review?: number
  applied?: number
  failed?: number
  needs_input?: number
  draft_failed?: number
  spend_cap_reached?: boolean
  daily_cap_reached?: boolean
}
export type Run = {
  id: string
  trigger: 'resume_updated' | 'manual' | 'scheduled' | 'profile_saved'
  mode: 'find_only' | 'find_and_apply'
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  created_at: string
  started_at: string | null
  ended_at: string | null
  scope: { roles?: string[]; board_ids?: string[] }
  counts: RunCounts
  error: string | null
  extracting: number
}

export type RunState = { last: Run | null; active: Run | null; queued: Run | null }
export type RunRequest = { mode: 'find_only' | 'find_and_apply'; roles?: string[] }
export type Switches = {
  apply_mode?: Profile['apply_mode']
  daily_run?: boolean
  daily_run_at?: string
  /** An IANA name, or null to go back to the service's zone (U22). */
  tz?: string | null
  daily_cap?: number
  auto_apply_min_skills?: number
  spend_cap_usd?: number
  /** Consent (S14): JAP may apply in my name, and may do it without asking. */
  submit_opt_in?: boolean
  auto_opt_in?: boolean
  /** IDEA-17: stop this account's sending without turning the account off. */
  submit_paused?: boolean
}

export type Salary = { min: number | null; max: number | null; currency: string | null; period: string | null }
export type Extracted = {
  skills?: string[]
  seniority?: string
  work_mode?: string
  salary?: Salary
  visa_sponsorship?: string
  remote_regions?: string[]
  cover_letter_asked?: boolean
  direct: string[]
}
export type PostingRow = {
  id: string
  source: Ats
  company: string
  title: string
  locations: string[]
  posted_at: string | null
  state: 'open' | 'closed'
  extracted: boolean
  work_mode: string | null
  first_seen_at: string
}
export type PostingPage = { total: number; page: number; page_size: number; rows: PostingRow[] }
export type PostingDetail = PostingRow & {
  department: string | null
  employment_type: string | null
  requisition_id: string | null
  posting_url: string
  apply_url: string
  description_text: string
  fields: Extracted | null
  closed_at: string | null
}
export type Answer = { id: string; question: string; answer: string }

export type MatchPreview = { matching_count: number; by_condition: Record<Condition, number> }
export type ListingStatus =
  | 'not_applied'
  | 'ready_for_review'
  | 'applying'
  | 'applied'
  | 'needs_input'
  | 'failed'
  | 'manual_apply'
  | 'skipped'
  | 'closed'
export type ListingRow = {
  id: string
  title: string
  company: string
  locations: string[]
  work_mode: string | null
  status: ListingStatus
  last_posted_at: string | null
  found_at: string
  platforms: Ats[]
  postings: number
  role: string
  matched: Condition[]
  matched_role: string | null
  nice_skills: string[]
  skills_match: SkillsMatch
}
/** How a job fits my skills (F5). Shown on every job; it never hides one. */
export type SkillsMatch = {
  stated: boolean // false: the job states no skills, shown as Skills not stated
  required_hit: string[]
  required_missing: string[]
  required_total: number
  required_pct: number | null // null when unknown
  nice_hit: string[]
  nice_total: number
}
export type SortKey = 'title' | 'company' | 'location' | 'skills' | 'work_mode' | 'status' | 'posted'
export type ListingFilters = {
  q?: string
  status?: 'open' | 'active' | 'all' | ListingStatus
  role?: string
  location?: string
  matched?: Condition
  min_skills?: number
  work_mode?: WorkMode | 'unknown'
  posted_days?: number
  sort?: SortKey
  dir?: 'asc' | 'desc'
  page?: number
  page_size?: number
}
export type StatusCounts = { listings: number } & Record<Exclude<ListingStatus, 'closed'>, number>
export type ListingSummary = {
  totals: StatusCounts
  by_role: (StatusCounts & { role: string | null })[]
  locations: string[]
}
/** Role filter value for listings matched through Location only. */
export const OTHER_ROLE = '__other'
export type ListingPage = { total: number; page: number; page_size: number; rows: ListingRow[] }
export type AlsoOn = {
  posting_id: string
  source: Ats
  title: string
  company: string
  locations: string[]
  posting_url: string
  state: 'open' | 'closed'
  posted_at: string | null
}
export type FormField = {
  key: string
  label: string
  type: string
  required: boolean
  options: string[]
  max_chars: number | null
  filled_from: string
  value: string
}
export type Pending = { key: string; label: string; reason: string; options: string[]; blocked: boolean; draft_failed: boolean }
export type ApplicationStatus =
  | 'preparing'
  | 'ready_for_review'
  | 'applying'
  | 'applied'
  | 'needs_input'
  | 'failed'
  | 'cancelled'
export type Claim = { claim: string; found: boolean; evidence: string }
export type CoverLetter = {
  text: string
  words: number
  source: 'generated' | 'you'
  as_file: boolean
  has_pdf: boolean
  claims: Claim[]
}
export type Application = {
  id: string
  listing_id: string
  status: ApplicationStatus
  mode: 'review' | 'automatic'
  created_at: string
  updated_at: string
  resume: { id: string; original_name: string; uploaded_at: string } | null
  jd: { title: string; text: string; posting_url: string; source: string; captured_at: string | null } | null
  fields: FormField[]
  pending: Pending[]
  cover_letter_text: string | null
  cover_letter: CoverLetter | null
  error: string | null
  review_reason: string | null
  submitted_at: string | null
  email_sent_at: string | null
  has_screenshot: boolean
  has_trace: boolean
  submit_pressed: boolean
  /** The site is asking for the code it emailed and the form is open, waiting (IDEA-16). */
  code_wanted: boolean
}
export type ListingDetail = ListingRow & {
  skills: string[]
  seniority: string | null
  remote_regions: string[]
  primary: PostingDetail | null
  also_on: AlsoOn[]
  same_company: { id: string; title: string }[]
  application: Application | null
  attempts: number
  apply_blocked: string | null
  unfollowed?: boolean // I stopped following its company
}
export type DuplicateSide = { id: string; title: string; platforms: Ats[]; locations: string[] }
export type Duplicate = {
  id: string
  company: string
  a: DuplicateSide
  b: DuplicateSide
  title_similarity: number
  description_similarity: number
}

/** A listing JAP joined from more than one posting, for undoing a wrong join (AUTH-14). */
export type Joined = {
  listing_id: string
  company: string
  title: string
  postings: { posting_id: string; source: Ats; title: string; url: string }[]
}

export type FormCheck = {
  id: string
  ats: Ats
  ok: boolean
  fields: number
  required: number
  url: string | null
  error: string | null
  has_screenshot: boolean
  checked_at: string
}
export type Ops = {
  last_backup: { file: string; at: string; bytes: number } | null
  backups: number
  backup_today: boolean
  form_checks: FormCheck[]
}

export type Mode = 'member' | 'admin'

export type User = {
  id: string
  email: string
  is_admin: boolean
  /** AUTH-14: what this browser is doing now. 'admin' only for the admin, after Switch to admin. */
  mode: Mode
  two_step: boolean
  recovery_codes_left: number
  /** False until this account agrees to the notice as it stands (S14); the app asks first. */
  terms_accepted: boolean
  /** How this account can sign in (S16). Google cannot be disconnected with no password. */
  google_connected: boolean
  has_password: boolean
}
export type AuthState = {
  has_accounts: boolean
  sign_up_open: boolean // false while the admin has sign-up paused (S12)
  sign_up_by_invite: boolean // paused, but the admin invited someone: the form stays for them (D4)
  user: User | null
  two_step_pending: boolean
  turnstile_site_key: string // set: sign-up and forgot password show the "prove you're human" check
  terms_version: string // the notice the sign-up tick agrees to (S14)
  google: boolean // the server has a Google OAuth client, so the button is shown (S16)
}
// verify_email: a new account has no session yet; the page says Check your email (S10).
export type SignInResult = { signed_in: boolean; two_step: boolean; user: User | null; verify_email?: boolean }
export type TwoStepSetup = { secret: string; uri: string; qr_svg: string }

export const auth = {
  state: () => request<AuthState>('/api/auth/state'),
  signUp: (email: string, password: string, termsVersion: string, turnstile?: string | null) =>
    request<SignInResult>(
      '/api/auth/sign-up',
      json('POST', { email, password, turnstile: turnstile ?? null, accept_terms: true, terms_version: termsVersion }),
    ),
  acceptTerms: (termsVersion: string) => request<User>('/api/auth/terms', json('POST', { terms_version: termsVersion })),
  /**
   * Everything JAP holds about this account, as a zip (S15). Not through request(), which
   * parses JSON: this one is a file, saved straight to the browser's downloads.
   */
  exportMyData: async (): Promise<void> => {
    const resp = await fetch(`${API_URL}/api/account/export`, { credentials: 'include' })
    if (!resp.ok) {
      const body = await resp.json().catch(() => null)
      throw new ApiError(resp.status, body?.error?.code ?? 'error', body?.error?.message ?? `API answered ${resp.status}`)
    }
    const url = URL.createObjectURL(await resp.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = `jap-${new Date().toISOString().slice(0, 10)}.zip`
    link.click()
    URL.revokeObjectURL(url)
  },
  /** Where "Continue with Google" goes (S16). A whole-page navigation, not a fetch: the
   * browser has to follow the redirect to Google and come back with its own cookies. */
  googleStartUrl: `${API_URL}/api/auth/google/start`,
  googleDisconnect: () => request<User>('/api/auth/google/disconnect', json('POST', {})),
  /** Delete this account and everything private about it, at once and for good (S15). */
  deleteMyAccount: (password: string, confirmEmail: string, code: string) =>
    request<{ deleted: boolean }>('/api/account/delete', json('POST', { password, confirm_email: confirmEmail, code })),
  verify: (token: string) => request<SignInResult>('/api/auth/verify', json('POST', { token })),
  resendVerification: (email: string) => request<{ queued: boolean }>('/api/auth/verify/resend', json('POST', { email })),
  signIn: (email: string, password: string) => request<SignInResult>('/api/auth/sign-in', json('POST', { email, password })),
  code: (code: string) => request<SignInResult>('/api/auth/sign-in/code', json('POST', { code })),
  signOut: () => request<void>('/api/auth/sign-out', json('POST', {})),
  signOutEverywhere: () => request<void>('/api/auth/sign-out-everywhere', json('POST', {})),
  me: () => request<User>('/api/auth/me'),
  /** AUTH-14: switch this browser between looking for jobs and running the service. */
  setMode: (mode: Mode) => request<User>('/api/auth/mode', json('POST', { mode })),
  forgot: (email: string, turnstile?: string | null) =>
    request<{ queued: boolean }>('/api/auth/forgot', json('POST', { email, turnstile: turnstile ?? null })),
  reset: (token: string, password: string) => request<void>('/api/auth/reset', json('POST', { token, password })),
  changePassword: (current: string, next: string) =>
    request<void>('/api/auth/password', json('POST', { current_password: current, new_password: next })),
  twoStepStart: () => request<TwoStepSetup>('/api/auth/two-step/start', json('POST', {})),
  twoStepConfirm: (code: string) => request<{ recovery_codes: string[] }>('/api/auth/two-step/confirm', json('POST', { code })),
  twoStepOff: (password: string) => request<void>('/api/auth/two-step/off', json('POST', { password })),
  newRecoveryCodes: (password: string) =>
    request<{ recovery_codes: string[] }>('/api/auth/two-step/recovery-codes', json('POST', { password })),
}

// The admin's view of the service (S12). Nothing a user wrote is in it.
export type Account = {
  id: string
  email: string
  is_admin: boolean
  joined_at: string
  last_sign_in_at: string | null
  state: 'active' | 'unverified' | 'off'
  spend: Spend
  plan: Plan
  ai_source: AiSource // own key, credit on JAP's key, or neither (D1)
  may_automatic: boolean // the admin lets it use Automatic mode (D2)
}
/** The admin's numbers for one account; null puts that one back on the plan's. */
export type AccountLimits = { ai_usd: number | null; boards: number | null; applications_per_day: number | null }
/** One address on the invite list (D4); added_at null: added before the date was kept.
 *  warned_at: when the last reminder was emailed; lapses_at: when it then leaves the list, only
 *  while the admin's remind-and-lapse switch is on (AUTH-15). */
export type Invite = { email: string; added_at: string | null; warned_at: string | null; lapses_at: string | null }
/** AUTH-15: the admin's switch. On (and sign-up paused): remind after warn_days, lapse revoke_days after a reminder. */
export type InviteExpiry = { on: boolean; warn_days: number; revoke_days: number }
export type Accounts = {
  accounts: Account[]
  sign_up_paused: boolean
  invites: string[]
  invite_list: Invite[]
  invite_expiry: InviteExpiry
  spend_total: Spend
  spend_shared: Spend
}

export const admin = {
  accounts: (signal?: AbortSignal) => request<Accounts>('/api/admin/accounts', { signal }),
  turnOff: (id: string) => request<Accounts>(`/api/admin/accounts/${id}/off`, json('POST', {})),
  turnOn: (id: string) => request<Accounts>(`/api/admin/accounts/${id}/on`, json('POST', {})),
  setLimits: (id: string, limits: AccountLimits) => request<Accounts>(`/api/admin/accounts/${id}/limits`, json('PUT', limits)),
  pauseSignUp: (paused: boolean) => request<Accounts>('/api/admin/sign-up', json('PUT', { paused })),
  setAutomatic: (id: string, allowed: boolean) => request<Accounts>(`/api/admin/accounts/${id}/automatic`, json('PUT', { allowed })),
  invite: (email: string) => request<Accounts>('/api/admin/invites', json('POST', { email })),
  uninvite: (email: string) => request<Accounts>('/api/admin/invites/remove', json('POST', { email })),
  /** Email this invite one reminder now (AUTH-15). */
  remind: (email: string) => request<Accounts>('/api/admin/invites/remind', json('POST', { email })),
  setInviteExpiry: (rule: InviteExpiry) => request<Accounts>('/api/admin/invites/expiry', json('PUT', rule)),
  /** Delete an account and everything private about it, for good (S15). The admin's own can't be. */
  deleteAccount: (id: string) => request<{ deleted: boolean }>(`/api/admin/accounts/${id}`, { method: 'DELETE' }),
  aiRules: (signal?: AbortSignal) => request<AiRules>('/api/admin/ai-rules', { signal }),
  setAiRule: (rule: AiRuleIn) => request<AiRules>('/api/admin/ai-rules', json('PUT', rule)),
  removeAiRule: (id: string) => request<AiRules>(`/api/admin/ai-rules/${id}`, { method: 'DELETE' }),
  // The console's Duplicates page (AUTH-14): listings are shared, so joins are the admin's (S7).
  duplicates: () => request<Duplicate[]>('/api/admin/duplicates'),
  decide: (id: string, decision: 'merged' | 'kept_apart') =>
    request<void>(`/api/admin/duplicates/${id}`, json('POST', { decision })),
  joined: () => request<Joined[]>('/api/admin/duplicates/joined'),
  split: (postingId: string) =>
    request<{ listing_id: string }>(`/api/admin/duplicates/postings/${postingId}/split`, json('POST', {})),
}

/** The admin's allow and block rules for AI providers and models (BILL-9). account_id null is
 * everyone; model null is the whole provider. */
export type AiRuleIn = { account_id: string | null; provider: string; model: string | null; effect: 'allow' | 'block'; note: string }
export type AiRule = AiRuleIn & { id: string; email: string | null; provider_label: string; created_at: string }
export type AiRules = { rules: AiRule[]; providers: { id: string; label: string; on_here: boolean }[] }

/** Paid plans (IDEA-21). price_* are for display: what is charged is held by the provider. */
export type PlanOffer = {
  code: string
  name: string
  boards: number | null
  applications_per_day: number
  ai_usd: number
  price_inr: number
  price_usd: number
  current: boolean
}
/** granting: whether it is handing its plan over right now. A past_due one still does,
 *  until the period it paid for has run out and the few days after it. */
export type Subscription = {
  plan_code: string
  plan_name: string
  provider: string
  status: 'pending' | 'active' | 'past_due' | 'cancelled' | 'expired'
  current_period_end: string | null
  cancel_at_period_end: boolean
  granting: boolean
}
export type Billing = { selling: boolean; providers: string[]; plans: PlanOffer[]; subscription: Subscription | null }

export const billing = {
  get: (signal?: AbortSignal) => request<Billing>('/api/billing', { signal }),
  /** Gives back a page the provider hosts; the browser goes there to pay. */
  checkout: (plan_code: string, provider: string) => request<{ url: string }>('/api/billing/checkout', json('POST', { plan_code, provider })),
  cancel: () => request<Billing>('/api/billing/cancel', json('POST', {})),
}

export type RunBrief = { id: string; trigger: string; status: string; started_at: string; ended_at: string | null; error: string | null }
export type ErrorGroup = { event: string; count: number; last_at: string; last_message: string; application_id: string | null; request_id: string | null }
export type RouteStat = { method: string; route: string; count: number; errors: number; avg_ms: number; max_ms: number }
export type Status = {
  checked_at: string
  env: string
  daily: { on: boolean; at: string | null; last: RunBrief | null; missed: boolean }
  stuck_runs: RunBrief[]
  errors_24h: number
  error_groups: ErrorGroup[]
  slow_routes: RouteStat[]
  disk: { data_bytes: number; backups_bytes: number; free_bytes: number; total_bytes: number; used_pct: number }
  spend: Spend
  alerts: { key: string; sent_at: string; detail: string | null }[]
  /** PRIV-4: per AI provider, calls that passed the personal-data guard and calls it stopped, last 7 days. */
  guard_7d: { provider: string; label: string; passed: number; blocked: number }[]
}

/** How long applying takes, for the admin (IDEA-15). Per application is the total of its
 *  steps, which is how long one browser is held. */
export type StepTime = { step: string; n: number; median_ms: number; p90_ms: number; worst_ms: number }
/** What one job site did with what was sent to it (IDEA-17). Refusals and codes climbing
 *  is the sign the service is being read as a bot. */
export type SiteRow = { ats: string; submissions: number; confirmed: number; rejected: number; needs_code: number }
export type Capacity = {
  days: number
  applications: number
  steps: StepTime[]
  sites: SiteRow[]
  median_ms: number | null
  p90_ms: number | null
  worst_ms: number | null
  per_browser_hour: number | null
}

export type FunnelWeek = { week: string; found: number; matched: number; prepared: number; applied: number; failed: number }
export type Insights = {
  weeks: number
  funnel: FunnelWeek[]
  totals: FunnelWeek
  sources: { source: string; postings: number; matched: number; applied: number; failed: number; success_rate: number | null; top_failures: string[] }[]
  spend_this_month: { purpose: string; model: string; calls: number; cost_usd: number }[]
  months: { month: string; cost_usd: number; applied: number; per_application_usd: number | null }[]
}

export type TimelineItem = {
  at: string
  kind: 'step' | 'model' | 'status'
  event: string
  text: string
  level: string
  duration_ms: number | null
  cost_usd: number | null
}
export type Timeline = { application_id: string; status: string; items: TimelineItem[]; kept_days: number }

export const api = {
  health: (signal?: AbortSignal) => request<Health>('/api/health', { signal }),
  profile: () => request<Profile>('/api/profile'),
  saveProfile: (p: ProfileFields) =>
    request<Profile & { matching_count: number }>('/api/profile', json('PUT', p)),
  previewProfile: (p: ProfileFields, signal?: AbortSignal) =>
    request<MatchPreview>('/api/profile/preview', { ...json('POST', p), signal }),
  resumes: () => request<Resume[]>('/api/resumes'),
  uploadResume: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Resume>('/api/resumes', { method: 'POST', body: form })
  },
  acceptResume: (id: string, must: string[], nice: string[]) =>
    request<Resume>(
      `/api/resumes/${id}/accept`,
      json('POST', { must_have_skills: must, nice_to_have_skills: nice }),
    ),
  resumeFileUrl: (id: string) => `${API_URL}/api/resumes/${id}/file`,
  boards: () => request<Board[]>('/api/boards'),
  addBoard: (b: Pick<Board, 'ats' | 'board_token' | 'display_name'> & { job_count?: number | null }) =>
    request<Board>('/api/boards', json('POST', b)),
  detectBoard: (text: string) => request<Detected>('/api/boards/detect', json('POST', { text })),
  suggestBoards: (q: string, signal?: AbortSignal) =>
    request<Suggestion[]>(`/api/boards/suggest?q=${encodeURIComponent(q)}`, { signal }),
  lookupBoards: (text: string) => request<Detected[]>('/api/boards/lookup', json('POST', { text })),
  checkBoard: (b: Pick<Board, 'ats' | 'board_token'>) => request<Detected>('/api/boards/check', json('POST', b)),
  startRun: (body: RunRequest = { mode: 'find_only' }) => request<Run>('/api/runs', json('POST', body)),
  latestRun: () => request<Run | null>('/api/runs/latest'),
  runs: () => request<Run[]>('/api/runs'),
  runState: () => request<RunState>('/api/runs/state'),
  setSwitches: (s: Switches) => request<Profile>('/api/profile', json('PATCH', s)),
  postings: (params: { q?: string; state?: 'open' | 'closed' | 'all'; page?: number }) => {
    const query = new URLSearchParams()
    if (params.q) query.set('q', params.q)
    if (params.state) query.set('state', params.state)
    if (params.page) query.set('page', String(params.page))
    return request<PostingPage>(`/api/postings?${query}`)
  },
  posting: (id: string) => request<PostingDetail>(`/api/postings/${id}`),
  listings: (params: ListingFilters) => {
    const query = new URLSearchParams()
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') query.set(key, String(value))
    }
    return request<ListingPage>(`/api/listings?${query}`)
  },
  summary: () => request<ListingSummary>('/api/listings/summary'),
  listing: (id: string) => request<ListingDetail>(`/api/listings/${id}`),
  applyNow: (id: string) => request<{ listing_id: string; queued: boolean }>(`/api/listings/${id}/apply`, json('POST', {})),
  skip: (id: string) => request<ListingDetail>(`/api/listings/${id}/skip`, json('POST', {})),
  unskip: (id: string) => request<ListingDetail>(`/api/listings/${id}/unskip`, json('POST', {})),
  editAnswers: (appId: string, answers: Record<string, string>, coverLetter?: string) =>
    request<Application>(`/api/applications/${appId}`, json('PUT', { answers, cover_letter: coverLetter ?? null })),
  approve: (appId: string) => request<Application>(`/api/applications/${appId}/approve`, json('POST', {})),
  answer: (appId: string, answers: Record<string, string>, saveToBank: boolean) =>
    request<Application>(`/api/applications/${appId}/answer`, json('POST', { answers, save_to_bank: saveToBank })),
  retry: (appId: string, checked = false) =>
    request<{ listing_id: string; queued: boolean }>(`/api/applications/${appId}/retry`, json('POST', { checked })),
  fileUrl: (kind: 'screenshot' | 'trace' | 'cover_letter', appId: string) => `${API_URL}/api/files/${kind}/${appId}`,
  unfollowEffect: (id: string) => request<UnfollowEffect>(`/api/boards/${id}/unfollow`),
  removeBoard: (id: string) => request<void>(`/api/boards/${id}`, { method: 'DELETE' }),
  answers: () => request<Answer[]>('/api/answers'),
  addAnswer: (a: Omit<Answer, 'id'>) => request<Answer>('/api/answers', json('POST', a)),
  editAnswer: (a: Answer) =>
    request<Answer>(`/api/answers/${a.id}`, json('PUT', { question: a.question, answer: a.answer })),
  removeAnswer: (id: string) => request<void>(`/api/answers/${id}`, { method: 'DELETE' }),
  // The admin's System page (AUTH-13), under /api/admin since AUTH-14.
  ops: (signal?: AbortSignal) => request<Ops>('/api/admin/system', { signal }),
  backupNow: () => request<{ queued: boolean }>('/api/admin/system/backup', json('POST', {})),
  formCheckNow: () => request<{ queued: boolean }>('/api/admin/system/form-check', json('POST', {})),
  formCheckShotUrl: (id: string) => `${API_URL}/api/admin/system/form-check/${id}/screenshot`,
  status: (signal?: AbortSignal) => request<Status>('/api/admin/system/status', { signal }),
  healthCheckNow: () => request<{ queued: boolean }>('/api/admin/system/health-check', json('POST', {})),
  capacity: (days = 30, signal?: AbortSignal) => request<Capacity>(`/api/admin/system/capacity?days=${days}`, { signal }),
  securityCode: (appId: string, code: string) => request<Application>(`/api/applications/${appId}/security-code`, json('POST', { code })),
  codeAddress: () => request<CodeAddress>('/api/profile/code-address'),
  makeCodeAddress: () => request<CodeAddress>('/api/profile/code-address', json('POST', {})),
  clearForwardConfirmation: () =>
    request<CodeAddress>('/api/profile/code-address/confirmation', { method: 'DELETE' }),
  apiKey: () => request<ApiKey>('/api/profile/api-key'),
  saveApiKey: (api_key: string, provider = 'openrouter', base_url: string | null = null) =>
    request<ApiKey>('/api/profile/api-key', json('PUT', { api_key, provider, base_url })),
  aiProviders: () => request<AiProvider[]>('/api/profile/api-key/providers'),
  testApiKey: () => request<KeyTest>('/api/profile/api-key/test', json('POST', {})),
  clearApiKey: () => request<ApiKey>('/api/profile/api-key', { method: 'DELETE' }),
  ownModels: () => request<OwnModels>('/api/profile/api-key/models'),
  saveOwnModels: (model_extract: string | null, model_write: string | null) =>
    request<ApiKey>('/api/profile/api-key/models', json('PUT', { model_extract, model_write })),
  insights: (weeks = 8) => request<Insights>(`/api/insights?weeks=${weeks}`),
  timeline: (appId: string) => request<Timeline>(`/api/applications/${appId}/timeline`),
}

export const getHealth = api.health

// Tester feedback (Phase 8: FB-1 to FB-4). What is sent never includes what was typed
// anywhere else: the trace is screens, button labels and API routes only (src/trace.ts).
export type FeedbackKind = 'button' | 'moment' | 'checkin'
export type FeedbackIn = {
  kind: FeedbackKind
  prompt?: string
  skipped?: boolean
  tag?: 'bug' | 'idea' | 'praise' | null
  thumbs?: 'up' | 'down' | null
  score?: number | null
  message?: string
  page?: string
  trace?: TraceStep[]
}
/** The one pop-up due now (a moment or the check-in), or kind null. */
export type NextPrompt = { kind: 'moment' | 'checkin' | null; prompt: string; question: string }
export type FeedbackStatus = 'new' | 'read' | 'done'
export type FeedbackEntry = {
  id: string
  created_at: string
  user_id: string
  email: string
  kind: FeedbackKind
  prompt: string
  skipped: boolean
  tag: string | null
  thumbs: string | null
  score: number | null
  message: string
  page: string
  app_version: string
  trace: TraceStep[]
  errors: { at: string; level: string; event: string; rid: string }[]
  status: FeedbackStatus
}
export type WeekScore = { week: string; answers: number; average: number; nps: number }
export type FeedbackList = { entries: FeedbackEntry[]; new: number; weeks: WeekScore[] }
export type FeedbackFilter = { kind?: string; status?: string; user_id?: string; skipped?: boolean }

export const feedback = {
  send: (body: FeedbackIn) => request<{ ok: boolean }>('/api/feedback', json('POST', body)),
  next: () => request<NextPrompt>('/api/feedback/next'),
  all: (filter: FeedbackFilter, signal?: AbortSignal) => {
    const q = new URLSearchParams(Object.entries(filter).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)]))
    return request<FeedbackList>(`/api/admin/feedback?${q}`, { signal })
  },
  setStatus: (id: string, status: FeedbackStatus) => request<FeedbackEntry>(`/api/admin/feedback/${id}`, json('PUT', { status })),
}

/** The first-time setup card on Jobs (UI-2). Each step is read from the account's own
 *  data; show is false once setup is done or skipped, on every device. */
export type SetupStep = 'resume' | 'skills' | 'roles' | 'company' | 'search'
export type SetupState = { show: boolean; outcome: 'done' | 'skipped' | 'before' | null; steps: Record<SetupStep, boolean> }

export const setup = {
  get: (signal?: AbortSignal) => request<SetupState>('/api/setup', { signal }),
  end: (outcome: 'done' | 'skipped') => request<SetupState>('/api/setup', json('POST', { outcome })),
}
