# Ideas

The list of what would make public-jap better and is not being built yet. One serial order: an
`IDEA-N` is assigned when the idea is first recorded, never changes and is never reused, the
same way `JAP-N` works in [bugs.md](bugs.md). A defect goes in [bugs.md](bugs.md); something JAP does not do yet
goes here.

An idea lands here when Aditya says "move to idea" (or "move to ideas") about something raised
in a session. Being on this list is not agreement to build it: an idea becomes work only when
Aditya says so, and it is written into the PRD first.

Status is `Open`, `Agreed` (to build, not started), `Built (vX.Y.Z)` or `Dropped` with the
reason. "Phase" is the phase of the public-jap plan (single-user JAP to a public multi-user
service) the idea belongs to; Phase 1, each user's own data with open sign-up and per-user AI
limits, is built on the `tenancy` branch and is not listed.

| Id | Phase | Status | Idea |
| --- | --- | --- | --- |
| [IDEA-1](#idea-1--google-sign-in) | 2 | Built (v0.20.0) | Google sign-in |
| [IDEA-2](#idea-2--searches-side-by-side-one-per-user) | 2 | Built (v0.20.0) | Searches side by side, one per user |
| [IDEA-3](#idea-3--a-freshness-window-on-the-shared-board-fetch) | 2 | Built (v0.20.0) | A freshness window on the shared board fetch |
| [IDEA-4](#idea-4--the-daily-search-in-each-users-own-time-zone) | 2 | Built (v0.20.0) | The daily search in each user's own time zone |
| [IDEA-5](#idea-5--delete-my-account-and-export-my-data) | 2 | Built (v0.20.0) | Delete my account, and export my data |
| [IDEA-6](#idea-6--consent-before-jap-acts-for-a-user) | 2 | Built (v0.20.0) | Consent before JAP acts for a user |
| [IDEA-7](#idea-7--a-privacy-notice-at-sign-up) | 2 | Built (v0.20.0) | A privacy notice at sign-up |
| [IDEA-8](#idea-8--a-your-plan-line-in-settings) | 1 follow-up | Built (v0.19.0) | A "Your plan" line in Settings |
| [IDEA-9](#idea-9--invites) | 6 | Part built (v0.25.0) | Invites |
| [IDEA-10](#idea-10--an-always-on-server-instead-of-the-mac) | 3 | Built (v0.21.0) | An always-on server instead of the Mac |
| [IDEA-11](#idea-11--encrypted-off-site-backups) | 3 | Built (v0.24.0) | Encrypted off-site backups |
| [IDEA-12](#idea-12--no-adminer-and-no-user-content-for-the-admin-on-the-public-stack) | 3 | Built (v0.21.0) | No Adminer, and no user content for the admin, on the public stack |
| [IDEA-13](#idea-13--request-hardening) | 3 | Built (v0.21.0) | Request hardening |
| [IDEA-14](#idea-14--a-retention-period-for-traces-and-screenshots) | 3 | Built (v0.21.0) | A retention period for traces and screenshots |
| [IDEA-15](#idea-15--applications-side-by-side-across-worker-machines) | 4 | Built (v0.22.0) | Applications side by side across worker machines |
| [IDEA-16](#idea-16--a-security-code-address-for-each-user) | 4 | Built (v0.22.0) | A security-code address for each user |
| [IDEA-17](#idea-17--pacing-for-submissions-across-all-users) | 4 | Built (v0.22.0) | Pacing for submissions across all users |
| [IDEA-18](#idea-18--an-outbound-address-for-each-user) | 4 | Part built (v0.22.0) | An outbound address for each user |
| [IDEA-19](#idea-19--bring-your-own-openrouter-key) | 4 | Built (v0.22.0) | Bring your own OpenRouter key |
| [IDEA-20](#idea-20--a-decision-on-job-site-blocking-and-terms-of-use) | 4 | Decided for the launch (v0.25.0) | A decision on job-site blocking and terms of use |
| [IDEA-21](#idea-21--paid-plans) | 5 | Built (v0.23.0) | Paid plans |
| [IDEA-22](#idea-22--a-browser-extension-that-submits-from-the-users-own-machine) | 5 | Open | A browser extension that submits from the user's own machine |
| [IDEA-23](#idea-23--the-public-launch-review) | 6 | Part built (v0.24.0) | The public launch review |
| [IDEA-24](#idea-24--a-devin-cloud-blueprint-and-the-untested-setup-path) | - | Open | A Devin cloud blueprint, and the untested setup path |
| [IDEA-25](#idea-25--using-a-persons-own-ai-subscription) | 5 | Open | Using a person's own AI subscription |
| [IDEA-26](#idea-26--ai-credit-a-person-can-buy) | 6 | Open | AI credit a person can buy |

---

## IDEA-1 — Google sign-in

**Status:** Built (v0.20.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 2).

Sign in with Google next to email and password. OIDC authorization-code flow with PKCE over
`httpx`; a `user_identity (user_id, provider, subject)` table; `password_hash` becomes nullable.
A Google account is linked to an existing one only when Google reports the email as verified.

## IDEA-2 — Searches side by side, one per user

**Status:** Built (v0.20.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 2).

After Phase 1 searches still go through one queue for the whole service, so one user's search
waits behind everyone else's. `one_queued_run` and `start_run` become per user, and
`run-pipeline` gets a concurrency of 1 per `user_id` under a global ceiling.

## IDEA-3 — A freshness window on the shared board fetch

**Status:** Built (v0.20.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 2).

A board is fetched once however many users follow it. `fetch-board` is keyed per board with a
freshness window, so two users searching minutes apart share one fetch instead of making two.

## IDEA-4 — The daily search in each user's own time zone

**Status:** Built (v0.20.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 2).

`daily-schedule` runs per user at their morning, from `profile.tz`, not at one hour for all.

## IDEA-5 — Delete my account, and export my data

**Status:** Built (v0.20.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 2).

Delete-my-account removes every private row and file; export gives a zip of them.
`application_frozen` needs an erasure path of its own.

## IDEA-6 — Consent before JAP acts for a user

**Status:** Built (v0.20.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 2).

Acceptance of the terms and the privacy notice at sign-up, an explicit opt-in before public-jap
submits an application in a user's name, and a second one before automatic mode.

## IDEA-7 — A privacy notice at sign-up

**Status:** Built (v0.20.0), with the notice itself still a marked draft for Aditya to
write. Recorded 17 Nov 2026, from the Phase 1 session.

Once strangers sign up JAP holds their name, email, phone, resume and answers, and India's DPDP
Act and GDPR expect them to be told what is collected and why before they hand it over. A short
page saying what is stored, that it is used only to find jobs and apply for them, that text goes
to an AI provider with contact details removed, that JAP submits in their name, and how to get
the data deleted; plus an "I agree" tick on sign-up. The wording is a legal statement in
Aditya's name, so he reads it before it goes live. Nothing in Phase 1 shows such a page.

## IDEA-8 — A "Your plan" line in Settings

**Status:** Built (v0.19.0). Recorded 17 Nov 2026, from the Phase 1 session.

A user sees no plan anywhere, and the free limit is 1 company, so nearly every new user meets it
as an unexplained error. One line in Settings, "Free plan: 1 company, 20 applications a day, $2
of AI a month", and three fixes with it:

- show the company limit next to "Companies to follow" before it is hit;
- the error reads "You can follow 1 companies" when the limit is 1;
- the daily cap field accepts 50 and shows 50 while only 20 a day are sent: cap the field for
  non-admin users.

Files: `frontend/src/pages/SettingsPage.tsx`, `backend/api/boards.py`.

## IDEA-9 — Invites

**Status:** Open. Recorded 17 Nov 2026, from the Phase 1 session.

Sign-up by invitation only, to control exactly who gets in. Left out for now because the admin
can already pause sign-up and turn an account off; worth building if strangers start finding
the address.

**Part built in v0.25.0** (launch decision D4): an invite list in Settings > Accounts. While
sign-up is paused only a listed address can create an account, and the invite is used up. What
is not built: an emailed invite link, invites a user can hand on, or an expiry.

## IDEA-10 — An always-on server instead of the Mac

**Status:** Open; the host is recommended, not confirmed. Recorded 17 Nov 2026, from the
public-jap plan (Phase 3).

Live is served from a Mac through the Cloudflare Tunnel, so when the Mac sleeps the site is down
for everyone and nobody's daily search runs. One Linux VPS running `infra/compose.release.yaml`
behind Cloudflare; the same image run as `api` and as `worker` (serves `/api/inngest`, runs
Playwright) so workers can be added; Ollama in a CPU container with `nomic-embed-text`;
monitoring. The path to scale after that is configuration: managed Postgres, more workers, S3
for files, Inngest Cloud.

## IDEA-11 — Encrypted off-site backups

**Status:** Built (v0.24.0). Recorded 17 Nov 2026, from the
public-jap plan (Phase 3); the encryption half was deliberately left out of v0.21.0.

What was built: `JAP_BACKUP_AGE_RECIPIENT` takes an `age` public key, and `pg_dump` is piped
through `age` on its way to disk, so the first thing that reaches the disk is ciphertext and
the file is `jap-….sql.gz.age`. One setting covers all three copies at once — the daily dump,
the provider's disk snapshot that contains it, and whatever `backup-pull` leaves on the Mac.
The server is given the public key only, so it cannot read its own backups; `make restore`
takes `KEY=` for the private one. Settings > Status says whether encryption is really on,
because a recipient set with no `age` in the image would otherwise surface only as a failed
backup. Full-disk encryption was considered and **dropped**, with the reason written down in
README (Backups): the key must live on a machine that boots unattended, so it defends against
a stolen disk and little else.

`pg_dump` encrypted to object storage on a documented schedule, and full-disk encryption on the
server. Resume text and answers stay plaintext in the database because trigram matching needs
them.

What v0.21.0 actually does, which is not this: the hosting provider's own daily disk
backups, the existing `daily-backup` dump inside them, and `make backup-pull` to copy the
newest dump to the Mac. **The accepted risk** is that the first two live in the hosting
account and are encrypted with the provider's key, not ours, and `backup-pull` leaves a
plaintext dump on the Mac. Losing the hosting account loses the server and both copies that
sit with it, and that database holds other people's resumes and answers. `backup-pull` is
the only copy that survives it, so it has to actually be run.

What is left for this idea: encrypt the dump with a key Aditya holds before it goes anywhere
(`age` with a public key on the server and the private key off it is enough), put it
somewhere that is not the hosting account, and decide whether full-disk encryption is worth
it on a machine that must boot unattended — the key has to live on the box for that, so it
protects against a stolen disk and very little else.

## IDEA-12 — No Adminer, and no user content for the admin, on the public stack

**Status:** Open. Recorded 17 Nov 2026, from the public-jap plan (Phase 3).

Adminer is not part of the public stack, and the admin screens show counts and health only,
never a user's resume, answers or jobs.

## IDEA-13 — Request hardening

**Status:** Open. Recorded 17 Nov 2026, from the public-jap plan.

Unsafe methods require a matching `Origin` or `Sec-Fetch-Site`, and board detection, which
fetches an address a user typed, is checked for server-side request forgery.

## IDEA-14 — A retention period for traces and screenshots

**Status:** Open; 30 days is proposed, not agreed. Recorded 17 Nov 2026, from the public-jap
plan.

Traces and screenshots are deleted after a fixed period instead of being kept for ever.

## IDEA-15 — Applications side by side across worker machines

**Status:** Built (v0.22.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 4).

Applications go one at a time for the whole service. One browser per user, a maximum per worker
machine, several workers. Capacity is browsers times applications per browser-hour, and the time
one application takes is to be measured, not assumed: 2 minutes was a guess, under which 150
users sending 20 each need about 10 browsers for 10 hours.

One browser per account and `JAP_APPLY_BROWSERS` across the service, as two concurrency
limits on `apply-listing`. It shipped with IDEA-16, not after it: the single slot was what
had been keeping the shared mailbox safe, so raising it without per-account codes would
have let two people be handed each other's code. The time one application takes is now
measured rather than guessed (`make capacity`), which is what the browser count should be
sized from.

## IDEA-16 — A security-code address for each user

**Status:** Built (v0.22.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 4).

Greenhouse emails a code to the applicant, and `security_code.py` takes the newest such mail
after Submit, which with several users waiting can hand one user another's code. Each user gets
a private forwarding address and sets a mail filter once; a code is matched by the address it
was sent to and by arriving after that user's Submit. Typing the code in the UI stays as the
fallback. To test first: which header carries the recipient after a forward depends on the mail
provider; an inbound-email service that reports the recipient is the alternative.

All three routes, and a form takes whichever answers first: the account's own forwarding
address matched on the recipient, an inbound-email service posting to `/api/inbound/email`,
and the person typing the code in. The header question the entry raised was answered by
not choosing: every header a forward might keep is read. Worth knowing for later — before
this, a non-admin account could not finish a Greenhouse form that asked for a code at all,
which was a gap in applying and not only a risk of crossing codes.

On live the plus-address route never worked: the GoDaddy mailbox bounces
`jap-admin+<token>@`. v0.34.0 (TEN-9, decision 43) moves the addresses to a code domain whose
mail Cloudflare hands to a Worker that posts it to `/api/inbound/email`.

## IDEA-17 — Pacing for submissions across all users

**Status:** Built (v0.22.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 4).

On top of each user's daily cap and 30-second gap: a throttle per ATS, a global daily ceiling,
applications spread across the day, and a per-user kill switch next to the global
`JAP_SUBMIT_ENABLED`. CAPTCHA, security-code and failure rates per site are watched, since they
say when IDEA-18 is needed.

A gap per ATS, a ceiling for the whole service, and Pause sending per account, beside the
cap and 30-second gap each account already had. The service-wide pair read through
`jap_last_submit` and `jap_applied_today`, which return a number and never a row, so one
account still cannot see another's applications. Each site's answers — confirmed, refused,
asked for a code — are counted per ATS on Settings; those rates are the evidence IDEA-18
waits for. Spreading applications evenly across the day was *not* built: the ceiling and
the gaps do the same work more simply, and a schedule would fight the daily search.

## IDEA-18 — An outbound address for each user

**Status:** Part built (v0.22.0): the seam is in, the addresses are not. Recorded
17 Nov 2026, from the public-jap plan (Phase 4).

Every application leaves from the server's one IP, so many names from one address look like a
bot. Playwright can use a different proxy per browser, so each user can be given a stable
outbound address. It keeps automatic mode, costs money per user, and some sites block known
proxy ranges. Build the option in early so switching it on is a setting.

v0.22.0 did that last part and no more: `launch_args()` in `pipeline/apply/form.py` is the
one place either browser is started, and `JAP_APPLY_PROXY` is empty, so applications still
leave from the server. Turning it on for everyone is a setting; an address *per user* is
the work left, and it is deliberately not done yet because it costs money per account and
nothing yet says it is needed. What would say so is now being recorded: the refused and
asked-for-a-code rates per ATS (IDEA-17), on Settings.

## IDEA-19 — Bring your own OpenRouter key

**Status:** Built (v0.22.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 4).

A user's own key pays for their personal AI work instead of the free quota. A `user_secret`
table holding AES-GCM ciphertext under a master key from the environment (adds `cryptography`);
`llm_call.billed_to` already has `byok` in mind.

`user_secret` holds the key as AES-GCM ciphertext under `JAP_SECRET_KEY`, with the account
and kind bound in so a row moved to another account will not open. The part the entry did
not foresee: spend accounting had to change too. `billed_to='byok'` is left out of the
user's allowance, out of `jap_spend()` and so out of both the shared budget and the total,
because that money is not on JAP's OpenRouter bill.

## IDEA-20 — A decision on job-site blocking and terms of use

**Status:** Open; Aditya's call. Still open after v0.22.0, which built the rest of Phase 4
and the means to answer it. Recorded 17 Nov 2026, from the public-jap plan.

Server-side submission for many users risks being blocked and may breach the job sites' terms on
automated submission. Code reduces the first and does not settle the second. Whether the sites'
official submit APIs are open to anyone but the employer was not verified.

Read on 21 Nov 2026, and none of it is legal advice:

- **The submit APIs are not open.** Lever documents `POST /v0/postings/SITE/POSTING-ID`,
  and it takes the **employer's** API key. So there is no sanctioned path for a third
  party, and that half of the question is answered: no.
- **Whose terms they are.** Lever's and Ashby's terms of service are agreements with the
  **employer** who buys the product, not with the candidate; neither has a candidate-facing
  clause about applying automatically. Greenhouse's clause (z), "use automated means,
  including spiders, robots, crawlers", is in the **account holder** agreement on
  `my.greenhouse.io`. JAP applies on the public board with no account, and
  `job-boards.greenhouse.io/robots.txt` has its disallow lines commented out. The clause
  that would bite is (s), misrepresenting identity — which argues for JAP being open about
  being a tool acting for a named person, not for hiding it.
- **Ashby boards have bot detection** the employer can set from No Protection to Strict.
  It is a real mechanism and will refuse submissions that look automated, which is exactly
  what IDEA-17's per-site counters now watch.
- **The line the industry draws** is human-in-the-loop versus fully autonomous. That maps
  onto JAP's own Review and Automatic modes, so this is as much a product decision as a
  legal one — and both already sit behind their own opt-in (S14, v0.20.0), so no account
  applies automatically without having said so.

What is left to decide: whether Automatic mode is offered to the public at all, and what
the terms page says JAP does on someone's behalf. Nothing in the code is waiting on it.

**Decided for the launch** (26 Nov 2026, decision 28, v0.25.0): Review mode for everyone, and
Automatic only for accounts the admin allows one by one. Whether it opens to the public is
decided later from the per-site refusal rates.

## IDEA-21 — Paid plans

**Status:** Built (v0.23.0). Recorded 17 Nov 2026, from the public-jap plan (Phase 5).

Free is the only plan and `limits_for(user)` already returns its limits (AI quota, companies
followed, applications a day), so a paid plan is more rows behind that function plus a plan page
and payment. Today's amounts are caps on the operator's OpenRouter bill, not prices.

Built as Plus, behind `limits_for` exactly as described, sold through Razorpay with the
provider boundary written for a second seller (`backend/billing/`). Two things are **not**
done and are nobody's code: a merchant of record for outside India has not been chosen, and
nothing may be sold at all until the terms, privacy and refund pages exist and the seller's
tax position is settled. `JAP_BILLING_ENABLED=false` is what holds the line meanwhile.

## IDEA-22 — A browser extension that submits from the user's own machine

**Status:** Open; only if the blocking numbers call for it. Recorded 17 Nov 2026, from the
public-jap plan (Phase 5).

The form is filled and submitted in the user's own browser from their own IP, so it looks like
the person it is. Nothing happens while their laptop is closed, so automatic mode is lost.

## IDEA-23 — The public launch review

**Status:** Part built (v0.24.0). Recorded 17 Nov 2026, from the
public-jap plan (Phase 6).

Before announcing: a privacy policy and terms with a view on the DPDP Act and GDPR, a load test,
and a security review.

What was built:

- **The documents.** The one "terms and privacy notice" page is now a terms of service and a
  privacy notice, with what the GDPR's Article 13 asks for and the draft had none of: the
  controller, a contact, the lawful basis per purpose, retention periods, who the data reaches
  and on what transfer basis, automated decision-making, a minimum age, and where to complain.
  The draft banner is no longer a flag someone has to remember to turn off — it is computed
  from the four operator facts that cannot be guessed from the code, so filling those in is
  what makes it stop being a draft.
- **Every claim is a test.** `backend/tests/test_privacy_claims.py` holds each sentence the
  notice makes and the behaviour behind it, so editing one without the other fails. Claims that
  cannot be tested are listed with the reason.
- **The load test.** `make load-test` at 150 accounts. It found that the first thing to break
  is not the machine but `JAP_TOTAL_COST_CAP_USD`: $155 a month of free allowances against a
  $20 stop. The capacity table is in README (Before going public).
- **The security review.** `/api/health` now tells a stranger only whether it is up; the
  dependencies are pinned and hashed in `backend/requirements.lock` with `make lock` to repin;
  pip-audit, npm audit, gitleaks and Trivy run in CI, with Dependabot behind them; there is a
  `security.txt`, a breach runbook and a staged roll-out in README. The SSRF half of IDEA-13
  was checked and was already done in v0.21.0.

What is left, and is Aditya's rather than code: filling in `OPERATOR`, reading the wording as a
legal statement in his own name, raising `TERMS_VERSION` once with the final text, settling the
AI spend question the load test raised, settling IDEA-20, and the review by a trusted second
pair of eyes. The checklist is in README (Before going public).

## IDEA-24 — A Devin cloud blueprint, and the untested setup path

**Status:** Open. Recorded 17 Nov 2026, from the multiple-harness session.

A Devin cloud blueprint that runs `infra/scripts/agent-setup.sh`, so a cloud session starts with
the checks working. The apt path in that script, for a sandbox without Docker, has not run
anywhere; the Docker path and the `JAP_HOST_DATABASE_URL` path have.

## IDEA-25 — Using a person's own AI subscription

**Status:** Open. Recorded 26 Nov 2026, from the launch decisions (D1).

Some people pay for Claude, ChatGPT or a coding harness already, and would rather JAP's AI ran
on that than on an API key. Ruled out on the server for the launch: those subscriptions are for
the person's own use in the provider's apps, and their terms do not let a third-party service
sign in with them and run requests, so the person's account could be closed and JAP would be
the one breaking the terms.

What is known about doing it properly: the work would have to run where the person already
uses the subscription, on their own machine, which is the same shape as the browser extension
(IDEA-22). Still to decide: whether any provider offers a sanctioned way for an app to use a
person's subscription, and whether that is worth the work next to "paste an OpenRouter key".

## IDEA-26 — AI credit a person can buy

**Status:** Open. Recorded 26 Nov 2026, from the launch decisions (D1, D3).

Since v0.25.0 an account with no key of its own gets AI only when the admin grants credit by
hand. A credit pack (for example $5 of AI) bought through the same provider as Plus would make
that self-serve. Priced at about 1.3 to 1.5 times OpenRouter's cost, to cover fees and failed
calls. Needs Plus's prerequisites first (Razorpay live, a refund page, the tax position), and a
way to add bought credit to `limit_ai_usd` or beside it without the admin's grant being lost.
