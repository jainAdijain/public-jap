# Privacy and data

**Requirements:** PRIV-1 to PRIV-3, DATA-1 to DATA-4 ([requirements.md](../intent/requirements.md)). The tests that
prove each one are in [traceability.md](traceability.md); a rule here with no test is a gap
there.

Code: `backend/llm/redact.py`, `backend/llm/call.py`, `backend/observability/scrub.py`,
`backend/pipeline/erasure.py`, `backend/pipeline/retention.py`, `backend/api/account.py`,
`backend/pipeline/storage.py`. Long form: `README.md` (Your data, back or gone; Personal data
and models; Logs, Health and Insights).

## What JAP holds about a person

Name, contact details and links, address, resume versions, saved answers, job preferences,
companies followed, what each job is to them, searches, applications (with the frozen job
description, every answer sent, cover letter, screenshot, trace), AI spend, an optional
OpenRouter key (sealed), a subscription if they pay, and any feedback they chose to send
(Phase 8, [feedback.md](feedback.md)).

Before someone has an account, the admin's invite list (launch decision D4) holds only their
email address, with the date the admin added it, in one `app_setting` row. It leaves the list
when their account is made, when the admin removes it, or, if the admin turned that on, a few
days after a reminder email (AUTH-15). The list then also holds the date of the last reminder.
JAP emails an invited address only when the admin presses Send reminder or has turned on the
switch that reminds unused invites.

## What reaches a model

Everything goes through `llm.call()`, which redacts, guards, enforces the spend caps, logs an
`llm_call` row with its cost, and validates the reply against a Pydantic model.

- Names, emails, phones, addresses and profile links become `[NAME]`, `[EMAIL]` and the like;
  a guard refuses any request that still carries one. Cover letters sign off as `[NAME]` and
  the name is put back locally.
- Contact fields on forms are filled by code, never by a model.
- Shared job descriptions are redacted generically and use no user's details.
- `backend/llm/client.py` is the only file that talks to OpenRouter or any other AI provider;
  `backend/llm/providers.py` holds their addresses as data and makes no request
  (`test_isolation.py`).
- **Your own key, another provider** (BILL-8). Work on a person's own key goes to the provider
  they chose, under its own API terms, and the notice says so. The guarded body carries its
  destination, so the request the guard checked is the one that goes there, and every
  provider is proved to receive only redacted text. Which providers are offered follows the
  "no training" promise (decision 36).
- **The guard is on the record** (PRIV-4). `client.chat()` takes only a `GuardedBody`, which
  `llm.redact.guarded()` alone makes, after the guard has passed: a plain dict is refused at
  run time and by mypy. Every `llm_call` row says `guarded` (true only when the request passed
  the guard and was sent) and `redactions` (how many personal values were replaced). A row
  the guard stopped is `blocked` and not `guarded`. Rows before v0.27.0 read false and 0.
  System > Health (admin) shows, per provider over the last 7 days, how many calls passed the guard
  and how many it stopped, as counts only (`jap_guard_counts`, v0.30.0); a stop means
  redaction missed something and that request never left.
- Prompts are versioned files `backend/llm/prompts/<name>.v<N>.md`, each with a `max_tokens`
  cap in `llm/call.py`.

## What reaches the logs

One JSON line per event, scrubbed first: emails, phone numbers, keys, tokens,
`password=...` and security codes replaced; answers, resume text and cover letters never
written. Warnings, errors and apply steps go to `log_event` for 30 days; route timings to
`route_stat`. Sentry, when set, gets errors only, without bodies, cookies, headers or locals.
What someone writes as feedback is never logged: the `feedback.sent` line carries its kind
and nothing else (FB-4).

## Getting it back, and deleting it (S15)

Both in Settings > Account, and both work for an account that has **not** agreed to the
current notice.

- **Download my data**: a zip with one JSON file per private table, every file they point at,
  and a README. A test walks `PRIVATE_TABLES` so a new table cannot be missed. Security codes
  are left out.
- **Delete my account**: password, two-step code when on, and the address typed out. Every
  private row and file goes at once, no undo; a live Razorpay mandate is cancelled first. The
  erasure transaction is the one place an Applied application may be deleted (`SET LOCAL`
  flag, `0016_erasure`). A company nobody follows any more is switched off.
- **What outlives a deletion**, and the notice says so: `llm_call` rows (cost only, user
  nulled, `billed_to='deleted'`) and `log_event` lines (scrubbed, user nulled, gone after 30
  days).

## Retention

| What | Kept |
| --- | --- |
| Traces | `JAP_KEEP_TRACES_DAYS` (30) |
| Screenshots | `JAP_KEEP_SCREENSHOTS_DAYS` (180) |
| `log_event` rows | 30 days |
| Daily database dumps | 14 days on the server |
| Resumes, cover letters, applications | until the user deletes them or their account |
| Feedback, with its trace | until the account is deleted |

The sweep runs hourly in `health-watch` and removes files only, because an Applied
application is frozen.

## Files

Written under `data/users/<user id>/` (local `data/`, live `data-live/`), served only through
the row that owns them. Files from before tenancy keep their old paths.

## The notice

The tick at sign-up stores `TERMS_VERSION` (2026-11-22). Since v0.24.0 the page
(`frontend/src/pages/LegalPage.tsx`) is a terms of service and a privacy notice covering GDPR
Article 13 and the DPDP Act. It names every party data reaches, Razorpay included for those who
pay for Plus (sent only an account id), makes each claim a test
(`backend/tests/test_privacy_claims.py`), and shows a draft banner whenever any operator fact in
`frontend/src/legal.ts` is a placeholder. They are filled in: the controller is Aditya, in
Rajasthan, India, reached at privacy@tutorial.monster (also the `security.txt` contact), under
the law of India. The address is the state only until a full postal address goes in before Plus
is sold.
