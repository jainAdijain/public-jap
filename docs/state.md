# State

**As of 9 Dec 2026.** Open phase: **8, tester feedback** ([plan.md](intent/plan.md)), opened by
Aditya on 30 Nov 2026 with 6b and 5b on hold (decision 40). Phase 7 (any AI provider) closed on
30 Nov 2026 (decision 39). Phase 6
was split on 29 Nov 2026: 6a (live, invite-only) is done, 6b (1.0.0) waits (decision 35).
Dev (local) runs `main`. Prod (live) runs **v0.36.0** at https://jappilot.tutorial.monster
(released 27 Nov 2026, on Aditya's ARM VM beside the private JAP, decisions 31 and 32). Update this page whenever something merges, is released, or is found broken.

v0.24.0 (PR 6, `launch`) brought encrypted backups (IDEA-11: `JAP_BACKUP_AGE_RECIPIENT` pipes
`pg_dump` through `age`, `make restore KEY=...` takes the private key); a real terms of service
and privacy notice, Razorpay named, each claim a test in `test_privacy_claims.py`, with a draft
banner until the four operator facts in `frontend/src/legal.ts` are filled in (`TERMS_VERSION`
2026-11-22); `make load-test` (the machine copes with 150 accounts, the AI money does not, see
[launch-plan.md](intent/launch-plan.md), decision D1); `/api/health` telling a stranger only up
or down; dependencies locked and hashed (`make lock`, `cryptography` 50); and pip-audit, npm
audit, gitleaks, Trivy and Dependabot in CI, with the image patched and shipped without pip so
the scan starts green.

v0.25.0 (PR 20) builds Aditya's stage 2 launch
decisions ([launch-plan.md](intent/launch-plan.md), [decisions.md](intent/decisions.md) 27 to
30): **no free AI** (`JAP_MONTHLY_COST_CAP_USD` 0, Plus without its $8; an account's AI is its
own OpenRouter key or credit the admin grants it, and with neither no model is called and the
screens say so), **Automatic mode per account** at the admin's say-so (`0022_launch_switches`),
an **invite list** that lets named addresses sign up while sign-up is paused, and Plus kept off
until real users have tried JAP. New requirements AUTH-11, APPLY-8 and BILL-6, all Proved.
v0.25.1 (PR 21) fixed JAP-2: a spent OpenRouter key stops the work instead of being retried.

## In flight

Every session updates this before it stops: branch, done, half done, next step, blockers.

**Phase 8, UI-5: one action on the front door** (branch `claude/project-thread-5j5kt2`, found by
Aditya on 15 Dec 2026, decision 51). The door showed **Sign in** at its top and **Request an
invite** in the band at once. Now every button asks for one thing, chosen by `doorAsk` in
`frontend/src/door.ts` from what the browser remembers and the sign-up setting: Open JAP
(signed in), Sign in (signed in or created an account here; the new `jap.registeredHere` flag
is set when sign-up answers, so an unconfirmed account counts), Create your account (sign-up
open, or `jap.invitedHere`, set when the admin's invite link is opened, while invites are
taken; it goes to the new `/sign-up`), otherwise Request an invite with a small "Already have
an account or an invite? Sign in" link. Sign in offers "New here? Request an invite" while
sign-up is paused, for a shared computer. The server is never asked who an address belongs to.
Proved by five new tests in `test_landing.py`; looked at in a headless browser on the dev
server with the API mocked (invite, sign-in and create doors, desktop width), not at phone
width and not on live. No version bump and no `JAP-N` on the branch: Aditya assigns them at
merge (a patch). Next: Aditya reviews, merge, release with v0.37.0 or after it.

**Phase 8, UI-5: a front door for signed-out visitors** (PR 70, merged as **v0.37.0**, asked for
by Aditya on 14 Dec 2026, decision 50). The front door is a light page at `/welcome`, where a
stranger at the bare address is sent before Sign in: what JAP does in five lines, a Jobs
preview with made-up jobs, and Request an invite, a `mailto:` to jap-admin. Sign in is at
`/sign-in`; emailed links, `#screen` addresses, the admin's `/?invite=` link and any browser
that has signed in before go straight to Sign in. Proved by `test_landing.py`, which also ties
each claim to the code or README; looked at in a headless browser with the API mocked, not on
live. v0.37.0 also carries UI-4, JOBS-10, AUTH-14 and JAP-9, merged since v0.36.0 without a
version. Next: tag v0.37.0 and release it, with `make migrate` (adds `0030` and `0031`) and a
backup first, then open the address signed out on live.

**JAP-9: refused requests are logged** (branch `claude/project-thread-teo56u`, asked for by
Aditya on 12 Dec 2026). The request guard in `auth/guards.py` ran outside `RequestLog`, so a
request it refused got no log line, no `X-Request-ID` and no `route_stat` count. `main.py` now
adds `RequestLog` last, making it the outermost middleware. Proved by
`test_observability.py::test_a_request_the_guard_refuses_is_still_logged_with_an_id`. No
version bump on the branch: Aditya assigns it at merge (a patch). Next: merge.

**Phase 8, AUTH-14: the admin console apart from job seeking** (branch
`claude/project-thread-dworqd`, asked for by Aditya on 11 Dec 2026, decision 49). One account,
two modes: `app_user.role` replaces `is_admin`, each browser's session is in member mode or
admin mode (`0031_admin_mode`), Switch to admin is one press, and admin mode lapses after
`JAP_ADMIN_IDLE_MINUTES` (30) idle. Member routes need member mode and admin routes admin
mode; every admin route is now under `/api/admin` (`/api/ops` is `/api/admin/system`,
`/api/duplicates` is `/api/admin/duplicates`, and merge and split moved there). The console at
`/admin` is a lazily loaded chunk with its own sidebar (Users, Invites, System, AI rules,
Duplicates, Feedback); the job-seeking sidebar lost Users, System and Feedback and gained
Switch to admin, and "Not the same job" moved from a job's drawer to the console's new
Duplicates page. Proved by `test_admin_mode.py`; 16 existing tests now call admin routes from a
second browser of the owner in admin mode (`admin_api`). Looked at in a headless browser on a
host stack at desktop width (member app, switch, Users, Duplicates, the switch card), not at
phone width and not on live. Not done from the plan: an Overview page, an admin action log, a
second Vite entry or admin subdomain, and turning the admin's own job-seeking exceptions
(limits, Automatic, mailbox, seeded follows) into per-account grants. No version bump on the
branch: Aditya assigns it at merge. Next: merge, `make migrate` (adds `0031`) on dev and live
with a backup first, then open `/admin` on live.

**Phase 8, JOBS-10: add a company by name** (branch `claude/project-thread-rdwbc7`, asked for
by Aditya on 10 Dec 2026, decision 48). Add a company now suggests companies from JAP's own
list as the person types (`GET /api/boards/suggest`, the database only), checks a picked one
live before following it (`/check`), and for a name not on the list asks all six job sites at
once with a few spellings and offers every board that answers (`/lookup`). The list lives in
`watched_board` (migration `0030_company_directory`: `job_count`, `listed`, origin
`directory`); a board is suggested to everyone only when it is on the starter list or two or
more accounts have followed it. `make directory` fills the starter list from
`seed/directory.txt` (about 100 well-known names). Proved by `test_directory.py`; the dropdown
was looked at in a browser on a host stack (light and dark, desktop width), not at phone width
and not against the real job sites, which this sandbox cannot reach. No version bump on the
branch: Aditya assigns it at merge. Next: merge, `make migrate`, then `make directory` on dev
and on live (it calls the real job sites; read the "Not found" names and add better spellings
to `seed/directory.txt`).

**Phase 8, UI-4: Light, Dark or System** (branch `claude/project-thread-7agtjk`, asked for by
Aditya on 9 Dec 2026, decision 47). The dark colours were already in `styles.css`, switched on
only by the device's setting, with no way to choose. Settings now opens with Appearance (Light,
Dark, System; System the default), kept per device in `localStorage` and applied before the
first paint by `frontend/public/theme-boot.js`. Found and fixed on the way: the placeholder
highlight in the notice (`.notice .todo`) fell back to a light-only yellow in dark. Proved by
`test_theme.py`; checked in a headless browser on the dev server with the API mocked (pick,
reload, second tab), not on a full stack or a phone. No version bump on the branch: Aditya
assigns it at merge. Next: merge, then look at it on a dev stack and on a phone.

