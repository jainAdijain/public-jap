# JAP: Job Application Pipeline

**Version 0.37.0 (a front door), 14 Dec 2026.**

JAP watches the public job boards of the companies you pick (Greenhouse, Lever, Ashby, Workable, SmartRecruiters and Recruitee),
lists the jobs that match your profile, and prepares or submits applications for you to review.
Anyone can create an account, and each account has its own private workspace: profile,
resume, companies, answers, searches and applications (see
[Sign-in and accounts](#sign-in-and-accounts)).
The [JAP PRD](https://claude.ai/artifact/WL9RYjsPDCTmknMLRqzKRj) is the single source of truth;
the [build plan](https://claude.ai/artifact/1TrqC2jt8SuPVbULa8i6eU) and the
[engineering design doc](https://claude.ai/artifact/XsWXaEvBdEsFf97GguqtAy) follow it.

**[`docs/`](docs/README.md) is the project's documentation for people and coding agents
alike**: the goal, the current state, the architecture, how each part behaves, operations,
the decisions taken and the [launch plan](docs/intent/launch-plan.md). It is kept in step with the
code in every pull request. This README is the long-form guide to every screen, setting and
`make` target.

## What runs

| Service | URL (127.0.0.1 only) | What it is |
| --- | --- | --- |
| ui | http://localhost:5173 | React + Vite UI: Jobs, Profile, Job preferences and Settings |
| app | http://localhost:8001 | FastAPI JSON API (`/api/health`), the half a browser talks to |
| worker | not published | The same image, running the Inngest functions and the Playwright browser (`/api/inngest`) |
| inngest | http://localhost:8290 | Inngest dev server, runs every pipeline step |
| db | localhost:5432 | Postgres 16 with pgvector, pg_trgm, pgcrypto |
| adminer | http://localhost:8080 | Database browser (server `db`, user/password/db `jap`) |

`app` and `worker` are one image started twice, `JAP_ROLE` apart. The API process does not
mount `/api/inngest` at all, so the endpoint that runs JAP's functions is not even present in
the process reachable from a browser; the worker, which does mount it, is published nowhere.
It also means the browser and the heavy work (Chromium, resume parsing) cannot starve each
other, and that live can add workers later by raising a replica count.

Each host port can be changed in `.env` (`JAP_UI_PORT`, `JAP_API_PORT`, `JAP_INNGEST_PORT`,
`JAP_DB_PORT`, `JAP_ADMINER_PORT`). The API and Inngest use 8001 and 8290 so they don't clash with
other projects on 8000 and 8288-8289 (an Inngest dev server publishes both). Inside Docker the services keep their usual ports.

Ollama is **not** in Docker locally. It runs natively on the Mac so it can use the GPU, and
the app reaches it at `http://host.docker.internal:11434`. On the server, which has no GPU
to use, it is a container in the stack at `http://ollama:11434`.

## The screens

The UI follows the [redesign mockup v0.5](https://claude.ai/artifact/5V2SRvBgWZu5stN5KY4H7L)
(PRD 1.5, U1 to U20): a sidebar with five sections (six for the admin) and Send feedback, which becomes a top bar on a phone.
The browser tab says **JAP** with a paper-plane icon; signed in, it names the screen and
puts the count of jobs that need you in front, `(3) Jobs · JAP`, so a tab in the
background shows when something is waiting. A link to the site previews with the name and a
picture ([the-site.md](docs/behaviour/the-site.md)).

- **Jobs**: for a new account, a **Set up your job search** card first: upload a resume,
  check its skills, add job titles and locations, follow a company, then save and wait for
  the first search. Each step opens the right screen with its section lit up and a **Back to
  setup** bar, ticks itself off from what you have done, and the card goes away for good once
  it is all done or you press Skip setup (× hides it until you next sign in)
  ([the-site.md](docs/behaviour/the-site.md)). Then the last search line, **Find new jobs**, a status strip (All open, New, Needs you,
  Ready to send, Sent, Failed), a toolbar with search and filters, and the jobs table. Tick
  rows to **Apply** or **Hide** several at once; click a row to open the job panel, whose
  actions and content follow the job's status. `/` jumps to the search box (its tooltip says so).
- **Profile**: what is sent to employers. Resume and its versions, contact details and links,
  Saved answers, and the cover letter style. Each link starts with the logo of the site its
  address is on (LinkedIn, GitHub, X and 16 more) or a globe; only links to other sites, such as
  a portfolio, need a name.
- **Job preferences**: what decides which jobs show. Job titles, locations, companies to
  follow, jobs to hide, and Matching; and your required and nice-to-have skills, which never
  hide a job but give each one a skills match.
- **Insights**: jobs found and sent per week, results by job site, and AI spend (PRD 1.19).
- **Settings**: Appearance (Light, Dark or System, kept on this device; System follows the
  computer or phone, UI-4), applying (JAP prepares, I send; or JAP applies for me, with a daily limit
  and a required-skills bar) and what you have agreed JAP may do in your name, the daily
  search and the time zone it runs in, Search history, AI usage, Your plan, Account
  (password, two-step sign-in, Google, the privacy notice, Download my data, Delete my
  account), System status (backup and form check) and Health (Daily search, stuck
  searches, errors, slow pages, disk, alerts sent).
- **Send feedback**, after the screens in the sidebar, for everyone: a few words and an
  optional tag, sent with the screen, the version and the last few presses (FB-1). Short
  questions also appear in a small card at the bottom left at good moments: once after a
  first company followed (or, for someone who took the setup walkthrough, once it is done), a first AI draft and a first application sent, and the "would you
  recommend JAP?" check-in from an account's first week, weekly for a month and monthly
  after. Never while something is open or being typed, at most one a day, and closing one
  counts as an answer ([feedback.md](docs/behaviour/feedback.md)).
- **Feedback** (the admin only): every entry from the button and the questions, newest first,
  with who sent it, the screen, the version, what they did just before and the request ids
  of their recent errors (find them in Logs); mark each read or done; the check-in's weekly
  average and recommend score. No email is sent for an entry.

Older names in this README map to the screen as follows: Not applied is **New**, Needs input
is **Needs you**, Ready for review is **Ready to send**, Approve and submit is **Send
application**, Applied is **Sent**, Skip is **Hide**, Retry is **Try again**, the answer bank
is **Saved answers**, a run is a **search**, the spend cap is the **AI limit**, My profile is
split into Profile and Job preferences, the Runs card is in Settings, and the Status card is on
the admin's System page.

## First run (macOS)

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [Ollama](https://ollama.com/download).
2. Pull the embedder: `ollama pull nomic-embed-text`
3. `make start` creates `.env` from `.env.example` the first time. Put your OpenRouter key and
   email sender in `.env` (it is gitignored; never commit it). See [Sending email](#sending-email).
4. Open http://localhost:5173 and create your account. The first account is the admin
   (see [Sign-in and accounts](#sign-in-and-accounts)). System > Status should show
   API, Database, Inngest and Ollama as OK.

## Sign-in and accounts

**The front door (UI-5)** lives at `/welcome`, the same address for everyone. Someone new who
opens the site's address signed out is sent there first: what JAP does in five plain lines, a preview of the Jobs screen with made-up jobs, and
**Request an invite**, which opens an email to `jap-admin@tutorial.monster` (live is
invite-only; add the address on the admin's Invites tab). **Sign in** at its top goes to
`/sign-in`. Anyone, signed in or not, can open it at `/welcome`, where a signed-in visitor's
top button says **Open JAP**. Only strangers are sent there from `/`: a browser that has signed in before, the admin's invite
link (`/?invite=`), an emailed link, a `#screen` or a fresh install with no accounts goes
straight to Sign in. The page is light whatever Appearance says ([the-site.md](docs/behaviour/the-site.md)).

Every page and every `/api` route is behind sign-in (PRD 1.18, S1 to S9); only `/api/health`
and `/api/auth/*` answer without a session.

**Each account has its own data (PRD 1.18 step 2: S7, S10, S12, S13).** Facts about jobs
are shared and everything about a person is private.

| Shared, fetched and read once | Private, one per account |
| --- | --- |
| companies and their boards, postings, listings (the facts: title, locations, skills, work mode), duplicates | profile and job preferences, resumes, answer bank, which companies you follow (`board_follow`), what each job is to you (`user_listing`: matched, skills match, status), searches, applications and their files, AI spend |

So when two people follow the same company it is fetched once and each description is read
by the AI once; each person's own filter then makes their own list, from the companies they
follow only. Hiding a job, applying to it or unfollowing its company changes your list and
nobody else's.

The check is made twice. Every route and every background job works for one user, and an id
that belongs to someone else answers Not Found, the same as an id that does not exist. Then
Postgres repeats it: the app runs as a role that owns nothing (`jap_app`), every transaction
names its user (`app.user_id`), and row-level security on every private table returns only
that user's rows, so a query that forgot its filter returns nothing rather than someone
else's data. Only work on shared data (fetching, reading postings, dedup, the admin's
screens) runs as the service (`backend/database/tenant.py`, migration `0013_rls`).

- **Creating an account.** Anyone can, from the sign-in screen. The first account on a fresh
  JAP is the admin and goes straight in; set `JAP_ADMIN_EMAIL` in `.env` to allow only your
  address for it. Every account after that gets an emailed link (single use, 24 hours) and
  sees Check your email, with Send again, until it is opened. The answer is the same whether
  or not the address already has an account. A new account starts empty: the admin's
  companies are not copied to it.
- **Limits on sign-up.** Sign-up, forgot password and Send again are limited per visitor
  address and per email (`JAP_AUTH_TRIES_PER_HOUR_IP`, `JAP_AUTH_TRIES_PER_HOUR_EMAIL`); past
  the limit the answer is 429. Behind the Cloudflare Tunnel set
  `JAP_CLIENT_IP_HEADER=CF-Connecting-IP`, or every visitor shares the tunnel's address. Set
  `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET_KEY` to add Cloudflare's "prove you're human"
  check to sign-up and forgot password.
- **The admin console** (AUTH-14). The admin signs in like everyone else and lands on Jobs,
  in member mode, looking for jobs like any account. **Switch to admin**, at the end of the
  sidebar and only on the admin's, opens the console at `/admin` in one press: its own purple
  sidebar (Users, Invites, System, AI rules, Duplicates, Feedback) and an amber bar with
  **Back to job seeking**. In admin mode the job-seeking pages are closed and in member mode
  the admin pages are; admin mode ends by itself after `JAP_ADMIN_IDLE_MINUTES` (30) idle.
  The console's **Duplicates** page settles the pairs JAP was not sure of and undoes a wrong
  join (**Not the same job**, which used to be in a job's drawer).
- **The admin** (the **Users** page in the admin console, only for the admin) sees each account's
  address, when it joined and last signed in, its state and its AI spend this month, never
  anything a user wrote. The **Users** tab is a table with search, filters (for example "Not
  signed in for 7 days" or "No AI yet"), sorting by any column, count tiles and **Download
  CSV**; each row has **Limits** (companies, applications a day, AI credit), **Allow
  auto** or **Stop auto** (Automatic mode), **Turn off** or **Turn on**, and **Delete**. The
  **Invites** tab has the sign-up switch, the invite list with the date each address was added,
  **Copy sign-up link**, **Send reminder** (one email now with the sign-up link) and **Revoke**.
  The switch **Remind and lapse unused invites by themselves**, off until you turn it on, has
  JAP email an invite unused after 7 days one reminder and take it off the list 3 days after a
  reminder (both numbers editable there), only while sign-up is paused; its row then shows
  **Reminded, lapses** and the day (AUTH-15, the hourly `invite-sweep`). The admin can
  turn an account off (it is signed out everywhere and its searches and applications stop;
  its data is kept) or on again, pause sign-up, invite named addresses while it is paused
  (**Invite**: only those can create an account, and each invite is used up once it is),
  allow or stop **Automatic mode** for one account (off for everyone else), and see whose
  money each account's AI runs on: its own key, credit, or none yet. System > AI providers
  allows or blocks a provider or one of its models, for one account or everyone, with a note
  the account is shown (BILL-9). The **System** page (AUTH-13), in the console beside Users,
  holds Status, Health, AI providers and Capacity, each tab with a line saying what it tells;
  it, backups, form tests and deciding duplicates are the admin's too; to anyone else those routes are Not Found.
- **The free plan** is what every account but the admin's gets: 1 company to follow
  (`JAP_FREE_BOARDS`), 1 application a day (`JAP_FREE_DAILY_APPLICATIONS`) and **no AI on
  JAP's key** (`JAP_MONTHLY_COST_CAP_USD`, 0). An account's AI comes from its own OpenRouter
  key (Settings > Your plan), or from credit the admin grants that one account (Settings >
  Accounts > Limits, "AI credit a month"; an application costs about 2 to 3 cents of AI, so
  $1 covers about one a day). With neither, JAP still finds and matches jobs, but cannot
  read a resume or write answers and letters, and Jobs and Settings say so. Settings shows
  the plan as **Your plan**, and Job preferences says how many companies the plan follows.
  The admin can give any one account its own numbers (an empty box is the plan's number) and
  is not held to the plan themselves; their own AI is bounded by `JAP_TOTAL_COST_CAP_USD`. A
  user can lower their own AI limit and daily cap, never raise them.
- **Plus, the paid plan** (`JAP_PLUS_*`) is the companies and applications, larger: 10
  companies and 10 applications a day. It carries no AI on JAP's key either. It stays off
  (`JAP_BILLING_ENABLED=false`) until real users have tried JAP. Settings shows it
  under **Your plan** with an Upgrade button, which goes to a page the payment provider
  hosts: no card detail is typed into JAP and no payment script runs on its pages. The
  provider tells JAP what came of it by posting to `/api/webhooks/<provider>`, which trusts
  a signature over the raw body and nothing else. `JAP_BILLING_ENABLED=false`, the default,
  means nothing is for sale and the Upgrade button is not there at all.
- **When a payment fails** nobody is cut off that day. The plan is kept until the period
  already paid for ends, and `JAP_BILLING_GRACE_DAYS` after it, because the provider is
  still retrying and on Indian rails a recurring charge needs a day's notice to the payer
  before it is even attempted. Cancelling works the same way: it stops the renewal, and the
  plan runs to the end of what was paid for. Deleting an account cancels the mandate first,
  so nothing goes on charging someone who no longer has an account.
- **AI limits.** An account's allowance pays for work done for it: parsing its resume,
  drafting answers, writing cover letters. Reading shared job descriptions is billed to the
  service instead (`JAP_SYSTEM_COST_CAP_USD`), which users never see, and everything together
  stops at `JAP_TOTAL_COST_CAP_USD`. One person reaching their allowance stops only them. A
  description is read only when its title is in a target role of someone who follows that
  company.
- **Files** (resumes, cover letters, screenshots, traces) are written under
  `data/users/<user id>/` and served only through the row that owns them. Files from before
  this keep their old paths and are served the same way.
- **Data from before.** Everything that existed when this was applied belongs to the admin
  (migration `0011_tenancy`).
- **Passwords** are at least 12 characters and stored as salted scrypt hashes. Five wrong
  tries lock that account's sign-in for 15 minutes.
- **Forgot password** emails a single-use link, good for 30 minutes, from the mailbox in
  `.env` to the account's address. It links to `JAP_UI_URL`, so set that to the address
  you open JAP at. Without a mailbox, use `make set-password EMAIL=...`.
- **Sign in with Google** (PRD S16), beside the password, when `GOOGLE_CLIENT_ID`,
  `GOOGLE_CLIENT_SECRET` and `GOOGLE_REDIRECT_URL` are set; all three empty and the button
  is not shown and the routes answer Not Found, so a fresh clone needs nothing from Google.
  OpenID Connect with PKCE: JAP fetches the token itself over TLS and checks its issuer,
  audience, expiry and nonce. An address that already has an account is joined up **only
  when Google says it is verified** — otherwise sign in with the password and connect from
  Settings > Account, because anyone can make a Google account carrying an address they do
  not own. An account created through Google has no password and still has to agree to the
  notice before it can do anything. Disconnecting is refused while Google is the only way
  in; set a password first.
- **Two-step sign-in** (Settings > Account): scan the QR code with an authenticator app,
  enter one code, and save the 8 recovery codes. Lost both? `make two-step-off EMAIL=...`.
- **Sessions** live in an HttpOnly cookie tied to the hostname. They end after 7 days unused or
  30 days after sign-in. Set `JAP_COOKIE_SECURE=true` wherever JAP is served over HTTPS.
- **Internal endpoints.** `/api/inngest` answers only direct calls from inside Docker, never
  a request carrying proxy headers (`X-Forwarded-For`, `Forwarded`, `Cf-Connecting-Ip`), and
  a write that comes from another site's page is refused.

## What you agree to

JAP holds a person's name, address, phone, resume and the answers they give to employers,
sends job and resume text to a model with the contact details taken out, and presses Submit
on a form in their name. Each of those is said plainly and agreed to before it happens
(PRD S14). Three separate agreements, because they are three different things:

| What | Asked where | Without it |
| --- | --- | --- |
| The terms and the privacy notice | The tick on sign-up | No `/api` route but health and `/api/auth/*` answers: the app shows the agreement screen and nothing else |
| JAP may apply in my name | The first time you press Apply | Nothing is prepared and nothing is sent; Apply says so and a run picks nothing |
| JAP may do that without asking first | Turning on "JAP applies for me" in Settings | Automatic mode cannot be turned on |

- **The notice** is readable before you create an account (from the tick), from the
  agreement screen and from Settings > Account at any time. It says what JAP stores, what it
  is used for, what goes to an AI model, what applying in your name means, and who can see
  it. The wording is a draft and says so at the top.
- **The version is kept, not just the date.** `TERMS_VERSION` in `backend/auth/consent.py`
  is the date the notice last changed, and an account is agreed only while its stored
  version matches. Raising it asks everyone again, so it changes when what the notice *says*
  changes, not when its wording is tidied. Accounts that existed before the notice are
  asked once on their next visit: the migration backfills nothing, because a consent written
  by a migration is one nobody gave.
- **Taking it back.** Settings > Applying shows what you have agreed to, with Take that
  back. Taking back "JAP may apply for me" takes "without asking" with it and puts the
  account back in Review mode: the narrower permission cannot outlive the wider one. Nothing
  further is sent after that, including an application already approved and waiting — Submit
  reads the opt-in again at the last moment, and fails the attempt rather than sending it.
  Applications already sent cannot be unsent.

## Your data, back or gone

Both are in **Settings > Account** (PRD S15), and both work even for an account that has
*not* agreed to the current notice — otherwise refusing it would leave a person with no way
out, and the agreement screen offers them too.

- **Download my data** is a zip: `profile.json`, `resumes.json`, `answers.json`,
  `applications.json`, `searches.json`, `companies-followed.json`, `jobs.json`,
  `ai-spend.json`, every file those rows point at under `files/`, and a `README.txt` saying
  what each one is. One file per private table, so a table added later cannot be left out
  of it (a test walks `tenant.PRIVATE_TABLES` and fails otherwise). Jobs, companies and
  postings are shared facts about the job market, so only your side of them is in it.
- **Delete my account** asks for your password, your two-step code when that is on, and
  your own address typed out. Then it is gone at once: every private row, the files with
  it, no grace period and no undo. The address can sign up again afterwards and starts
  empty. The admin's account cannot be deleted, and the admin can delete anyone else's for
  a user who asks by email.
- Deleting an Applied application is normally refused outright (A2). Erasure is the single
  exception, through a flag set with `SET LOCAL` inside that one transaction (migration
  `0016_erasure`); every other statement still meets the rule.
- Two things outlive a deletion, and the notice says so: `llm_call` rows keep what each AI
  call cost with the `user_id` nulled and `billed_to` set to `deleted` (no name, no text —
  it is what the OpenRouter bill is counted from), and `log_event` lines keep the service's
  own record, also with the user nulled, already scrubbed and already deleted after 30 days.
- A company nobody follows once you are gone is switched off and its postings closed, the
  same as unfollowing it by hand.

## Personal data and models

No name, email, phone, address or profile link is sent to any model. `backend/llm/redact.py`
swaps them for placeholders such as `[NAME]`, a guard blocks any request that still contains
one, and `backend/llm/client.py` is the only code that talks to OpenRouter (a test enforces
it). Each call is logged in `llm_call` with its cost and whose allowance paid; model steps
stop once this month's spend reaches that limit (AI limits, above). Reading a shared job
posting uses no user's details at all: its text is redacted generically.

## Fetching jobs

Add companies under **Companies to follow** in Job preferences by typing the company's name and
picking it from the list (or pasting its board URL), then press **Find new jobs** on Jobs. Every
account can follow a company on any of the six job sites JAP reads; there is nothing to switch on
per site.

From two letters typed, the box suggests companies JAP already knows, each with its job site and
its open jobs at the last read; pick one and JAP checks that board once and follows it. A company
that is not on the list yet: choose **Look for "…" on all job sites** (or press Enter). JAP asks
all six sites at once, with a few spellings of the name, and lists every board that answers, so
a name on two sites shows both and you pick. The list is JAP's own, because no job site publishes
the companies it hosts: the starter list (`seed/directory.txt`, checked with `make directory`,
which takes about a second a name and can be run again to refresh the job counts), plus any
company two or more accounts follow. A company only one person follows is not suggested to
anyone else, and a suggestion never says who follows a company.

The six sites, and the link each takes:

| Site | Paste a link like | Read from |
| --- | --- | --- |
| Greenhouse | `boards.greenhouse.io/<board>` or `job-boards.greenhouse.io/<board>` | `boards-api.greenhouse.io` |
| Lever | `jobs.lever.co/<board>` | `api.lever.co` |
| Ashby | `jobs.ashbyhq.com/<board>` | `api.ashbyhq.com` (with salary) |
| Workable | `apply.workable.com/<board>` | the public jobs widget at `apply.workable.com` |
| SmartRecruiters | `jobs.smartrecruiters.com/<CompanyId>` | the public Posting API at `api.smartrecruiters.com` |
| Recruitee | `<board>.recruitee.com` | `<board>.recruitee.com/api/offers/` (with salary when shown) |

A typed name is tried on each site in turn. SmartRecruiters company ids keep their capitals
(`BoschGroup`), so paste the link for those. SmartRecruiters answers an unknown company with an
empty list rather than "not found", so a SmartRecruiters company with nothing open cannot be
added until it posts a job; JAP reads its first 500 postings, one extra request each for the
description. A Recruitee company that shows its jobs on its own domain is added by its
`recruitee.com` address. Workable, SmartRecruiters and Recruitee were added in 0.33.0 from their
public documentation and had not been read live when it shipped; the weekly form check (Settings)
covers them once someone follows one. Each board is one `fetch-board` run
in Inngest, throttled to one request a second per ATS. Job descriptions are read by the
extract model once per description: a re-run with unchanged postings costs nothing. The
first run on a big board (some list 700+ jobs) makes one model call per job, so start with a
few companies and watch **AI usage** in Settings.

**Stop following** a company (the × on its name) asks first and says how many jobs it hides.
It closes every open posting of that board with the reason `unfollowed` and closes the jobs
left with no open posting on a company you still follow; nothing is deleted. Jobs you applied
to, or started an application for, stay in the list, and their panel says you stopped
following the company. No job description of an unfollowed company is read by the AI, reads
already queued included, and a search that is running stores nothing for it.

**Following it again** switches the same board back on and fetches nothing until the next
search. That search reopens the jobs the board still lists, on the same rows: an unchanged
description reuses its stored reading, a changed one is read once, a job the employer took
down meanwhile stays Closed (its reason becomes `gone_from_board`), and a job you applied to
stays Sent. The search line counts reopened jobs apart from new ones.

Companies unfollowed before 0.17.0 left their postings open. `make close-unfollowed` lists
them and changes nothing; `make close-unfollowed APPLY=1` closes them. On live, run
`make backup ENV=live` first.

## One row per job

The same job is often posted on more than one board. After each run JAP groups postings into
listings: one row per company and role, with a badge for each board. Company names are
cleaned (Inc, Ltd, Technologies and the like are dropped, and aliases in `company_alias` map
to one name) and titles are reduced to a canonical role (Sr becomes Senior, locations and
work-mode words are dropped). Seniority always stays in the role, so Senior and Junior are
two rows. Postings join a listing when they share a requisition ID, have the same canonical
role, or are a near match (titles 90% alike and descriptions 92% alike). Pairs just below
that bar (titles 75%, descriptions 85%) are settled by the AI after each search's dedup: the
extract model reads both descriptions once and JAP merges them or keeps them apart, so you are
never asked. A pair it can't answer stays as two jobs until the next search. **Not the same
job** in the job panel splits a wrong join, and is remembered on later searches.

## Which jobs are listed

Jobs lists only the jobs that fit your Job preferences. The match rule is one or more rows
of Role and Location: a job is listed when it meets every condition in at least one
row. Job preferences offers two choices under **Matching**: job title or location; job
title and location (the default, in the database and in code).
A rule saved earlier that is none of these is kept and shown as Custom. Role means the job's cleaned title contains
one of your target roles (engineer and developer count alike); Location means a job location names one of yours, or the job is remote
and allows one of your Remote regions, or it is Remote - Worldwide, or you chose **All remote
jobs** (`remote_any`). Under Locations, office cities come with On-site and Hybrid ticks, and
remote jobs are one of three choices: none, only those open to your countries, or all. On top of that, the work
mode must be one you ticked (a job that doesn't say is listed with Work mode "Not stated"),
and excluded companies and title words are dropped.

The filter is one SQL query over the stored listings (`backend/pipeline/matching.py`), so
saving Job preferences updates the list in well under a second without fetching anything,
and the save bar shows how many jobs your unsaved changes would fit. Each row's "Fits" line shows
what it matched. The status strip counts each job once; the Job title filter counts each
job under the first job title it matches, or Other. The toolbar searches title, company and
location and filters by job title, location, work mode, posted date and what it fits on,
without changing your preferences. Every column sorts, and the table pages 10, 25 or 50 rows. Every run ends with the same filter.

### Skills match

Skills never hide a job (PRD 1.21, F5). Until 0.18.0 a third Matching choice listed a job
only when it named every one of your required skills, and a job whose description gave no
skills failed it, so good jobs went missing. Now the same SQL pass that filters also writes
a skills match on every listing (`required_hit`, `nice_hit`, `required_pct`), and Jobs
shows it in its own column:

- **Required**: how many of your required skills the job asks for, with the percentage and
  the missing ones, for example "4 of 6 required (67%)", "Missing aws, kafka".
- **Nice to have**: how many of your nice-to-have skills it asks for, "2 of 5 nice to have".
  With no required skills set, only this part shows.
- **Skills not stated**: no skills were found in the job description. The match is unknown,
  not 0, like Work mode "Not stated".

The Skills match column sorts (required %, then nice to have, unknown last), and the toolbar
filters by a minimum (25%, 50%, 75% or all of your required skills; unknown jobs are left
out while a minimum is set). Neither changes Job preferences. The job panel's **Why it fits**
lists the skills behind the numbers. The match is rewritten whenever you save your skills,
accept the skills from a resume, or JAP finishes reading a job description.

A match rule saved before 0.18.0 that used skills keeps its other conditions: a row of skills
alone is dropped, and a rule left empty becomes job title and location (migration
`0010_skills_match`, and the same when a rule is read).

`make demo` loads "JAP Demo Co" with six made-up postings on a Greenhouse and a Lever board,
so you can see grouping, a pair for the AI to settle, and Not the same job without waiting for real
boards. It also loads "Globex Demo" on an Ashby board with jobs for checking the filters:
Remote - Worldwide, Remote - US, Remote - APAC, an Intern title, an unclear work mode and a
job in Berlin. Runs skip demo boards; `make demo-clear` removes them.

## What starts a run

Four things start a run. A run is one account's: it fetches the companies that account
follows and applies with its settings.

**Searches go side by side, one per account** (PRD T6). Two people searching at the same
time both start; your own second search waits for your first. `JAP_MAX_PARALLEL_RUNS` (3)
is the ceiling on how many different accounts search at once, and the rest wait their turn.
A trigger that fires during your run queues one run behind it for you; more triggers join
that queued run instead of adding another (a role-scoped ask widens the queued run's scope).

A company is shared, so a board fetched for one account within `JAP_BOARD_FRESH_MINUTES`
(10) is not fetched again for the next: the second search reuses it and the run counts it
under `boards_fresh`. The reading is not skipped with it — who wants a job title is worked
out at fetch time, so an account that followed the company since, or that has just added a
target role, still gets its descriptions read.

- **Find new jobs** on Jobs: every company you follow. The arrow beside it searches for only
  some job titles and can also apply to the new jobs that fit (see Applying). The companies
  are still fetched whole, because their jobs are shared with anyone else who follows them;
  the titles narrow what the run applies for.
- **Daily search**: the switch in Settings, at 06:00 unless you change the time next to it,
  **in your own time zone** — the select beside the time (PRD U22). Server time zone means
  `JAP_TZ`, which is what every account used before it could say. An Inngest cron ticks
  every minute and fires once per day in the first five minutes after that time, so a run
  missed while the Mac sleeps is skipped, not caught up.
- **Job preferences saved**: the stored listings are re-filtered at once, then a fetch follows
  in the background; new matching jobs appear on Jobs without a reload. Saving only contact
  details or the cover letter style on Profile starts no search.
- **Resume update**: accepting the skills from a new resume re-filters and starts a run.

The line under the Jobs title shows the last search (when, what started it, and its counts)
or the one going now; **Search history** in Settings lists every search with its problems.
Its colour follows the search: teal with a pulsing dot while searching (at least 3 seconds;
the page checks every 2 seconds), green with **Show new** after a search that found new jobs
(until you next open Jobs), grey when nothing is new, orange when a company could not be read
or the AI limit was reached, and red with **Try again** when the search failed.

## Applying (Review mode)

Open a job and press **Apply** (or tick several rows and press Apply), or tick **Also apply to
the new jobs that fit** under the arrow beside Find new jobs to prepare every New job (up to your daily cap, 20 by default). The first
Apply asks you to agree to JAP applying in your name, once ([What you agree
to](#what-you-agree-to)). JAP freezes the job description,
opens the posting's public form in a headless Chromium (Playwright), lists every field and
whether it is required, and fills it:

- Contact fields (name, first and last name, email, phone, LinkedIn, GitHub, website,
  location) come from My profile, by code. No model ever sees or fills them.
- The resume field gets your active resume, under its original file name.
- Other questions are looked up in the answer bank (exact question, or 80% alike).
- A required free-text question with no saved answer gets an answer drafted for this job
  from the JD and your resume (the `answer` prompt, redacted like every model call). Drafts
  are not saved to the answer bank unless you save them.
- A question only you can answer (notice period, salary, start date, work authorisation,
  relocation and the like), a required choice with no saved answer, a file JAP doesn't have,
  or a CAPTCHA stops the job at **Needs input**. Answer in the panel; the answers go to the
  answer bank (untick the box to skip that) and JAP prepares the form again.

In Review mode (the default) the job then waits at **Ready for review**:
every answer is shown, with where it came from, and editable. Nothing is sent until you
press **Approve and submit**. JAP then opens the form fresh, fills it, presses Submit once,
and keeps a screenshot of the confirmation and a Playwright trace in `data/`. The job
becomes **Applied**, and its panel shows what was sent: the date, the resume version, every
answer, the screenshot and the frozen JD. One email, "Applied: Role at Company", goes to the
address on My profile through the configured sender (see [Sending email](#sending-email)),
with a link to the posting and to the job in JAP.

Submissions are at least 30 seconds apart and stop at the daily cap until midnight in
`JAP_TZ`. Submit is never pressed twice: if a retry finds it was pressed without a
confirmation, the job becomes **Failed** with "Submit outcome unknown" so you check by hand.
An Applied job has no Apply now, and a run never prepares it again, even when the employer
reposts it (a repost joins the same listing). **Skip** cancels a prepared or waiting job;
**Undo** brings it back. A **Failed** job shows the reason and screenshot, with **Retry**.

## Automatic mode

The **Review | Automatic** switch on the Runs card sets the Apply mode (A4). Automatic is
the admin's to allow, account by account (Users, **Allow auto**): until
then the option is greyed out, and a job is always prepared in Review mode. Turning it on
asks for its own agreement, because sending without showing you first is a different thing
to agree to ([What you agree to](#what-you-agree-to)). In Automatic mode
a job is submitted without asking you once its form is filled, unless something about it is
unclear (A3):

- a job whose posting doesn't say remote, hybrid or onsite (**Work mode unclear**) stops at
  Ready for review, with "Automatic mode left this one for you" and the reason;
- a question only you can answer, a required choice with no saved answer, a CAPTCHA or a
  failed cover letter still stops at **Needs input**;
- a job already waiting in Ready for review keeps waiting: the mode is fixed when a job is
  prepared, so switching takes effect from the next run.

A run in Automatic mode also picks only jobs at or above the **required-skills bar** (F6):
"Only jobs with at least N% of my required skills" on Settings, 60 by default. A job below
the bar, or with Skills not stated, is not prepared: it stays Not applied on Jobs for you to
apply to yourself, and its panel says so under Why it fits. With no required skills in Job
preferences, or the bar set to 0, there is nothing to measure and the bar is off. Review
mode has no bar, because you read every application before it goes.

Submissions are at most the **Daily cap** a day (next to the switch, 20 by default; set it to 2
to try Automatic mode) and at least 30 seconds apart. A run at the cap prepares nothing and
says "daily cap reached". The Daily run finds jobs only in Review mode, and finds and applies
in Automatic mode. Switching back to Review makes the next run prepare without submitting.

## When something fails

- **A job fails** (the form page is gone, the form changed, Submit gave no confirmation): after
  Inngest's retries it shows **Failed** with the reason, a screenshot of the page as JAP saw it
  (also when the form couldn't even be read), and **Retry**.
- **Alert emails** go to the address on My profile, once each: when a run fails, when a board
  in a run can't be fetched, when an application ends Failed (with the screenshot attached),
  and when the weekly form test can't read a form. They never carry answers or letters.
- **Spend cap**: Settings > Your plan shows this month's AI spend on JAP's key against the
  account's credit (none unless the admin grants some, `JAP_MONTHLY_COST_CAP_USD`; an account
  with its own key is not counted against it). Once it is reached, model steps stop: job descriptions
  aren't read, answers aren't drafted, and no cover letter is written, so a job that needs
  one stops at Needs input ("Spend cap reached ...") and nothing is sent without it. The Runs
  card and the last run line say so. Lower the cap to $0.05 to try it, then set it back.
- **Daily backup**: an hourly Inngest cron (`daily-backup`) writes
  `data/backups/jap-YYYYmmdd-HHMMSS.sql.gz` with `pg_dump` the first time each day the Mac is
  awake, and keeps 14 days. **Back up now** on the Status card, or `make backup`, makes one
  at once with the same code inside the app container, so it lands in the same folder,
  encrypted the same way; `make restore FILE=...` brings one back.
- **Weekly form test**: every Monday at 07:00 (`form-check`), JAP opens the newest open job's
  form on each ATS you watch and reads it, submitting nothing. The Status card shows the
  result per ATS; a failure sends an alert. **Test forms now** or `make form-check` runs it
  at once.
- **Dedup QA set**: `backend/tests/qa/dedup_pairs.yaml` holds 106 labelled job pairs (52 the
  same job, 54 different). `make qa` places each pair with the real dedup and prints the
  accuracy; CI fails below 95% or on any wrong merge. It found one: a bracket such as
  "(Python)" vs "(Java)" was dropped from the role, so the two jobs merged. Brackets now drop
  only places, work modes, requisition numbers and words like "full-time".

## Logs, Health and Insights

PRD 1.19 (O1 to O15), Part A. Everything runs on the Mac with the rest of JAP and costs
nothing; the only data that leaves is redacted errors sent to Sentry, and only when
`SENTRY_DSN` is set.

- **Logs**: the app and every Inngest function write one JSON line per event to stdout, with
  the ids it belongs to: request, run, application, posting, listing, Inngest run and
  function (`backend/observability/`). Every line is scrubbed first: email addresses, phone
  numbers, keys and tokens, `password=...` and the like, and emailed security codes are
  replaced, and fields such as answers, resume text and letters are never written.
  `LOG_JSON=false` prints plain lines instead. Docker keeps each container's lines capped at
  5 files of 50 MB (`make logs`). Every API response has an `X-Request-ID` header, so a
  problem can be found by its request.
- **Kept in Postgres**: warnings, errors and each apply step go to `log_event` for 30 days, and
  each API route's count, errors and time taken go to `route_stat` per hour. `make errors`
  shows the last 20 warnings and errors.
- **System > Health** (admin): whether today's Daily search ran, searches stuck for over 30
  minutes, errors in the last 24 hours grouped by what failed, the slowest pages, disk use,
  and the alerts emailed in the last 7 days.
- **Unused invites**: `invite-sweep` runs every hour (at :50) and does nothing unless the admin
  turned on **Remind and lapse unused invites** (Invites tab) and sign-up is paused. Then it
  emails one reminder to an invite unused after the switch's days (7) and takes an invite off
  the list its days (3) after a reminder, never before a reminder went out (AUTH-15).
- **Health alerts**: `health-watch` runs every hour (at :40). It deletes log rows past 30 days
  and emails the address on My profile when the Daily search didn't start, a search is stuck,
  more than `JAP_ALERT_ERRORS_PER_HOUR` (10) errors happened in an hour, AI spend reached 80% or
  100% of the limit, or the disk is over 85% full. Each problem is emailed at most once a day
  (spend once a month). `JAP_ALERTS_ENABLED=false` turns them off; outside prod the subject
  starts with the environment, for example `[DEV]`. **Check now** or `make health-check` runs
  it at once. Failed searches, applications and form tests keep their own alerts.
- **What JAP did**: a failed or sent job's panel has a timeline of its application: the form
  read, fields mapped, each AI use with its time and cost, submit, and the confirmation email.
- **Insights** (new page): jobs found, matching, started, sent and failed per week; results by
  job site with the commonest failure reasons; AI spend this month by use and model, and the
  last six months with the cost per sent application.
- **Sentry** (optional, free Developer plan): create a project at sentry.io, put its DSN in
  `SENTRY_DSN` and restart. Only errors are sent, with no request bodies, cookies, headers or
  local variables, and every message scrubbed.
- **Uptime from outside** (O7): once live is public, add a free uptime check (a Cloudflare
  health check, or a free monitor such as UptimeRobot) on `https://jappilot.tutorial.monster/api/health`
  every 5 minutes, emailing you when it fails. It works even when the Mac is asleep.
  `/api/health` is open, because a monitor cannot sign in, but **what it says depends on who
  asks** (IDEA-23): a stranger — anything arriving through the tunnel — gets `{"ok": true}`
  and nothing more, which is all a monitor needs. Which environment this is and the state of
  the database, Inngest and Ollama go only to a signed-in admin and to callers inside the
  stack (loopback, no proxy headers), which is how `wait-for-health.sh` and Docker's own
  health checks still see everything. Telling the internet that Ollama is down is telling it
  what to try next.

Part B comes after sign-in step 2: the user on every log line, Health for the admin only,
first-party usage counts (`usage_event`), each user's own Insights, and per-user counts and
spend for the admin.

## Cover letters

JAP writes a cover letter only when the application form makes its cover letter field
mandatory. An optional cover letter field stays empty, and a JD that asks for a letter on a
form with no letter field gets none. The letter is written right before the job reaches
Ready for review, as its own step (`cover-letter` in apply-listing):

- It is written from the frozen JD, your active resume and the **Cover letter tone** note on
  My profile, names the company and role, links two or three of your real skills or projects
  to what the JD asks for, and stays under 250 words.
- A second call lists every claim the letter makes about you and quotes your resume for each.
  Code keeps a claim only if the quote really is in the resume, and also checks the length,
  the company and role, and that every number in the letter is in the resume. Any problem
  rewrites the letter once with the problems listed; if the second letter fails too, the job
  stops at **Needs input**, where you can paste your own letter or Skip. Nothing is sent
  without a required letter.
- Like every model call, the prompt is redacted: the model sees `[NAME]`, `[EMAIL]` and
  `[PHONE]`, signs off as `[NAME]`, and your name is filled in locally. The Inngest UI shows
  the start of the redacted prompt in the `cover-letter` step's output, never the letter.
- The letter goes in as the field takes it: pasted as text, or uploaded as a PDF built from a
  plain template (your name and contact line, the date, role and company, the letter) and
  named like `Your-Name-Cover-Letter-Company.pdf`. The PDF is kept in `data/cover_letters/`.

In Ready for review the letter is editable, with a word count, the claim check and the PDF.
Your edited version is what is sent and what the confirmation email attaches; the Applied
panel shows the letter and the PDF as sent.

## Sending email

Every JAP email (Applied, alerts, the form test) goes to the address on My profile, sent over
SMTP from the mailbox set in `.env`. `make email-test TO=you@example.com` sends one test email.

**GoDaddy Professional Email** (the default): `SMTP_HOST=smtpout.secureserver.net`,
`SMTP_PORT=465`, `SMTP_SSL=true`, `SMTP_USERNAME` = the full address (you@yourdomain.com) and
`SMTP_PASSWORD` = that mailbox's password. These are GoDaddy's
[IMAP/SMTP settings](https://www.godaddy.com/help/use-imap-settings-to-add-my-professional-email-to-a-client-32204).

**Gmail**: `SMTP_HOST=smtp.gmail.com`, port 465, your Gmail address, and an app password from
https://myaccount.google.com/apppasswords (needs 2-Step Verification). An older `.env` with
`GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` still works when `SMTP_USERNAME` is empty.

After changing `.env`, run `make restart`. A send that fails is retried, then logged; the job
stays Applied and its panel says the confirmation email has not gone out.

## Greenhouse security codes

Greenhouse sometimes asks for an 8-character code it emails before it takes an application
(PRD A5). JAP reads that code from its own mailbox (the one in `.env`) over IMAP, types it in
and presses Submit once more. Set it up once:

1. In Gmail, Settings, Forwarding and POP/IMAP, add your JAP mailbox as a forwarding address.
   Gmail emails it a confirmation link: open that email in the JAP mailbox (GoDaddy webmail)
   and click it.
2. In Gmail, create a filter: From `greenhouse`, Has the words `security code`, then Forward it
   to the JAP mailbox.
3. `make code-mail-check` logs in over IMAP and counts the Greenhouse emails it can see.

**Each account's own address.** With several people applying, a code is matched by the
address it was sent to: Settings, Get my address gives `jap+<token>@...`. GoDaddy refuses
plus-addresses, so the address can be on a **code domain** instead (TEN-9): a separate domain
whose mail Cloudflare takes (not a subdomain of the GoDaddy domain, see operations.md). Set
`JAP_CODE_DOMAIN` and `JAP_INBOUND_SECRET`, and set up
Cloudflare Email Routing and the Worker in `infra/cloudflare/` as
[operations.md](docs/structure/operations.md) says. Each person then adds their address in
Gmail as a forwarding address; Gmail's confirmation for it appears on their own Settings with
a Confirm in Gmail link, and after that one filter (from `greenhouse`, forward to the address)
sends their codes to JAP with nothing to type. Live has no code domain yet (Aditya, 1 Dec
2026), so there codes are typed into the job panel by hand.

GoDaddy's IMAP server is the default (`IMAP_HOST=imap.secureserver.net`, 993, SSL); for Gmail
use `IMAP_HOST=imap.gmail.com`. JAP uses only Greenhouse emails that arrive after its Submit,
waits up to 3 minutes, and never stores the code or sends it to a model. No code in time: nothing
was sent and the job becomes Apply yourself.

## Hosting: local and live

There are two environments. **local** is this working copy on your Mac. **live** is the
server: one Linux machine that runs the whole stack, is up whether or not your Mac is, and
is the only place that submits applications, sends email or holds anybody else's data
([PRD](https://claude.ai/artifact/WL9RYjsPDCTmknMLRqzKRj) H1 to H8).

| | local | live |
| --- | --- | --- |
| Where | your Mac | the server |
| Address | http://localhost:5173 | https://jappilot.tutorial.monster |
| Env file | `.env` | `.env.live`, on the server and nowhere else |
| Code | this working copy, live reload | the images GitHub Actions built for a version tag |
| UI | Vite dev server | `npm run build`, served by Caddy, which passes `/api` to the app |
| Ollama | native on the Mac, for the GPU | a container in the stack, on the CPU |
| Docker project | `jap` | `public-jap-live` |
| Entry / API / Inngest / DB ports | 5173 / 8001 / 8290 / 5432 | 5383 / 8211 / 8491 / 5436, on 127.0.0.1 and reachable only over SSH |
| Data folder | `data/` | `data-live/` |
| Submits applications | **never** (`JAP_SUBMIT_ENABLED=false`) | **yes, for real** |
| Sends email | no | yes, the real mailbox |
| Daily search | leave off | on |
| Adminer | yes, `:8080` | not in the stack at all |
| Starts itself after a reboot | no | yes, every service |
| UI badge | **DEV** | none |

Every target takes `ENV=local|live`; without it you get local. On the Mac, `ENV=live` is for
reading and not for running: `make start ENV=live` refuses, because live is other people's
data. live's targets run on the server. Its images are built for `linux/amd64` and
`linux/arm64`, so the server can be either.

**The server may be shared.** The first one is Aditya's ARM VM, which also runs the private
JAP's own live stack and several dev stacks. That is why live's project name and ports are
not the obvious ones (`infra/env/live.env`): two stacks under one Docker project name share
one database volume. On a shared machine skip `server-setup.sh`, which closes the firewall
and changes SSH for everything on it, and clone to `/srv/public-jap` by hand instead.
Install `age` there too (`sudo apt-get install age`): restoring an encrypted dump needs it
on the machine that runs the restore.

### The server

One machine, and it will be enough for a long time: 4 vCPU, 8 GB, 80 GB of NVMe — a Hetzner
CX33 in Falkenstein is about €11 a month with its backups. Singapore is nearer to India but
roughly twice that, and visitors reach a Cloudflare edge near themselves either way, so only
the admin feels the difference.

The 8 GB is not for throughput. Postgres, Inngest, Caddy, the API, the worker and Ollama come
to roughly 1.9 GB together, and a Chromium filling in a form adds about 1 GB on top of that.
An out-of-memory kill *between pressing Submit and reading the answer* is the one failure JAP
cannot sort out by itself — the application becomes Failed with "Submit outcome unknown" and
somebody has to go and look at the employer's site — so the machine has room to spare, and
2 GB of swap underneath it.

Nothing listens on the internet. The site is served through JAP's own Cloudflare Tunnel, a
container in the stack making one outbound connection, and the firewall allows SSH and
nothing else. The tunnel reaches Caddy at `ui:8080` over the stack's own Docker network, so
not even the UI port needs publishing (H2).

**First time**

1. Make the machine (Debian or Ubuntu, your SSH key on it). Then, from this checkout:

   ```bash
   ssh root@<server> 'bash -s' < infra/scripts/server-setup.sh
   ```

   It installs Docker, makes a `jap` user, closes the firewall to everything but SSH, turns
   on unattended security updates, adds swap, and clones this repository to
   `/srv/public-jap`. Running it again changes nothing it has already done.

2. Cloudflare, Zero Trust, Networks, Tunnels: create a tunnel **for the server**, its own and
   not the Mac's. Two connectors on one tunnel makes Cloudflare share traffic between them,
   which during a move is the last thing you want. Copy its token.

3. On the server, as `jap`: `cd /srv/public-jap && make env ENV=live` writes `.env.live` with
   a fresh database password and Inngest keys. Put the four secrets into it by hand, once:
   `TUNNEL_TOKEN`, `OPENROUTER_API_KEY`, `SMTP_PASSWORD`, and `SENTRY_DSN` if you want errors
   reported.

4. `make deploy ENV=live TAG=vX.Y.Z` (below), and wait for `/api/health` to come back green
   on all four checks. Then, over an SSH tunnel to the UI port, create the first account
   (it can only be `JAP_ADMIN_EMAIL`) and **pause sign-up** on Users > Invites. Sign-up
   is open on a fresh database until you do; that is harmless only while there is no
   public hostname yet. A `route_stat does not exist` line in the log on this very first
   start is the request counter flushing before the migrations ran, and does not repeat.

5. Only then add the public hostname in the Cloudflare dashboard: `jappilot.tutorial.monster` to
   `http://ui:8080`. That is the step that actually puts JAP on the internet, so it goes
   last. Add a Cloudflare rate-limiting rule on `/api/auth/*` at the same time.

6. Add an uptime check from outside — Better Stack and UptimeRobot both do it free — on
   `https://jappilot.tutorial.monster/api/health` every five minutes, matching the text
   `"ok":true`. This matters more than it looks: every alert JAP sends comes from
   `health-watch` running *inside* the stack, so the one thing it can never tell you about is
   the stack being down. Match on the text rather than the status code, because `/api/health`
   deliberately answers 200 with `"ok":false` when a dependency is unwell.

### Releasing

A version tag is the release. Pushing it builds the two images and pushes them to GHCR
(`.github/workflows/release.yml`), and the server checks out the same tag and pulls them, so
the compose files, the migrations and the running image are always one version.

1. Make the change and check it on local (`make start`, `make test`).
2. `git tag v0.21.0 && git push origin v0.21.0`, and wait for the Release workflow.
3. Back the database up first if the change has a migration (`make backup ENV=live`, on the server).
4. `ssh jap@<server> 'cd /srv/public-jap && make deploy ENV=live TAG=v0.21.0'`.

`make deploy` fetches tags, refuses a checkout with local changes, checks the tag out, pulls,
starts, waits for `/api/health` and migrates. **Rolling back is the same command with the tag
before it**, and takes about a minute: the old image is still in the registry and usually
still on the disk. If a migration changed data, restore as well
(`make restore ENV=live FILE=data-live/backups/<file>.sql.gz`).

### Backups

| What | Covers | Where it lives |
| --- | --- | --- |
| Hetzner automatic backups | the whole disk, 7 rolling days | the hosting account |
| `daily-backup` | `pg_dump` into `data-live/backups`, 14 days | the server's disk, and so inside the snapshot |
| `make backup-pull SERVER=<ssh host>` | the newest dump | **this Mac**, in `data/backups-live/` |

A disk snapshot of a running Postgres is crash-consistent: it replays its log on start, the
same as after a power cut. The `pg_dump` is what lets you put one table or one account back,
which a disk image cannot.

The third row is the one that is not really optional. The first two both live with the
server: lose the hosting account — closed, compromised, or a card that expired — and the
machine and every backup of it go at the same moment, and the database holds other people's
resumes and answers now. `make backup-pull` costs nothing, runs from the Mac, and leaves a
copy on hardware you own. Run it after anything important, and restore one occasionally: a
backup nobody has ever restored is a hope, not a backup.

**Encrypted, to a key the server does not have** (IDEA-11). Set `JAP_BACKUP_AGE_RECIPIENT`
on live to an `age` public key and every dump is encrypted as it is written, landing as
`jap-….sql.gz.age`. That one setting covers all three rows at once: the daily file, the
disk snapshot that contains it, and the copy `backup-pull` leaves on the Mac are all
ciphertext. The server holds only the public key, so taking the server does not get anyone
the data, and the server cannot read its own backups either.

```bash
age-keygen -o ~/.config/jap/backup-key.txt     # on the Mac, once. Keep this file safe.
# Put the "public key: age1..." line it prints into JAP_BACKUP_AGE_RECIPIENT in .env.live.
make restore ENV=live FILE=data-live/backups/jap-….sql.gz.age KEY=~/.config/jap/backup-key.txt
```

Lose `backup-key.txt` and every encrypted backup is gone for good, so it belongs wherever
your other irreplaceable keys live, not only on the laptop. System > Status says whether
encryption is actually on, because a recipient set with no `age` in the image would
otherwise show up only as a failed backup. Full-disk encryption on the server was
considered and **not** done: the key would have to sit on a machine that boots unattended,
so it protects against a stolen disk and very little else, while this protects against the
case that can actually happen — the hosting account going away with every copy inside it.

### What is on the server and what is not

Adminer is not in the live stack, so there is no database browser on the public machine. The
admin screens — Accounts, Status, Health, Insights, duplicates, form tests — show counts,
dates, addresses and health, and never a user's resume, answers or jobs. Looking at the
database itself means an SSH tunnel to the server's `127.0.0.1` Postgres port, which means
being on the machine already.

Caddy sends a content security policy with every page, which allows scripts from JAP itself
and Cloudflare Turnstile and nothing else, so adding anything to the UI that loads from a new
host means adding it to `infra/caddy/Caddyfile` too. The sign-up page is the one to check
afterwards, because Turnstile is the only third-party script JAP loads.

## Before going public

JAP accepts sign-ups from anyone, holds their resumes and applies for jobs in their name.
This is what has to be true before the address is given to strangers (IDEA-23), and what
is already true today.

### How big it goes, and what gives first

`make load-test` builds a scratch database of 150 accounts and a few hundred shared
companies, runs the match every search ends with for every account, hits the signed-in
pages twenty at a time, and prints a verdict against budgets fixed in advance. It calls no
model, fetches no board and submits nothing, so it costs nothing to run.

At 150 accounts sending 20 applications a month — about 100 a day — **the machine is not
the problem and the money is**:

| | Measured | Budget |
| --- | --- | --- |
| One account's match over 12,000 listings | 3 ms | — |
| All 150 accounts' matches, one after another | 0.5 s | an hour |
| A signed-in page, 95th percentile, 20 at once | ~370 ms | 500 ms |
| Database connections at full stretch | 30 | 80 of 100 |
| Browser-hours of applying a day | 3.3 | 96 (4 browsers) |
| Disk held by screenshots and traces | ~25 GB | — |
| **AI spend if every account uses its cap** | **$155 a month** | **$20** |

So the first thing to break was `JAP_TOTAL_COST_CAP_USD`: 150 accounts on a free $1 each,
plus the $5 the service spends reading shared job descriptions, was $155 a month against a
$20 stop. Since v0.25.0 there is no free AI (launch decision D1): accounts bring their own
key or get credit from the admin, so the worst case is the $5 plus what the admin grants. The disk figure is the other one worth a look: 25 GB of screenshots
and traces at the current retention is most of a small server's disk.

Two numbers in that table are assumptions, not measurements, and are marked as such in the
output: that one application holds a browser for about 120 seconds, which `make capacity`
answers from applications that really happened, and that embedding keeps up on the
server's CPU, which `make ollama-check` and a real run answer.

### The checklist

- [ ] Fill in `OPERATOR` in `frontend/src/pages/LegalPage.tsx` — name, postal address,
      contact address, governing law. The draft banner is computed from those four, so
      filling them in is what makes the terms and the notice stop calling themselves a
      draft, and `make test` then insists `security.txt` carries the real address too.
- [ ] Read the terms and the privacy notice as a legal statement in your own name, not as
      a description of the code. The code half is kept honest by
      `backend/tests/test_privacy_claims.py`; the wording is yours.
- [ ] Raise `TERMS_VERSION` in `backend/auth/consent.py` **once**, with the final wording,
      so the handful of accounts that agreed to the draft are asked again at launch and
      not twice in a week.
- [x] Settle the AI spend question above (v0.25.0: own key or the admin's credit).
- [x] Settle IDEA-20 for the launch (v0.25.0: Automatic only where the admin allows it).
- [ ] `JAP_SECRET_KEY` set on live, or nobody can save their own AI key.
- [ ] `JAP_BACKUP_AGE_RECIPIENT` set on live, and one encrypted backup actually restored.
- [ ] An uptime check on `https://<host>/api/health` every five minutes (O7). A stranger
      gets `{"ok": true}` and nothing else from it, which is all a monitor needs; the
      service-by-service detail goes only to the admin and to callers inside the stack.
- [x] Decide what the first week's limit is, and who it is given to (1 company and 1
      application a day, raised by hand; `JAP_DAILY_APPLICATIONS_TOTAL=50`; the invite list).

### Letting people in slowly

Sign-up can be paused from Users > Invites, which is the brake between each step:
the trusted reviewer first, then about ten people who will tell you when something is
wrong, then open. Stop at each step if applications are failing, if the AI spend is
tracking above what the cap allows, if a job site starts refusing submissions
(System > Capacity shows refusals and code challenges per site), or if anything in
`make errors` repeats.

### If something leaks

A breach is the one thing JAP cannot fix after the fact, so the order is decided now
rather than at the time.

1. **Stop the bleeding.** Pause sign-up, `JAP_SUBMIT_ENABLED=false`, and if the server
   itself is suspect, `make stop ENV=live` on the server — the tunnel is part of the stack,
   so stopping it takes the site off the internet.
2. **Keep the evidence.** Take a backup before changing anything; `make errors` and the
   `log_event` rows are scrubbed but still show what ran when.
3. **Work out whose data and what.** The private tables are the list in
   `database/tenant.py`; `llm_call` and `log_event` carry no personal content by design.
4. **Tell people.** Under the DPDP Act the Data Protection Board and the affected users;
   under the GDPR the supervisory authority within 72 hours of becoming aware, and the
   users themselves when the risk to them is high. Say what happened, what was taken, what
   has been done, and what they should do.
5. **End every session** (`make sign-out-all`), rotate the OpenRouter key, the mailbox
   password, `JAP_SECRET_KEY` and the tunnel token, and write up what let it happen.

Someone outside reports problems through `/.well-known/security.txt`.

## Make targets

| Target | Does |
| --- | --- |
| `make start` | Build and start the stack, wait for `/api/health`, apply migrations, check Ollama |
| `make stop` | Stop the stack (data kept) |
| `make reset` | Asks first, then wipes the database: down -v, up, migrate, seed |
| `make clean` | Asks first, then removes containers, volumes, JAP images and build caches; `data/` is kept |
| `make logs` / `make ps` | Follow logs / list services |
| `make migrate` | `alembic upgrade head` in the app container |
| `make seed` | Load `seed/companies.yaml` and `seed/skills.yaml` |
| `make directory` | Check every name in `seed/directory.txt` on the six job sites and keep the boards that answer, for Add a company's suggestions (about a second a name; safe to repeat) |
| `make test` | ruff, mypy, pytest for app; lint and build for ui; the coding-agent guards (`make test-agents`) |
| `make live-access MINUTES=30` / `make live-access-off` / `make live-access-status` | For you, not agents: let a coding agent run live commands for a while (at most 4 hours), close that window early, or see whether it is open (decision 33) |
| `make setup-host` / `make test-host` | The same checks without the Docker stack, for cloud sandboxes: set up `.venv`, Chromium, `node_modules` and a Postgres once, then run them |
| `make worktree NAME=...` | A sibling worktree on its own branch with its own stack, ports and `data/`, for an agent working alongside you; `worktree-list` and `worktree-remove NAME=...` go with it |
| `make vm-sync` | Mirror this checkout, its worktrees and the checkouts named in `~/.config/jap/vm-sync.conf` to the VM that runs their Docker stacks: code and `.env`, one way, never the databases. It refuses when the VM's copy was changed there (`FORCE=1` overwrites); `ENV=live` adds live's files. `vm-sync-auto` does it every two minutes by launchd, `vm-sync-auto-off` stops that, `vm-ps` lists every container on the VM by stack, and `vm-tunnel` keeps the stacks' ports forwarded so `localhost:<port>` on the Mac is the stack on the VM (`vm-tunnel-off` drops that) |
| `make hooks` | Turn on the pre-commit check for this clone: refuses secrets files, the private documents (`docs/intent/sources/`, `docs/private/`, PDFs), `data/` and anything that looks like a key |
| `make backup` / `make restore FILE=...` | Dump to / restore from `data/backups/` (the app also makes one every day) |
| `make backup-pull SERVER=...` | Copy the server's newest dump to this Mac: the one backup that does not live with the server |
| `make close-unfollowed` | List open postings of companies you no longer follow; `APPLY=1` closes them (back up first) |
| `make code-mail-check` | Log in to the mailbox over IMAP and count the Greenhouse emails it holds (security codes, PRD A5) |
| `make qa` | Dedup QA set: place the 106 labelled job pairs and print the accuracy |
| `make load-test` | Does one server hold 150 accounts? Builds a scratch database, measures matching, the pages and the ceilings, and prints a verdict (`USERS=` to change the size). Calls no model and submits nothing |
| `make lock` | Repin `backend/requirements.lock` from `pyproject.toml`, after changing a dependency |
| `make form-check` | Read one live form per ATS now (the weekly form test); nothing is submitted |
| `make set-password EMAIL=...` | Set a new password for an account from the machine (asks twice) |
| `make two-step-off EMAIL=...` | Turn two-step sign-in off for an account (phone and recovery codes lost) |
| `make sign-out-all EMAIL=...` | End every session of an account |
| `make health-check` | Run the hourly health watch now: old log rows deleted, alerts that are due emailed |
| `make errors` | The last 20 warnings and errors from `log_event` |
| `make email-test TO=...` | Send one test email from the mailbox in `.env` |
| `make llm-check` | One tiny test call to each OpenRouter model (no personal data) |
| `make ollama-check` | Is Ollama answering with `nomic-embed-text` pulled, at the address the app really uses |
| `make demo` / `make demo-clear` | Load or remove the demo postings used to check dedup and the filters |
| `make env ENV=live` | Write `.env.live` with a fresh database password and Inngest keys (on the server) |
| `make deploy ENV=live TAG=...` | On the server: check out a release tag, pull its images, start, migrate. Rollback is the same with the tag before |
| `make tunnel-status` | Is the Cloudflare Tunnel connected? (it is a service of the live stack, so `make start`/`stop ENV=live` is what turns it on and off) |

## Layout

```
Makefile            .env.example
infra/              compose.yaml, compose.release.yaml (live), docker/ (Dockerfiles),
                    caddy/, env/live.env, postgres/init.sql, scripts/
seed/               companies.yaml, skills.yaml
backend/            main.py, config.py, schemas/, database/ (+ migrations/), api/,
                    sources/, pipeline/, llm/, functions/ (Inngest), tests/
frontend/           src/pages, src/components, src/api
data/               gitignored: resumes, screenshots, cover letters, backups
docs/               the project docs (start at docs/README.md): intent/, structure/, behaviour/,
                    state, ideas, bugs; docs/intent/sources/ is gitignored
.github/workflows/  CI: ruff, mypy, pytest; ui lint and build; compose config check; agent guards
AGENTS.md           the rules for coding agents; CLAUDE.md, .devin/, .claude/, .gemini/ and
                    .cursorignore only point at it and enforce it (AGENTS.md, Harnesses)
```

## Version history

| Version | Date | Changes |
| --- | --- | --- |
| 0.37.0 | 14 Dec 2026 | Phase 8 (UI-5, decision 50). **A front door**: a stranger who opens the site's address is sent to `/welcome`, a light page on what JAP does (follow companies on six job sites, only the jobs that fit, forms filled in, answers saved for next time, nothing sent without approval, CAPTCHAs left to you, privacy) with a Jobs preview and **Request an invite**, an email to jap-admin. Anyone can open `/welcome`; a browser that signed in before and the admin's invite link go straight to Sign in, now at `/sign-in`. Also first released here, merged since 0.36.0 without a version of their own: Light, Dark or System in Settings (UI-4, decision 47), adding a company by typing its name (JOBS-10, decision 48, needs `make migrate` for `0030`), the admin console apart from job seeking (AUTH-14, decision 49, needs `make migrate` for `0031`, back up first), and refused requests logged with an id (JAP-9). |
| 0.36.0 | 8 Dec 2026 | Phase 8 (AUTH-13, decision 45). **A System page for the admin**, in the sidebar beside Users, in place of the four admin cards at the bottom of Settings, so Settings holds only an account's own settings. Four tabs, each opening with a line on what it tells and what it is for: **Status** (app server, database, job search, local AI, backups, the form check), **Health** (Daily search, stuck searches, errors, slow pages, disk, the personal-data guard, alerts), **AI providers** (the allow and block rules) and **Capacity** (how long applying takes, what each site did). The red dot that marked Settings when something needs the admin now marks System. The Users page's two tabs gain the same kind of line. No new route and no migration. |
| 0.35.0 | 8 Dec 2026 | Phase 8 (AUTH-12, decision 44). **A Users page for the admin**, in the sidebar, in place of the Accounts card at the bottom of Settings: a Users tab with one row per account (status, joined, last sign-in, plan, companies, applications a day, AI source and credit, mode), search, filters, sorting, count tiles and a CSV; each row's Limits, Allow auto or Stop auto, Turn off or on, and Delete. An Invites tab with the sign-up switch, the date each invite was added (kept in the invite list from now on; older invites show without one), Copy sign-up link (`/?invite=`, which opens the create form with the address filled in) and Revoke. |
| 0.34.0 | 1 Dec 2026 | Phase 8 (TEN-9, decision 43). **Security codes arrive by themselves on live**: GoDaddy bounces `jap-admin+<token>@`, so every account's code address was a dead end. With `JAP_CODE_DOMAIN` and `JAP_INBOUND_SECRET` set, Settings gives `jap+<token>@<code domain>`; Cloudflare Email Routing hands that mail to a Worker kept in `infra/cloudflare/`, which posts it to `/api/inbound/email` as it arrived, and JAP parks the code on the application waiting for it. Gmail's confirmation for a new forwarding address shows on that account's Settings, with the code and a Confirm in Gmail link (only Google's own), until Done (`0029_forward_confirm`). Off until both settings are set |
| 0.33.0 | 1 Dec 2026 | Phase 8 (JOBS-9, decision 42). **Three more job sites, for everyone**: Workable (`apply.workable.com/<board>`), SmartRecruiters (`jobs.smartrecruiters.com/<CompanyId>`) and Recruitee (`<board>.recruitee.com`) join Greenhouse, Lever and Ashby. Paste a company's link or type its name, as before; every account can follow companies on all six, with nothing to switch on. Each has its own reader in `backend/sources/`, the allowed list now takes `<one label>.recruitee.com` and nothing deeper, Recruitee salary is copied like Ashby's, and the `ats` type gains the three values (`0028_more_ats`). Applying uses the same form reader as the other sites; none of the three has been read or applied to live yet |
| 0.32.0 | 30 Nov 2026 | Phase 8 (UI-2, decision 41). **First-time setup**: a new account, or an existing one with no resume and no company yet, gets a "Set up your job search" card on Jobs: upload a resume, check its skills, add job titles and locations, follow a company, then save and wait for the first search. Each step opens its screen with the section lit up and a Back to setup bar, and ticks itself off from what the account has done; done or skipped is kept on the account (`0027_setup`). The "first company" question waits while the card shows and becomes "Was setting up clear?" when it is finished |
| 0.31.0 | 30 Nov 2026 | Phase 8 (FB-1 to FB-4, decision 40). **Tester feedback**: a Send feedback button in the sidebar on every screen; one short question after a first company followed, a first AI draft and a first application sent, each asked once and only at a calm moment (nothing open, nothing being typed, no search running), at most one a day; the "would you recommend JAP?" check-in from an account's first week (weekly for a month, then monthly). The admin's new **Feedback** screen lists every entry with the account, screen, version, the trace of screens, presses and changing API calls just before (no typed text, no ids, scrubbed again on the server) and the request ids of that account's own recent errors, marks each read or done, and shows the check-in's weekly score. New private table `feedback` (`0026_feedback`), in the export and the deletion. The privacy notice lists feedback under what JAP stores; `TERMS_VERSION` not raised. No email alerts |
| 0.30.1 | 29 Nov 2026 | Fix (JAP-8): `make backup` now makes its dump inside the app container with the daily backup's own code, so on live it writes to `data-live/backups` (which the container owns) and is encrypted like the daily ones. Before, it ran `pg_dump` from the host, was refused at that root-owned folder, and would have written a clear dump anywhere else |
| 0.30.0 | 29 Nov 2026 | Phase 7, fourth PR (BILL-9, PRIV-4). **The admin's AI provider rules**: Settings > AI providers allows or blocks a provider, or one of its models, for one account or for everyone, with a note (`0025_ai_rules`, decision 38). A blocked provider shows greyed out in that person's picker with the reason, and someone already on it has their AI stop with the same sentence on Settings and Jobs instead of failing quietly. One account's rule wins over everyone's, and an allow can offer a provider `JAP_AI_PROVIDERS` leaves off. **Health** gains the personal-data guard: per provider, the calls that passed it and the ones it stopped in the last 7 days |
| 0.29.0 | 29 Nov 2026 | Phase 7, third PR (BILL-8). **Your own Anthropic key**: Settings > Your plan now offers Anthropic (Claude), on by default because its API terms do not train on API data. The key is checked with Anthropic before it is saved, the models come from that key's own list, and JAP speaks Anthropic's own Messages format with the answer held to JAP's schema (decision 37) |
| 0.28.0 | 29 Nov 2026 | Phase 7, second PR (BILL-8). **Your own key from more providers**: Settings > Your plan now asks which AI provider the key is for. OpenRouter, OpenAI, Google Gemini and xAI are offered by default, because their API terms say they do not train on API data. DeepSeek, Mistral, Groq, Together and Other (any OpenAI-compatible address) are built and appear once the admin lists them in `JAP_AI_PROVIDERS` (decision 36). Each key is checked on its own provider before it is saved, the models come from that provider's list, and **Test** checks that your writing model answers as JAP needs. One key at a time. Only OpenRouter reports cost, so other providers' calls are logged without one (`0024_any_provider`). The privacy notice says own-key work goes to the provider you chose |
| 0.27.0 | 29 Nov 2026 | Phase 7, first PR (BILL-3, BILL-7, PRIV-4). **Your key is checked before it is saved**: Settings > Your plan asks OpenRouter about a pasted key and refuses a wrong or spent one with the reason, beside the box, so nothing broken is stored. **Your own models**: with your own key, pick a reading model and a writing model from the models that key can use, as OpenRouter lists them (only those that return JSON to a schema, with prices); empty is JAP's default, and the choice only ever runs on your key (`0023_own_models_and_guard`). **The guard is on the record**: every `llm_call` row says whether the request passed redaction and the personal-data guard and how many values were replaced, and `client.chat()` takes only a body the guard produced. Phase 6 is split into 6a (done) and 6b (1.0.0) to open Phase 7 |
| 0.26.0 | 29 Nov 2026 | The site has a name and an icon in the browser (UI-1, decision 34). The tab still says **JAP**, and once signed in names the screen with the count of jobs that need you in front: `(3) Jobs · JAP`. The icon is a white paper plane on JAP's teal (`frontend/public/favicon.svg`, with 32-pixel and home-screen PNGs). A link to the site pasted into a chat now previews with the name, one line and a picture (`og-image.png`). The sidebar keeps its `JAP` mark for now. |
| 0.25.3 | 26 Nov 2026 | What rehearsing v0.25.2 on the VM found. The release stack named `ollama/ollama:0.12.12`, which was never published, so the first deploy could not pull it: now 0.12.11, and CI checks that every image the stacks pull exists for amd64 and arm64. `server-setup.sh` installs `age`, which restoring an encrypted dump on the server needs. README and operations say what to do on the very first start: create the admin account and pause sign-up before the public hostname exists. |
| 0.25.2 | 26 Nov 2026 | The first release is made for the machine it will really run on (decision 31). The Release workflow builds both images for `linux/amd64` **and** `linux/arm64`, each on a runner of its own architecture, and joins them under one tag, because the first server is an ARM VM. live gets a Docker project and ports of its own (`public-jap-live`, 5383 / 8211 / 8491 / 5436): the old ones were a copy of the private JAP's live stack, which runs on that same VM, and a shared project name would have meant a shared database volume. |
| 0.25.1 | 26 Nov 2026 | Fix JAP-2: OpenRouter's `403 Key limit exceeded` is now treated as out of credits, so a spent key stops the work without retrying instead of flooding the log. Other 403s stay retryable. |
| 0.25.0 | 26 Nov 2026 | The launch switches (launch plan stage 2, decisions D1 to D4). **No free AI**: `JAP_MONTHLY_COST_CAP_USD` is 0 and Plus no longer carries $8 of AI (`JAP_PLUS_AI_USD` is gone), so an account's AI runs on its own OpenRouter key or on credit the admin grants it in Settings > Accounts; with neither, no model is called and Jobs and Settings say to add a key or ask (`NoAiCredit`). The admin's own AI is bounded by the total. **Automatic mode is the admin's to allow**, account by account (`app_user.may_automatic`, migration `0022_launch_switches`, which moves other accounts on Automatic back to Review); a job is prepared in Review mode whenever the account is not allowed. **An invite list**: while sign-up is paused, only an address the admin added can sign up, by password or by a Google account that vouches for it, and the invite is used up. Plus stays off until real users have tried JAP. |
| 0.24.0 | 26 Nov 2026 | Ready to be shown to strangers (IDEA-11, IDEA-23, part). **Encrypted backups**: with `JAP_BACKUP_AGE_RECIPIENT` set, `pg_dump` goes through `age` on its way to disk and the server holds only the public key, so neither it nor anyone who takes the hosting account can read its own backups. **Terms of service and a privacy notice** carrying what Article 13 and the DPDP Act ask for, including Razorpay for those who pay for Plus; the page calls itself a draft until the four operator facts in `frontend/src/legal.ts` are filled in, and every claim in it is a test (`test_privacy_claims.py`). Everyone is asked to agree again (`TERMS_VERSION` 2026-11-22). **`make load-test`** builds 150 accounts and reports against fixed budgets: the first ceiling is the AI money, not the machine. **Security**: `/api/health` tells a stranger only whether it is up; dependencies pinned and hashed in `requirements.lock` (`make lock`); pip-audit, npm audit, gitleaks and Trivy in CI, Dependabot behind them; `security.txt`. |
| 0.23.0 | 22 Nov 2026 | A plan that can be paid for (IDEA-21). **Plus** is the free plan's three numbers made larger — 10 companies, 10 applications a day — and every one of them still comes from `limits_for`, so `api/boards.py`, `pipeline/apply/flow.py` and `llm/spend.py` never learn that a subscription exists. The order it resolves in is the whole policy: a number the admin set for that one account, else the plan its subscription grants, else free; and on top of either, what the owner chose for themselves, which can only lower a figure. Plus's **AI allowance is a guard, not the product**: it sits far above what 10 applications a day can spend, because an account that paid and was stopped mid-month for AI would be a support ticket and not a limit. **Checkout is a redirect** to a page Razorpay hosts (`0021_billing`), so no card detail reaches JAP, no payment script runs on its pages and the Content-Security-Policy is untouched; nothing personal is sent either, since the subscription carries only the account's id and the payer types their own details there. **The webhook** is the one route a stranger can reach, so it is applied exactly once (`UNIQUE (provider, event_id)`, inserted before it acts, in the same transaction), never backwards (an event older than the state held is recorded and dropped), and as the service, because nobody is signed in and the row belongs to someone; anything unsigned is Not Found. **Nobody is cut off on the day a payment fails**: the plan runs to the end of the period paid for and `JAP_BILLING_GRACE_DAYS` past it, since the provider is still retrying and an Indian e-mandate gives the payer a day's notice before a charge is even attempted. Cancelling stops the renewal and leaves the rest of the period alone, and deleting an account cancels the mandate first so nothing goes on charging someone who has no account. `subscription` is private data like everything else, so export and erasure already carry it. Selling is **off** (`JAP_BILLING_ENABLED=false`) until a provider is configured, and a merchant of record for outside India is still to be chosen |
| 0.22.0 | 21 Nov 2026 | Applying at scale (IDEA-15 to IDEA-19). **Side by side** (`apply-listing`): the one slot for the whole service becomes one per account under `JAP_APPLY_BROWSERS`, so people apply at the same time while their own applications still go one after another. A browser is what the limit counts, because each holds a worker. **A code for everyone** (`0019_security_code`): Greenhouse emails an 8-character code and holds the application until it is typed in, and only the admin's mailbox could be read, so every other account was told to apply by hand. Now a code is matched by **who it was addressed to** — each account gets `jap+<token>@…` and forwards to it with one mail filter — and the recipient is looked for in every header a forward might keep. Where a provider drops it, an inbound-email service can post the message to `/api/inbound/email` under `JAP_INBOUND_SECRET`, the one route no browser session reaches. And the person can always type the code in on the job itself, which is the only route on a JAP with no mailbox. The code lives on the application row for the minutes the form is open and is cleared by the same statement that marks it Applied. This ships **with** the concurrency and not after it: one slot at a time was what had been keeping the shared mailbox safe by accident. **Pacing** (`0020_pacing`): a job site sees the service, not one user, so beside each account's cap and 30-second gap there is a gap per ATS and a ceiling for everyone together, both read through functions that return a number and never a row; and Pause sending stops one account without turning it off or taking back its consent. **What each site did** with every submission — confirmed, refused, asked for a code — is recorded per ATS, because those rates are what say whether JAP is being read as a bot. **How long it takes** (`make capacity`, Settings): the Inngest middleware was already recording a duration for every step, so capacity is measured from what is there rather than guessed; the per-application total is the honest figure, since a submit still waiting on the cap returns before it opens a browser. **Your own AI key** (`0018_user_secret`, IDEA-19): paste an OpenRouter key and your work is billed to it and your JAP allowance left alone. Sealed with AES-GCM under `JAP_SECRET_KEY`, bound to the account so a row copied elsewhere will not open, and only its last four characters ever come back. `billed_to='byok'` is left out of the allowance, the shared budget and the total. **An outbound address** (IDEA-18) is the seam only: `JAP_APPLY_PROXY` is empty, so applications still leave from the server's own address until the per-site rates say otherwise |
| 0.21.0 | 20 Nov 2026 | live runs on a server instead of the Mac (PRD H1 to H8; IDEA-10 to IDEA-14). One Linux machine is up whether or not the Mac is, and nothing about local changes. **Two halves** (H2): the app image runs twice, `JAP_ROLE` apart — `app` answers `/api` and does not mount `/api/inngest` at all, `worker` runs the Inngest functions and the Playwright browser and is published nowhere, so the endpoint that runs JAP's functions is absent from the process a browser can reach rather than merely guarded. Both exist on local too, so dev reproduces live, and Phase 4 adds workers by raising a replica count. **Releases**: live builds nothing. A `v*` tag makes GitHub Actions push `public-jap-app` and `-ui` to GHCR, and `make deploy TAG=vX.Y.Z` on the server checks that tag out and pulls them; the image tag comes from the checked-out tag, so the compose files and what runs cannot drift apart, and rolling back is the same command with the tag before. The images are `linux/amd64` and starting the release stack refuses on a Mac. **The machine**: `infra/scripts/server-setup.sh` prepares a fresh Debian — Docker, a `jap` user, a firewall open only to SSH, unattended security updates, and swap, because an out-of-memory kill between pressing Submit and reading the answer is the one failure JAP cannot resolve by itself. Ollama becomes a container (the server has no GPU to use) and cloudflared joins the stack, reaching Caddy over the Docker network, so the server publishes no inbound port at all and `infra/tunnel/` is gone. **Keeping less** (IDEA-14): traces 30 days and screenshots 180, swept hourly by health-watch — files only, because an Applied application is frozen (A2) and both screens already ask the filesystem. **Hardening** (IDEA-13): a write is refused when `Sec-Fetch-Site` says it began on another site, not only when `Origin` does; Caddy sends a content security policy, HSTS and the rest; and the board reader refuses any address that is not an ATS on every hop, so a redirect cannot aim JAP at the server's metadata service. **Backups**: `make backup-pull` copies the server's newest dump to the Mac, the only copy that survives losing the hosting account |
| 0.20.0 | 20 Nov 2026 | Consent, your data back or gone, searches side by side and Google sign-in (PRD S14, S15, S16, T6, U22). **Consent** (`0015_consent`): the terms and privacy notice are ticked at sign-up and the version ticked is kept, so raising `TERMS_VERSION` asks everyone again; accounts from before are asked once on their next visit, because a consent written by a migration is one nobody gave. Every `/api` route but health and `/api/auth` now carries that tick, not only the screen. An opt-in before JAP applies in your name and a second before it does so without asking; taking the first back takes the second with it and returns the account to Review mode, and Submit reads it again at the last moment, so an attempt approved before it was withdrawn fails instead of being sent. **Your data** (`0016_erasure`): Download my data gives a zip of every private table plus the files, and Delete my account removes all of it at once, with no undo; both work even for an account that will not agree to the notice, or the gate would be a trap. `llm_call` and `log_event` outlive it with the user nulled, holding no personal content. Deleting an Applied application is still refused everywhere except inside the erasure transaction. **Searches side by side** (T6): `run-pipeline` takes a concurrency keyed on `user_id` under a `JAP_MAX_PARALLEL_RUNS` ceiling, so two people search at once and only your own search holds yours up; a board fetched within `JAP_BOARD_FRESH_MINUTES` is reused rather than fetched again, while still reading descriptions nobody had asked for yet. **Time zone** (U22): the daily search runs in each account's own zone, set beside the time in Settings. **Google sign-in** (`0017_user_identity`): OpenID Connect with PKCE beside the password, linking to an account that already exists only when Google says the address is verified, Connect and Disconnect in Settings, and the button hidden unless the `GOOGLE_` settings are filled in |
| 0.19.0 | 17 Nov 2026 | Each user's own data and open sign-up (PRD 1.18 step 2: S7, S10, S12, S13). Facts about jobs stay shared and everything about a person is private: every private table carries a `user_id`, and `board_follow` and `user_listing` hold the personal half of what sat on shared rows (migration `0011_tenancy`; existing data goes to the admin). Every route and background job works for one user and another user's id answers Not Found; Postgres repeats the check with row-level security (`0013_rls`). A company two people follow is fetched once and each description is read by the AI once; a role-scoped search stores the whole board, reading a posting uses no profile details, and Merge and Not the same job are the admin's. Anyone can create an account and confirms the address by an emailed link (`0012_email_verify`), with limits per address and per email and optional Cloudflare Turnstile. The free plan is 1 company, 1 application a day and $1 of AI a month, shown in Settings as Your plan; the admin can set any one account's own limits (`0014_account_limits`), turn an account off and pause sign-up from Settings > Accounts. Reading shared descriptions has the service's own budget and a total limit spans everything. System status, Health, backups, form tests and duplicates are the admin's. Files are written under `data/users/<user id>/` |
| 0.18.1 | 13 Nov 2026 | Fix the four settings you type rather than tick saving only when the field lost focus (JAP-6). Settings says changes save straight away, and every radio and switch does, but "Send at most N applications a day", "Only jobs with at least N% of my required skills", the daily search time and the monthly AI limit waited for a click somewhere else: Enter did nothing at all and there was no button, so a typed number looked ignored. Enter saves now, so does a Save button that appears beside the field as soon as the value differs from the saved one, Escape forgets the edit, and leaving the field still saves so nothing typed is lost. What was typed stays on screen until the save comes back, instead of showing the old value again in between |
| 0.18.0 | 13 Nov 2026 | Skills match instead of a skills filter (PRD 1.21, F5, F6, U15, U17, U18). Skills never hide a job: the Skills condition and the third Matching choice are gone, so matching is job title and location only, and the default rule is job title and location everywhere (the code fallback and the API default used to be any one of title, skills or location). Every job gets a skills match in the same SQL pass as the filters (migration `0010_skills_match`: `listing.required_hit`, `nice_hit`, `required_pct`): Required x of y with the percentage and the missing skills, Nice to have x of y, and Skills not stated when the description gave none, which is unknown and never 0. Jobs has a Skills match column that sorts, and a minimum filter (`sort=skills`, `min_skills`); the job panel lists the skills behind it. Automatic mode picks only jobs at or above a required-skills bar, 60% by default, set on Settings (`profile.auto_apply_min_skills`); the rest stay listed. A rule saved earlier with skills keeps its other conditions. |
| 0.17.1 | 13 Nov 2026 | Fix a job whose title is wider than the Job title column showing as nothing but `...` (JAP-5). The title is a button so it can be opened from the keyboard, and a button is `display: inline-flex`, which makes it an atomic inline box: `text-overflow` can shorten text but cannot cut into one. Chrome therefore dropped the whole button and drew the ellipsis in its place, so the row lost its title entirely while the side panel still showed it. The row is a flex line now and the button shortens its own text, so a long title reads "Applied AI Architect, Democrati…" |
| 0.17.0 | 13 Nov 2026 | Unfollow and re-follow (PRD 1.20, I10 to I18). Stopping following a company used to only switch its board off: its postings stayed open for ever, were never read, and kept "Reading N job descriptions" and "Searching…" on screen. Now it closes the board's open postings with the reason `unfollowed` (migration `0009_close_reason`; the other reason is `gone_from_board`), closes the jobs left with no open posting on a followed board, and nothing is deleted. Jobs with an application stay in the list with a note. No AI reading is done for an unfollowed company, queued reads included, and a search that was running cannot reopen its jobs. Following again switches the same board back on and the next search reopens the same rows, re-reading only descriptions that changed. A confirmation says how many jobs will be hidden; the search line says how many were reopened. `make close-unfollowed` closes what earlier unfollows left open |
| 0.16.2 | 13 Nov 2026 | Fix Profile claiming there is no resume for about a second on every visit. Switching tabs unmounts the page, so its resume list started empty again each time and the section drew "No resume yet. JAP needs one before it can apply.", without the skills found in the resume, until `/api/resumes` answered. On live that is roughly a second, because every call crosses the Cloudflare Tunnel, while locally it is 5ms, which is why it never showed in dev. Profile now paints the active version the store already caches and only says there is no resume once the list has really arrived; Saved answers waits the same way instead of flashing "No saved answers yet". An upload writes the new version back to the store, so the next visit paints that one and not the one before it |
| 0.16.1 | 12 Nov 2026 | Fix the foot of the sidebar: a long email address stretched the single grid column past the panel, so the line above Sign out and the Sign out button itself were drawn over the work area. The column is `minmax(0, 1fr)`, so the address is cut with an ellipsis (the full one stays in the tooltip) and the row ends where the panel does. Dropdown arrows no longer crowd the field border: Chrome pins the native arrow 4 or 5px from the edge whatever the padding is, so every select draws its own chevron at the same 10px inset as its label, which also makes selects exactly as tall as the search box beside them. The version under the logo said 0.15.0 |
| 0.16.0 | 4 Nov 2026 | Two environments instead of three (PRD H1 to H8 revised): `ENV=local\|live`, both from this one checkout, with their own env file, Docker project, database volume, data folder (`data/`, `data-live/`) and ports. `live` is the release stack behind the Cloudflare Tunnel at jap.tutorial.monster and the only one that submits or sends email; `local` never does either. Removed the test environment and the git worktrees in `~/jap-envs`, with `make env-create`, `promote`, `mark-passed` and `rollback`; a release is now `make start ENV=live`. `JAP_DATA_HOST_DIR` keeps the two data folders apart. README says plainly that JAP is a personal, single-user tool |
| 0.15.0 | 2 Nov 2026 | Logs, Health and Insights (PRD 1.19, Part A: O1 to O12, O15): JSON log lines with request, run, application and Inngest ids, scrubbed of personal data and secrets; warnings, errors and apply steps kept 30 days in `log_event`, API timings per route in `route_stat`; Docker log cap; `X-Request-ID`; Settings > Health; hourly `health-watch` with alert emails at most once a day; a timeline on each application; the Insights page; optional Sentry (`SENTRY_DSN`); `make health-check` and `make errors`; migration `0008_observability` |
| 0.14.0 | 2 Nov 2026 | Hosting with dev, test and prod (PRD 1.17, H1 to H8): every make target takes `ENV=dev\|test\|prod`; test and prod run from git worktrees in `~/jap-envs` with `infra/compose.release.yaml` (built UI behind Caddy, self-hosted Inngest, no Adminer, restart on Docker start); `make env-create`, `promote`, `mark-passed`, `rollback`, `tunnel-start/stop/status`, `mac-wake`; the UI calls `/api` on its own address; `JAP_ENV` badge; `JAP_SUBMIT_ENABLED=false` in test never submits |
| 0.13.0 | 2 Nov 2026 | Sign-in and accounts, step 1 (PRD 1.18, S1 to S9, U21). Sign-in screen before anything loads: create the first account (the admin; sign-up then closes), sign in, Forgot password with an emailed single-use 30-minute link, and the two-step code. Settings > Account: Change password, Two-step sign-in with a QR code and 8 recovery codes, Sign out and Sign out everywhere; Sign out also at the foot of the sidebar. Backend: `app_user`, `auth_session` and `password_reset` (migration 0007), scrypt hashes, a 15-minute lock after 5 wrong tries, TOTP with replay protection, HttpOnly host-only session cookies (7 days idle, 30 days at most; `__Host-` and Secure with `JAP_COOKIE_SECURE`), every `/api` route but health and `/api/auth/*` behind a session, `/api/inngest` closed to proxied requests, writes from other origins refused. `make set-password`, `make two-step-off`, `make sign-out-all`; `make form-check` now runs inside the app container |
| 0.12.0 | 31 Oct 2026 | Greenhouse emailed security code (PRD 1.11, A5): when the form asks for the code it emailed, JAP reads it from its own mailbox over IMAP (`IMAP_HOST`, `IMAP_PORT`, `IMAP_SSL`, same login as SMTP) after a Gmail filter forwards it there, using only Greenhouse emails that arrive after Submit and waiting up to 3 minutes; types it into the boxes and presses Submit once more; no code, nowhere to type it or a code the site refuses means nothing was sent and the job becomes Apply yourself; `make code-mail-check`; Greenhouse security codes section |
| 0.11.2 | 31 Oct 2026 | Apply fixes from the first real Automatic runs. Greenhouse: a combobox counts as filled when it changed from the fresh page (the phone Country picker shows only "+91"), values are read back after a short settle, a phone the page reformats still matches, and a field that won't keep its value is named with what the page shows. Ashby: Yes/No questions made of buttons are read as a choice (answer bank or Needs input) and filled by clicking the button; the page's own error text after Submit is in the error, and a "required" or spam-check error counts as not sent. "Successfully submitted" wording is taken as a confirmation. Greenhouse's emailed security code step is recognised and reported as not sent, to apply yourself |
| 0.11.1 | 31 Oct 2026 | Fix "OpenRouter 402" on drafted answers: every model call now sets `max_tokens` (about 3 characters a token plus room for the JSON for an answer, a fixed cap per purpose otherwise) instead of reserving the model's whole 64,000-token output against the credits; a 402 shows as "OpenRouter is out of credits" without the key link, stops further drafts on the same form, fails the cover letter without a retry and does not retry posting extraction or resume parsing; a reply cut off at the cap is reported as such |
| 0.11.0 | 31 Oct 2026 | Email from any SMTP mailbox (PRD 1.10, E4): `SMTP_USERNAME` and `SMTP_PASSWORD` with GoDaddy Professional Email as the default server (`smtpout.secureserver.net`, 465, SSL), Gmail with an app password as the alternative, old `GMAIL_*` settings still read; `make email-test`; Sending email section |
| 0.10.0 | 30 Oct 2026 | New design (PRD 1.5, mockup v0.5). Sidebar with Jobs, Profile, Job preferences and Settings in place of the Dashboard and My profile tabs; Jobs with a status strip, search first, Job title, Location, Work mode, Posted and Fits on filters, sortable columns, rows per page and page numbers, tick-to-Apply and Hide with Undo, a one-line duplicates bar and an AI limit banner; one job panel whose actions follow the status (Apply, Save and continue, Send application, Try again, Apply yourself, Undo hide) with Why it fits and Not the same job; Find new jobs with an arrow for some job titles and Also apply; Job preferences with office cities and On-site/Hybrid ticks, remote jobs as none, your countries or all (`profile.remote_any`, migration 0006), three Matching choices (a new profile starts with job title and location), and a save bar that counts the jobs that will fit; Settings with Applying, Daily search, Search history, AI usage and System status; contact-only saves start no search; `GET /api/listings` takes sort, dir, work_mode, posted_days and status=active, and search covers locations; while testing: a / tooltip on the search box, the last search line coloured by state, and borderline duplicates settled by the AI instead of asking (no Merge list; Not the same job stays) |
| 0.9.2 | 30 Oct 2026 | Fix: Approve on Greenhouse job-boards pages left every field empty. Submit waits for the page to settle, reads every value back and fills again what the page cleared, and stops before Submit (nothing sent) when a field still won't keep its value; dropdowns built from a text input (comboboxes) are read as selects with their options and filled by picking the option; a form that refuses the submission is reported as not sent; Retry after a Submit whose outcome is unknown asks you to check the employer's site first |
| 0.9.1 | 30 Oct 2026 | Fix: Apply now didn't draft free-text answers. The answer prompt (now `answer.v2`) asks for JSON like every other prompt, `llm.call()` accepts JSON in a code fence or a sentence and logs a reply that isn't JSON as an error, a draft the writer model can't make shows as "JAP couldn't draft an answer" with the reason on Needs input (with a text box to write your own) and as "answers not drafted" on the last run line |
| 0.9.0 | 29 Oct 2026 | Phase 8: Automatic mode and hardening. Review/Automatic switch and Daily cap on the Runs card, jobs with an unclear work mode held at Ready for review with the reason (A3), Daily run finds and applies in Automatic mode, "daily cap reached" and "spend cap reached" on the last run line, spend cap set on My profile (AI spend card), screenshot kept when a form can't be read, alert emails for failed runs, boards, applications and form tests (notify-failure), daily pg_dump backup (daily-backup, 14 days kept), weekly live form test per ATS (form-check), Backups and form tests on the Status card, dedup QA set of 106 labelled pairs (`make qa`) and the bracket fix it led to, `make form-check`, `make help` fixed when `.env` exists |
| 0.8.0 | 29 Oct 2026 | Phase 7: cover letters. Written only for a mandatory cover letter field (`cover_letter` prompt, as its own `cover-letter` step), claim check against the resume (`claim_check` prompt plus code checks for quotes, length, company and role, numbers), one rewrite, Needs input after two failures with your own letter accepted, text or PDF delivery, editable letter in Ready for review, letter and PDF in What was sent and attached to the email |
| 0.7.1 | 29 Oct 2026 | Match rule fix: the rule in words, a warning for rows that can't narrow the list, one-click rules (Any one, Role and Location, Role and Skills, All three), per-condition counts in the preview, and locations typed with their region ("Bangalore, India") match by city |
| 0.7.0 | 29 Oct 2026 | Phase 6: Apply in Review mode. Apply now and Skip in the job panel, apply-listing (JD snapshot, Playwright form reader, contact fields from My profile by code, resume upload, answer bank, drafted answers for required free text), Needs input with answers saved to the answer bank, Ready for review with every answer editable, Approve and submit (daily cap, 30 s gap, Submit pressed at most once), confirmation screenshot and trace, What was sent with the frozen JD, "Applied: Role at Company" email, Find and apply in the Run dialog, apply counts on the last run line, Retry for Failed; README history row for 0.6.0 moved here from the services table |
| 0.6.0 | 29 Oct 2026 | Phase 5: Run dialog with role scope, Daily run switch and time (minute cron in `JAP_TZ`), background run after a profile save, run after accepting resume skills, one run at a time with repeats merged into the queued run, Runs card with last run line, run in progress and queued run |
| 0.5.0 | 29 Oct 2026 | Phase 4: match rule as one SQL query (Role, Skills, Location, Remote regions, work mode, exclusions), re-filter on profile save and after every run, match preview on My profile, Totals and Jobs by role, filter bar (role, location, status, matched condition), matched-condition tags, Globex Demo jobs in `make demo` |
| 0.4.0 | 29 Oct 2026 | Phase 3: canonical company and role, dedup into listings (requisition ID, exact and near match), Possible duplicates with Merge and Keep apart, Merge and Split in the job panel remembered across runs, merged count on the last run line, `make demo` |
| 0.3.0 | 29 Oct 2026 | Phase 2: Greenhouse, Lever and Ashby adapters, board detection from a URL or name, Find only runs (run-pipeline, fetch-board, enrich-posting), extraction cached by description hash, Closed postings, job list with the JD side panel |
| 0.2.2 | 29 Oct 2026 | My profile: "No unsaved changes" next to a disabled Save, an inline hint when no work mode is ticked, and work modes compared as a set |
| 0.2.1 | 29 Oct 2026 | Writer model is `anthropic/claude-sonnet-4.5` (normal calls); OpenRouter only takes `:batch` ids through its batch service |
| 0.2.0 | 29 Oct 2026 | Phase 1: full schema (0001_initial), My profile, resume upload and parsing, redact module, model spend log and $2 cap, Companies to watch, answer bank |
| 0.1.2 | 29 Oct 2026 | Inngest host port 8290, since another Inngest dev server also takes 8289 |
| 0.1.1 | 29 Oct 2026 | Host ports set in `.env`; API on 8001 and Inngest on 8289 by default |
| 0.1.0 | 29 Oct 2026 | Phase 0: repo layout, Docker Compose (ui, app, inngest, db, adminer), Makefile, FastAPI health and Inngest endpoint, status page, CI |
