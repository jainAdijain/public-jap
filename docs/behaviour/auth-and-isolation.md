# Accounts, sign-in and data isolation

**Requirements:** AUTH-1 to AUTH-11, TEN-1 to TEN-8, CONSENT-1 to CONSENT-3 ([requirements.md](../intent/requirements.md)). The tests that
prove each one are in [traceability.md](traceability.md); a rule here with no test is a gap
there.

The long-form version is `README.md` (Sign-in and accounts; What you agree to). Code:
`backend/auth/`, `backend/api/auth.py`, `backend/api/account.py`, `backend/database/tenant.py`,
migrations `0007_auth`, `0011_tenancy`, `0012_email_verify`, `0013_rls`, `0015_consent`,
`0017_user_identity`.

## Accounts

- **Anyone can sign up** from the sign-in screen. The first account on a fresh JAP is the
  **admin** and goes straight in; `JAP_ADMIN_EMAIL` restricts that first account to one
  address. Every later account confirms its address by an emailed single-use link (24 hours).
  The answer is the same whether or not the address already exists.
- **Paused, by invitation** (launch decision D4). While the admin has sign-up paused, only an
  address on the admin's invite list (Users > Invites) can create an account, by
  password or by Google; Google must say the address is verified before an invite counts. The
  invite leaves the list once its account exists. The sign-in screen says "New accounts are by
  invitation for now" and keeps the form while the list is not empty. Nothing is emailed: the
  admin tells the person. Inviting an address that already has an account is refused. A
  paused sign-up refuses an uninvited address with `sign_up_closed` and an invited one goes on
  to the emailed link, so trying addresses could tell an invited one from another; the tries
  limit and Turnstile bound that.
- **Sign-up is limited** per visitor address and per email (`JAP_AUTH_TRIES_PER_HOUR_IP`,
  `JAP_AUTH_TRIES_PER_HOUR_EMAIL`, 429 past them). Behind the tunnel
  `JAP_CLIENT_IP_HEADER=CF-Connecting-IP` is required, or every visitor shares one address.
  Turnstile is optional (`TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`).
- **Passwords**: at least 12 characters, salted scrypt; five wrong tries lock sign-in for 15
  minutes. Forgot password emails a 30-minute single-use link to `JAP_UI_URL`.
- **Google sign-in** (S16): OIDC with PKCE, shown only when the three `GOOGLE_*` settings are
  set. An existing account is joined only when Google says the address is verified.
- **Two-step sign-in**: TOTP with replay protection and 8 recovery codes.
- **Sessions**: HttpOnly host-only cookie, 7 days idle, 30 days at most;
  `JAP_COOKIE_SECURE=true` wherever JAP is on HTTPS (live).
- A new account starts empty; nothing of the admin's is copied to it.

## Consent (S14)

Three separate agreements, each stored with what was agreed:

| Agreement | Asked | Without it |
| --- | --- | --- |
| Terms and privacy notice | the tick at sign-up | every `/api` route but health, auth and account answers 403 `terms_not_accepted` |
| JAP may apply in my name | first Apply | nothing is prepared or sent |
| JAP may do that without asking | turning on Automatic mode | Automatic cannot be turned on |

`TERMS_VERSION` in `backend/auth/consent.py` is kept per account; raising it asks everyone
again, so raise it only when what the notice *says* changes. Taking back "may apply" takes
"without asking" with it, and Submit re-reads consent at the last moment.

## Route classes

Every router is registered in `backend/main.py` in exactly one class:

| Class | Dependency | Routers |
| --- | --- | --- |
| Open | none | `/api/health`, `/api/auth/*` |
| Open, own credential | shared secret / HMAC, 404 without it | `/api/inbound/email` (`JAP_INBOUND_SECRET`), `/api/webhooks/{provider}` (signature over the raw body) |
| Signed in | `current_user` | `account` (export, delete): works even without consent, so nobody is trapped |
| Signed in and agreed | `agreed_user` | `profile`, `resumes`, `boards`, `answers`, `runs`, `postings`, `listings`, `applications`, `insights`, `billing` |
| Admin | `admin_user` (404 for anyone else) | `ops`, `duplicates`, `admin`, `account.admin_router` |

`/api/inngest` is mounted only on the worker and answers only direct calls from inside Docker,
never a request with proxy headers. The open set is pinned by `tests/test_auth.py`; adding to
it is a decision, recorded in [decisions.md](../intent/decisions.md).

## How one user's data is kept from another's

Checked twice, on purpose:

1. **In the application.** Every route and background job works for one user. An id that
   belongs to someone else answers 404, the same as one that does not exist.
   `tests/test_tenancy.py` makes a second user try every route that takes an id.
2. **In Postgres.** The app connects as a role that owns nothing (`jap_app`); every
   transaction sets `app.user_id`; row-level security on every table in `PRIVATE_TABLES`
   returns only that user's rows. A query that forgot its filter returns nothing, not someone
   else's data. Only work on shared data (fetching, reading postings, dedup, admin screens,
   webhooks, migrations, make targets) runs as the system tenant.

Other parts of the same rule:

- **Shared facts, private lists.** A company two people follow is fetched once and each
  description read once; each user's own filter makes their own list from the companies they
  follow. Hiding, applying or unfollowing changes only your list. Merge and "Not the same job"
  change shared listings, so they are the admin's, in the admin console (AUTH-14).
- **Files** go under `data/users/<user id>/` and are served only through the row that owns
  them.