**Docs and open PRs, 9 Dec 2026** (branch `claude/project-thread-a467fo`): the architecture.md fix from PR 54 (drawn up on 8 Dec while making the system maps against v0.36.0) is carried over: migrations run to `0029`, not `0027`, and the pages list names the admin's System page. The open-PR backlog was cleared the same day with Aditya's approval: Dependabot's frontend group (TypeScript 7, Vite 8, ESLint 10, failing CI) and Node 25 (not LTS) were closed, the Actions and Caddy bumps merged, and the two Playwright bumps are replaced by one PR that moves the image, the Python package and the lock together. No code change. Next step: none.

**Phase 8, UI-3: brand icons on Profile links** (branch `claude/project-thread-cj3ja7`, asked
for by Aditya on 9 Dec 2026, decision 46). Each link under Profile, Contact details, Links
starts with the logo of the site its address is on (19 sites) or a globe; a known site has no
name box and is named after the site. A website field on a job form now takes the link named
for it ("Portfolio", "Blog"), then a person's own site over a profile elsewhere. Found and
fixed on the way: the "Found in your resume" chips were buttons labelled with a person's
addresses, which the feedback trace could record when the address had no `https://`; the
Links field is now `data-no-trace`. Proved by `test_profile_links.py`; the rows were looked at
in a browser (light, dark, phone width) on a page rendering them with the real stylesheet, not
on a full stack. No version bump or JAP id on the branch: Aditya assigns them at merge. Next:
merge, then look at Profile on a dev stack with real links.

**Phase 8, the version moves to the foot of the sidebar** (branch
`claude/project-thread-x95zc9`, asked for by Aditya on 9 Dec 2026). "Version X.Y.Z" no longer
sits under "Job Application Pipeline" at the top of the sidebar; it is the last line of the
sidebar's foot, below Sign out, for every account (the System page was not chosen because only
the admin sees it). No version bump or JAP id on the branch: Aditya assigns them at merge. Next:
merge, then the four version places move together as usual.

**Phase 8, v0.36.0, AUTH-13: the admin's System page** (PR 52, merged 8 Dec
2026; tagged `v0.36.0` and deployed on live the same day, no migration, live at
`0029_forward_confirm`, health OK and the API serving 0.36.0; no backup was needed). Added to Phase 8 by Aditya on 8 Dec 2026 (decision 45). The four admin
cards at the bottom of Settings (System status, Health, AI providers, How long applying takes)
moved to a sidebar screen only the admin has, **System** (`frontend/src/pages/SystemPage.tsx`),
beside Users and separate from it, as four tabs (Status, Health, AI providers, Capacity), each
opening with a line on what it tells and what it is for. The Users page's two tabs gained the
same line. Settings now holds only an account's own settings. The red dot for "needs the admin"
moved from Settings to System in the sidebar. No route and no migration: the tabs read the
calls the cards read. Proved by `test_admin_system.py`; the four tabs and Settings without the cards were looked at in
a browser on a host stack at desktop width, with no data (not at phone width). Left out on purpose, as no data or route exists for them: an
admin action log, retrying or cancelling queued work, and a maintenance switch. The apply
tests that need Chromium could not run in this sandbox (the browser download was blocked);
nothing they cover changed. Next: Aditya looks at the System page on live; it was not opened in a browser there.