- **Cross-user aggregates** (pacing per job site, the service-wide daily ceiling) are read
  through SQL functions that return a number, never a row (`jap_last_submit`,
  `jap_applied_today`).
- **Security codes** are matched by the address they were sent to (`jap+<token>@...`, one per
  account), never by "the newest code in the mailbox".

## The admin

**One account, two modes (AUTH-14).** Every account has a role, `member` or `admin`
(`app_user.role`; the first account is the admin, AUTH-2). Every signed-in browser has a mode
(`auth_session.mode`) and starts in **member mode**, the job-seeking app at `/`, the admin's
included. The admin's sidebar alone has **Switch to admin**: one press, no code, and the
browser is in **admin mode** with the **admin console** at `/admin` (`POST /api/auth/mode`;
anyone else gets Not Found). The console has its own purple sidebar (Users, Invites, System,
AI rules, Duplicates, Feedback) and an amber bar saying admin mode is on, with **Back to job
seeking**. Member mode reaches only job-seeking routes (`member_user`); admin mode reaches only
`/api/admin/*` (`admin_user`), and every admin route lives there. A job-seeking route called in
admin mode is Not Found; an admin route called in member mode answers `admin_mode_off`, and
the console offers the switch again. Admin mode lapses back to member mode after
`JAP_ADMIN_IDLE_MINUTES` (30) without an admin request; each admin request moves that on. The
mode belongs to the browser's session, so opening the job-seeking app in another tab switches
the session back to member mode. `/api/auth/*`, `/api/account/*` (export and delete) and
`/api/health` answer in either mode. The admin's own job search is an ordinary member's in
member mode, except that its limits, Automatic mode, the mailbox read for codes and the seeded
follows are still the admin account's (decision 49).

The admin's **Users** page (AUTH-12, in the admin console, not a card in Settings) sees each account's address, when it joined and last signed in, its state and its AI
spend this month: **never anything a user wrote**. Its **Users** tab is a table, one row per
account (status, joined, last sign-in, plan, companies, applications a day, whose money its AI
runs on, Review only or may use Automatic), with a search by address, filters (active, email
not confirmed, turned off, not signed in for 7 days, never signed in, no AI yet, may use
Automatic), sorting by any column, count tiles and a CSV of the rows shown. Its **Invites** tab
holds the sign-up switch and the invite list, with the date each address was added and a
**Copy sign-up link** (`/?invite=<address>`, which opens the create form with that address
filled in; it admits nobody by itself). **Reminders and lapsing are the admin's** (AUTH-15):
**Send reminder** on a row emails that address one reminder now (its sign-up link) and records
the day; a failed send records nothing. The switch **Remind and lapse unused invites by
themselves** (`app_setting` `invite_expiry`) is off until the admin turns it on, with two
numbers, 7 and 3 to start (1 to 90). While it is on and sign-up is paused, the hourly
`invite-sweep` sends the same reminder to an invite unused that many days after it was added,
and takes an invite off the list the second number of days after a reminder (the admin's or
its own), as Revoke would; the reminder then names that day. The countdown starts only once a
reminder was sent, so nobody loses an invite untold; an invite from before dates were kept gets
the day of the first sweep; adding an address again starts over. With the switch off nothing is
sent or removed by itself. A row shows **Reminded** and the day, or **Reminded, lapses** and
the day while the switch is on. Outside the database (Inngest's steps, logs) an invite is a
hash of its address.
The page and every call behind it are Not Found to anyone but the admin. The admin can turn
an account off (signed out everywhere, work stops, data kept) or on, set one account's own
limits (including AI credit on JAP's key, launch decision D1), allow or stop Automatic mode
for it (D2), pause sign-up and keep the invite list (D4), and delete an account on request.
Each account's row says whose money its AI runs on: its own key, credit, or none yet. Each of
the two tabs opens with a line saying what it tells and what it is for.

The admin's **System** page (AUTH-13, in the admin console beside Users, not cards in Settings) is how JAP is running for everyone, in four tabs, each opening with a
line saying what it tells and what it is for: **Status** (app server, database, job search,
local AI, the last backup with Back up now, and the weekly form check with Check now),
**Health** (the Daily search, stuck searches, errors in the last 24 hours grouped, the slowest
pages, disk, the personal-data guard and the alerts sent, with Check now), **AI providers**
(the BILL-9 allow and block rules) and **Capacity** (how long each apply step takes and what
each job site did with what was sent). A tab is opened by `#system?tab=status|health|ai|capacity`.
It reads `/api/admin/system`, `/api/admin/system/status`, `/api/admin/system/capacity` (these
were `/api/ops` until AUTH-14) and `/api/admin/ai-rules`, which are Not Found to anyone but the
admin. **AI rules** in the console's sidebar opens the AI providers tab. The red dot that says
something needs the admin is on System in the console's sidebar.

The console's **Duplicates** page (AUTH-14) lists the possible duplicates JAP was not sure of,
with **Same job** and **Not the same**, and the newest 100 jobs joined from more than one
posting, each posting with **Not the same job**, which used to sit in a job's drawer for the
admin only (`/api/admin/duplicates`, `/joined`, `/postings/{id}/split`,
`/listings/{id}/merge`). Every decision there changes everyone's list. Settings now holds
only an account's own settings, the admin's included. Backups, form
tests, capacity and duplicates are admin-only. The admin's own account cannot be deleted. On
live there is no Adminer; looking at the database means SSH to the server.

Machine-side tools: `make set-password EMAIL=...`, `make two-step-off EMAIL=...`,
`make sign-out-all EMAIL=...`.