**Phase 8, v0.35.0, AUTH-12: the admin's Users page** (PR 49, merged 8 Dec
2026; deployed on live 8 Dec 2026, no migration, so no backup; `alembic current` is still
`0029_forward_confirm`). v0.35.0 also carries v0.34.0 (TEN-9) to live, with `JAP_CODE_DOMAIN`
still unset there. Added to Phase 8 by Aditya on 8 Dec 2026 (decision 44). The
Accounts card left Settings for a sidebar screen only the admin has, **Users**
(`frontend/src/pages/AdminPage.tsx`): a Users tab with one row per account, search, filters,
sorting, count tiles, a CSV, and each row's Limits, Allow auto or Stop auto, Turn off or on and
Delete (the existing `DELETE /api/admin/accounts/{id}`); an Invites tab with the sign-up switch,
the date each invite was added (now kept in the `sign_up_invites` row; older bare addresses
still read) and Copy sign-up link (`/?invite=`, which opens the create form with the address
filled in). No migration and no new route. Proved by `test_admin_users.py`; the page, both
tabs, a row's Limits and the invite link were looked at in a browser on a host stack at desktop
width (not at phone width). Left out on purpose: invite emails,
invite expiry, and an "accepted" history (an invite still leaves the list once used, so the
privacy claim on invites holds). On live, health, the served version and the migration were
checked, not the page itself. Next: Aditya opens Users on live and invites the first testers.

**Phase 8, v0.34.0, TEN-9: security codes through a code domain** (PR 44, merged; its
code reached live with v0.35.0 on 8 Dec 2026, `JAP_CODE_DOMAIN` unset there). **On hold by Aditya's choice (1 Dec 2026): codes are typed in by
hand for now.** The plan was a subdomain, `codes.tutorial.monster`, but Cloudflare adds a
subdomain to Email Routing only after the apex is onboarded, and that fails while GoDaddy's MX
records are there; deleting them would stop `jap-admin@` mail. The way forward when picked up
is a separate cheap domain on Cloudflare (operations.md). The `jap-code-mail` Worker was
created in Cloudflare with its two settings; no Email Routing was turned on. Live's Settings
(v0.33.0 and v0.34.0 without `JAP_CODE_DOMAIN`) still offers `jap-admin+<token>@` addresses,
which bounce. Added to Phase 8 by Aditya on 1
Dec 2026 (decision 43). Found on live: the GoDaddy mailbox bounces `jap-admin+<token>@`, so
every account's code address from Settings was a dead end (Aditya sent a test from Gmail; it
never arrived). Built: `JAP_CODE_DOMAIN`, so the address is `jap+<token>@<code domain>`; the
Cloudflare Email Worker in `infra/cloudflare/` that posts each message as it arrived to
`/api/inbound/email`, which now takes `raw` and parses it; Gmail's forwarding confirmation kept
on `app_user` (`0029_forward_confirm`) and shown on that account's Settings with a Done button;
the mailbox is not polled for a token on a code domain. Proved by `test_code_routes.py`; the
Worker was run once under Node against a stand-in `fetch`, never on Cloudflare. The Settings
card was built and type-checked but not looked at in a browser. Next, when picked up: a code
domain, Cloudflare set up for it, `JAP_CODE_DOMAIN` in `.env.live` (leave it unset until
then: a domain with no routing makes every address a dead end), back up and deploy, then a
real Gmail forward and a real Greenhouse code.

**Phase 8, v0.33.0, JOBS-9: three more job sites** (PR 41, merged; deployed on live 1 Dec 2026
after an encrypted backup, `alembic current` is `0028_more_ats`). Added to Phase 8 by Aditya on 1 Dec 2026 (decision 42): Workable,
SmartRecruiters and Recruitee join Greenhouse, Lever and Ashby, on for every account. One reader
each in `backend/sources/`, `<one label>.recruitee.com` on the allowed list, Recruitee salary
copied like Ashby's, three values added to the `ats` type (`0028_more_ats`), and the screens
list all six. Proved by `test_sources.py` and `test_hosting.py` against payloads shaped from the
public documentation: the sandbox could not reach the three sites, so **no feed was read live
and nothing was applied to on them**. The four `test_cover_letter.py` tests that need Chromium
could not run in this sandbox (the browser download was blocked); nothing they cover changed.
On live, health, the migration and the served version were checked; no Workable,
SmartRecruiters or Recruitee board has been followed there yet. Next: follow one real company on
each of the three on live and run a search; then run the form check (Settings) on one job from
each before anyone applies.
The privacy notice now names the six sites as where an application goes; `TERMS_VERSION` was not
raised, because the kind of recipient (the employer, through its job board) did not change.

**Phase 8, v0.32.0, UI-2: first-time setup walkthrough** (PR 38, version in PR 39; deployed on
live 30 Nov 2026 after an encrypted backup, `alembic current` is `0027_setup`). Added to Phase 8 by Aditya on
30 Nov 2026 (decision 41). A **Set up your job search** card on Jobs for new accounts: resume,
skills, job titles and locations, a company, the first search, each ticked from the account's
own data (`GET /api/setup`, `pipeline/setup.py`), each opening its screen with the section lit
up and a Back to setup bar; done or skipped is stored on `app_user` (`0027_setup`), and
accounts that already had a resume or a company are marked `before`. "First company" is held
while the card shows and replaced by "Was setting up clear?" when it is finished. Proved by
`test_setup.py`; the card and bar looked at in a browser on a host stack at desktop and phone
width. On live, health, the migration and the served version were checked, not the card itself.
Next: walk through the card on live with a new test account.

**Phase 8, v0.31.0: tester feedback** (PR 36, merged; deployed on live 30 Nov 2026 after an
encrypted backup, `alembic current` is `0026_feedback`). Built in one PR: the Send feedback button in the sidebar (FB-1), one
short question after a first step done this week (FB-2), the recommend check-in from a week
old (FB-3), and the admin's Feedback page with each entry's account, screen, version, trace and
recent error ids (FB-4), on a new private table `feedback` (`0026_feedback`). All four Proved by
tests; the button, a check-in, the dialog and the admin page were looked at in a browser on a
dev stack at desktop and phone width; on live only the served code was checked for the
version, not the screens. Next: invite the first testers, and close the phase once Aditya has
read their entries on the live Feedback page.

**v0.30.1, JAP-8** (PR 32, deployed on live 30 Nov 2026): `make backup` runs the daily backup's code in the app container, because on live the host user was refused at the root-owned `data-live/backups` and a dump from the host was never encrypted. On live it now writes `.sql.gz.age` beside the nightly dumps. The clear dump from 29 Nov 2026 is still in the login user's home folder on the server, for Aditya to delete.

**Phase 7 is done** (closed by Aditya on 30 Nov 2026, decision 39) **and on live.** v0.30.0 was deployed on 29 Nov 2026 (migrations `0023` to `0025`, `alembic current` is `0025_ai_rules`), and v0.30.1 on 30 Nov. The backup before v0.30.0 had to go to the login user's home folder in the clear (JAP-8). No real provider key has been tried yet: Aditya has no keys from other providers, so trying keys from three providers on live moved to Phase 6b's exit test, for real users. No phase is open until Aditya opens one.

**Phase 7, PR 4 of 4 is merged** (PR 31, v0.30.0): the admin allows or blocks a provider or one model, for one account or everyone, with a note (`0025_ai_rules`, `llm/rules.py`, Settings > AI providers, BILL-9, decision 38). A blocked provider is greyed out with the reason, and an account already on it has its AI stop with that sentence on Settings, Jobs and at the step. Health shows guard passes and stops per provider for 7 days (PRIV-4). Proved by tests; the new Settings card and Jobs banner were not looked at in a browser. With this every Phase 7 requirement is Proved.

**Phase 7, PR 3 of 4 is merged** (PR 30, v0.29.0): the Anthropic adapter. A Claude key works like any other, spoken to in Anthropic's Messages format with the reply held to the schema by structured outputs, not the forced tool call the plan said, which current Claude models refuse (decision 37). On by default. Proved against a stand-in, never against Anthropic itself. 

**Phase 7, PR 2 of 4 is merged** (PR 29, v0.28.0, not deployed: live is on v0.26.0): a key for OpenAI, Google Gemini or xAI as well as OpenRouter, with DeepSeek, Mistral, Groq, Together and Other built but off until the admin lists them (decision 36); each checked on its own provider, models from its own list, a Test button (`0024_any_provider`, BILL-8, Proved against stand-ins). Never run against a real provider. The privacy notice gained a paragraph on own-key providers, and `TERMS_VERSION` was not raised: that is Aditya's call.

**Phase 7, PR 1 of 4 is merged** (PR 27, v0.27.0, merged but not deployed: live is on v0.26.0): an OpenRouter key is
checked with OpenRouter before it is saved, an account with its own key picks its reading and
writing models from that key's list (`0023_own_models_and_guard`), and every `llm_call` row
records that the guard ran (BILL-3 widened, BILL-7, PRIV-4, all Proved against a stand-in for
OpenRouter). Not yet tried against OpenRouter itself, and the Settings card not looked at in a
browser. Next: PR 2, the provider registry and the OpenAI-style adapter
([phase-7-any-provider.md](intent/phase-7-any-provider.md)).

v0.26.0 (UI-1, decision 34), deployed on live 29 Nov 2026: the browser tab says JAP
with a paper-plane icon, each signed-in screen names itself in the tab with the count of
jobs that need you, and a shared link previews with a picture. The sidebar
still shows the old `JAP` mark: bringing it in line is a small follow-up if Aditya wants it.

**Live is released.** v0.35.0 runs at https://jappilot.tutorial.monster (decision 32) on the ARM VM
beside the private JAP, as Docker project `public-jap-live`, first deployed 27 Nov 2026 (v0.25.3)
updated to v0.26.0 and v0.30.0 on 29 Nov 2026, v0.30.1, v0.31.0 and v0.32.0 on 30 Nov 2026, v0.33.0 on 1 Dec 2026, and v0.35.0 on 8 Dec 2026. Every service
is healthy, the tunnel is connected, Caddy sends the CSP and HSTS headers, the admin account
exists and sign-up is paused (checked from outside). The first deploy and the rehearsal before
it are in [operations.md](structure/operations.md).

**Stage 3 is done** (1 Dec 2026). The live restore drill passed on 29 Nov 2026: dumps are encrypted from then on (the three
earlier daily dumps were not, and age out after 14 days). The address moved from
jobs.tutorial.monster to jappilot.tutorial.monster the same day (decision 32). `make llm-check` and `make ollama-check` passed on live on 29 Nov,
run by an agent inside a live window (decision 33). **Live's mailbox** is
`jap-admin@tutorial.monster` on GoDaddy (a new Gmail account could not get an app password),
shared with the private JAP: `make email-test` and `make code-mail-check` passed on 1 Dec and
the test email arrived. GoDaddy **refuses plus-addresses** (`jap-admin+test@` bounced), so the
per-account code address in Settings cannot receive mail on this mailbox: until automatic
codes come through a separate code domain on Cloudflare (TEN-9; it cannot be a subdomain of the GoDaddy domain), a tester types a security
code into JAP by hand. Next: invite the first people (stages 4 and 5). The rehearsal stack `jap-rehearsal` still runs
on the VM and can be taken down.

Still Aditya's: read the final terms wording so `TERMS_VERSION` can be raised once, and move
the PRD files into `docs/intent/sources/`. Plus's prerequisites (postal address, refund page,
GST, Razorpay live) wait until he decides to sell it.

## Never verified for real

What the tests cover is broad (about 440 backend tests, strict mypy, UI lint and build). What
has **never** been exercised end to end, as recorded in the PRs:

| Thing | Status |
| --- | --- |
| Release workflow (`.github/workflows/release.yml`) | Ran for `v0.25.2`: both images, amd64 and arm64, in GHCR |
| `make deploy`, `infra/scripts/server-setup.sh`, the release overlay started for real | `make deploy` ran for v0.25.3 (27 Nov 2026), v0.26.0, v0.30.0 (29 Nov 2026), v0.30.1 and v0.31.0 (30 Nov 2026) on live; `server-setup.sh` never run (the VM is shared) |
| Content-Security-Policy from Caddy in a real browser | Never checked (sign-up page with Turnstile is the one to check) |
| Google sign-in against Google | Never: no OAuth client yet, tested against a stand-in |
| Razorpay checkout and webhook against Razorpay | Never: tested with Razorpay replaced in memory |
| A real mailbox forward of a Greenhouse code; an inbound-email provider | Never. The plus-address forward was tried on live on 1 Dec 2026 and bounced at GoDaddy, which is what TEN-9 answers; the code domain and its Worker are not yet set up |
| `make capacity` on real applications | Only the empty case |
| The Phase 4 screens in a browser | Not looked at (JAP-7) |
| Restoring a backup | Drilled on the v0.25.2 rehearsal stack (31 tables identical) and on live (29 Nov 2026) |

Whether a live stack is running today, and on which version, is not visible from the
repository. Day-to-day Docker stacks run on a VM (`make vm-sync`), because the Mac no longer
has the memory (`AGENTS.md`, Stacks on a VM).

## Known broken

From [bugs.md](bugs.md) (read it for the write-ups):

| Id | What | Matters for launch? |
| --- | --- | --- |
| JAP-3 | The skills Matching preset could never match with no required skills | Probably obsolete: skills stopped filtering in v0.18.0. Check and close |
| JAP-4 | `JAP_ENV` still says `dev` and `prod` after the local/live rename | No, cosmetic |
| JAP-7 | The Phase 4 screens have not been looked at | Yes: look before strangers do |

## Open ideas that touch the launch

IDEA-9 (invites, part built in v0.25.0), IDEA-18 (outbound address per user, seam only), IDEA-20
(Automatic mode, decided for the launch), IDEA-25 (a person's own AI subscription), IDEA-26
(AI credit a person can buy), IDEA-22 (browser extension), IDEA-23 (launch review, part built in v0.24.0),
IDEA-24 (Devin cloud blueprint). See [ideas.md](ideas.md).

## Drift between documents

- **The PRD is behind the code** on three points (recorded in PR 2): Google sign-in is built
  (PRD: not now), sign-up is open with an invite list for while it is paused (PRD:
  invite-only at first), and since v0.25.0 there is no free AI allowance at all (PRD: $2). Phase 2 to 5 ids (`S14`, `S15`, `S16`, `T6`, `U22`) were proposed in PR 2 and
  paid plans have no PRD id yet (cited as IDEA-21).
- **`AGENTS.md`** used to say new routers go in the `current_user` loop; the code's loop uses
  `agreed_user` (signed in and agreed to the current notice). Corrected with this folder.
- **Versions** are still edited by hand in four files (`AGENTS.md`, Releases), while decision 25
  says they come from git tags only (OPS-5, a gap). Until that is built, the four-file bump stays
  the rule.
- **Environment names**: the framework says dev and prod; this repo says local and live. They are
  the same two environments ([glossary.md](glossary.md)); `JAP_ENV` still says `dev` and `prod`
  (JAP-4).
- **The private documents** may still sit in `docs/private/` on the Mac; their place is now
  `docs/intent/sources/`. Both are gitignored.
