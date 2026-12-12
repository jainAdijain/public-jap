# Bugs and issues

One serial list. A number is assigned when the defect is first reported, never changes and is
never reused, so `JAP-2` means the same thing in a commit subject, a branch name and a
conversation six weeks later. Aditya decides whether something is a **Bug** (JAP does the
wrong thing) or an **Issue** (JAP does what it was built to do, and that is the problem); the
number does not encode which, because that judgement can change and the number must not.

The `JAP-` prefix is there because commit subjects already carry GitHub PR numbers in the same
shape — `Fix OpenRouter 402 (v0.11.1) ... (#13)` — and GitHub turns a bare `#2` into a link to
pull request 2.

Status is `Open`, `Fixed (vX.Y.Z)` or `Closed` with the reason. Entries are closed in the same
commit that fixes them.

| Id | Type | Status | What |
| --- | --- | --- | --- |
| [JAP-1](#jap-1--bug--profile-flashed-no-resume-yet-on-every-visit) | Bug | Fixed (v0.16.2) | Profile flashed "No resume yet" for a second on every visit |
| [JAP-2](#jap-2--bug--a-spent-openrouter-key-is-retried-until-it-fills-the-log) | Bug | Fixed (v0.25.1) | A spent OpenRouter key is retried until it fills the log |
| [JAP-3](#jap-3--bug--the-skills-matching-preset-can-never-match-with-an-empty-required-list) | Bug | Open | The skills matching preset can never match with an empty Required list |
| [JAP-4](#jap-4--issue--jap_env-still-says-dev-and-prod-after-the-locallive-rename) | Issue | Open | `JAP_ENV` still says `dev` and `prod` after the local/live rename |
| [JAP-5](#jap-5--bug--a-job-title-wider-than-its-column-showed-as-nothing-but) | Bug | Fixed (v0.17.1) | A job title wider than its column showed as nothing but `...` |
| [JAP-6](#jap-6--bug--settings-you-type-saved-only-when-the-field-lost-focus) | Bug | Fixed (v0.18.1) | Settings you type saved only when the field lost focus |
| [JAP-7](#jap-7--issue--the-phase-4-screens-have-not-been-looked-at) | Issue | Open | The Phase 4 screens have not been looked at |
| [JAP-8](#jap-8--bug--make-backup-envlive-was-refused-at-lives-backups-folder) | Bug | Fixed (v0.30.1) | `make backup ENV=live` was refused at live's backups folder |
| [JAP-9](#jap-9--bug--a-request-the-guard-refused-left-no-log-line-and-no-request-id) | Bug | Fixed (next release) | A request the guard refused left no log line and no request id |

---

## JAP-1 — Bug — Profile flashed "No resume yet" on every visit

**Status:** Fixed (v0.16.2), commit `41dac3f`. Reported 13 Nov 2026.

Switching to Profile from any other tab drew "No resume yet. JAP needs one before it can
apply.", with the skills found in the resume missing, for about a second before the real
resume appeared. Worse than a blank: it asserted JAP could not apply and offered a primary
"Upload resume" button for a problem that did not exist.

`App.tsx` renders pages with `{view === 'profile' && <ProfilePage />}`, so leaving the tab
unmounts the page and all of its state. `ResumeSection` held the resume list in that state,
starting at `[]` and refetching on mount, with no loading state — so "empty" and "not known
yet" rendered the same, and the code picked the alarming reading. Meanwhile the store already
cached the active version in `store.resume` and `JobsPage` was already using it.

Only visible on live because `/api/resumes` takes ~0.9s through the Cloudflare Tunnel against
~5ms locally. The same bug was there in dev, on screen for one frame.

Fixed by making the list `Resume[] | null` (`null` = not known yet, distinct from empty),
painting the store's cached active version until the list arrives, and saying there is no
resume only once the list has really answered. Saved answers had the identical flash and got
the same guard. An upload now writes the new version back to the store (`setResume`) so the
cache cannot go stale.

---

## JAP-2 — Bug — A spent OpenRouter key is retried until it fills the log

**Status:** Fixed (v0.25.1): a 403 whose message says the limit is exceeded is now `OutOfCredits`. Found 12 Nov 2026 while tracing 954 errors on Settings.

When the OpenRouter key hits its credit limit the API answers `403 Key limit exceeded (total
limit)`. That is permanent — no amount of retrying helps — but JAP treats it as a transient
failure and retries it everywhere, at once:

- 944 `enrich-posting` runs failed in a single hour, each burning its full `retries=2`
- every exhausted run returns `POST /api/inngest 500`, logged at error level
- 3,699 error rows and 15,061 warnings accumulated on live; Settings showed 954 in 24h
- alert emails fire, because the threshold is 10 errors an hour

`backend/llm/client.py` maps only **402** to `OutOfCredits`, the error that callers treat as
fatal. A 403 falls through to a generic `ModelCallError`, and `extract_step` in
`backend/functions/enrich_posting.py` only converts `SpendCapReached`, `MissingApiKey`,
`OutOfCredits` and `PersonalDataBlocked` into `NonRetriableError`. The file's own docstring
says "a spend cap, a missing key or a blocked request stops this posting without retrying" — a
spent key belongs in that list.

Fix: map a 403 whose message says the limit is exceeded onto `OutOfCredits`, matching on the
message so genuine 403s (moderation, content policy) stay retryable. Needs a test.

Not the same thing as the key being out of credits, which is operational and fixed by raising
the limit at openrouter.ai/settings/keys. This entry is about the retry storm it causes.

---

## JAP-3 — Bug — The skills matching preset can never match with an empty Required list

**Status:** Open. Found 12 Nov 2026.

The Matching preset "Job title and location fit, and it asks for your required skills" stays
selectable when the Required skills list is empty, and then matches nothing at all, silently.

The condition is `cardinality(:must) > 0 AND l.skills @> :must` in
`backend/pipeline/matching.py`. With an empty list the first half is false, so the skills leg
is false for every job forever. Emptying the Required box does not switch the condition off,
it makes it unanswerable — which reads as "JAP is broken", because Jobs goes to zero with no
explanation anywhere on the page.

Fix: warn on that radio when `must_have_skills` is empty, in the spirit of the existing work
mode readback ("Tick On-site or Hybrid, or show remote jobs: as it is, no job can show."),
which already handles the equivalent dead end for work modes. `PreferencesPage.tsx`.

---

## JAP-4 — Issue — `JAP_ENV` still says `dev` and `prod` after the local/live rename

**Status:** Open. Noticed 12 Nov 2026.

v0.16.0 renamed the environments to `local` and `live` everywhere in the docs and the
Makefile, but the value of `JAP_ENV` was left behind: the local stack reports `dev` and the
live stack reports `prod`. It shows in the header badge, in every log line's `env` field, and
in `/api/health`.

The badge logic in `App.tsx` hides the badge when `health.env === 'prod'`, so renaming the
value to `live` without touching that condition would start showing a badge on the live site.
Both need changing together, and the log and alert text should be read through for the old
words at the same time.

---

## JAP-5 — Bug — A job title wider than its column showed as nothing but `...`

**Status:** Fixed (v0.17.1). Reported 13 Nov 2026, seen on live.

Rows in the Jobs list whose title was wider than the Job title column drew the dot and then
`...` and nothing else — the title was gone, while the side panel showed it in full. Short
titles in the same list were fine, which made it look like bad data for particular jobs.

Not data: every `title_display` on live was clean (no leading whitespace, nothing empty, four
starting with punctuation and all of those deliberate, such as `.NET Engineer`). It was
layout.

The title is wrapped in a `<button>` so a row can be opened from the keyboard, and the global
rule `button, .btn { display: inline-flex }` makes that button an **atomic inline-level box**.
`text-overflow: ellipsis` on the surrounding `.t-title` can shorten *text* in a line box, but
it cannot cut into an atomic box: when the button did not fit, Chrome dropped the whole box
and painted the ellipsis in its place.

The unseen dot decides which of two wrong renderings you get, which is why it reproduced on
live and not at first locally. With the dot present something on the line fits, so Chrome
paints the ellipsis after it and the row reads `• ...`. With no dot the button is first on the
line and Chrome hard-clips it instead, cutting the title mid-word with no ellipsis. Both are
wrong; the dot only changes how.

Fixed in `styles.css` by making `.t-title` a flex line with `min-width: 0` and the button
`display: block` with its own `overflow: hidden; text-overflow: ellipsis`, so the button
shrinks to the column and shortens its own text. Checked at 700, 900, 1150, 1400 and 1800px
wide: the button never exceeds the cell and truncates only when it has to.

---

## JAP-6 — Bug — Settings you type saved only when the field lost focus

**Status:** Fixed (v0.18.1). Reported 13 Nov 2026, seen on live.

Settings says "Changes save straight away" at the top, and every radio and switch on the page
does exactly that. The four fields you *type* did not: they saved on blur only, so the way to
apply a number was to click somewhere else on the page. There was no Save button, and Enter —
the usual way to say "apply what I typed" — did nothing whatever.

Measured before the fix, typing in the monthly AI limit:

| action | PATCH /api/profile sent | Save button on page |
| --- | --- | --- |
| typed `7.5` | 0 | 0, none exists |
| pressed Enter | 0 | 0 |
| clicked outside | 1 | — |

The four: "Send at most N applications a day" and "Only jobs with at least N% of my required
skills" (both under JAP applies for me), the daily search time, and the monthly AI limit. Each
had its own copy of the same local-state-plus-onBlur code in `SettingsPage.tsx`.

Fixed with one small `Typed` component in that file, used by all four. Enter commits, so does
a Save button that appears beside the field the moment the value differs from the saved one,
Escape forgets the edit, and blur still commits so nothing typed is lost. The button suppresses
mousedown, or the blur would fire first and take the button away before the click landed. What
was typed stays on screen until the save returns, instead of flicking back to the old value in
between on a slow connection — the JAP-1 fault in miniature.

## JAP-7 — Issue — The Phase 4 screens have not been looked at

**Status:** Open. Reported 22 Nov 2026, after v0.22.0 merged.

Everything Phase 4 added to the UI shipped without anyone seeing it rendered. There is no UI
test runner in this repository on purpose, so `npm run lint` and `tsc -b && vite build` are
the whole automated check, and both say only that it compiles. CI was green on all of it.

That gap is not theoretical. Reading `styles.css` afterwards found two real faults that every
automated check had passed, both fixed in `6afc691`:

- the security code box asked for `note-box attn`, and `.attn` exists only as
  `.strip button.attn .n`, so the one element a person has minutes to act on rendered with no
  emphasis at all;
- both admin tables are `table.hist`, which carries `min-width: 760px`, and neither was
  wrapped in `.table-scroll` the way every other use of it is, inside a grid column narrower
  than that.

Two found by reading one stylesheet is reason to think a pass with eyes would find more,
especially layout at narrow widths.

What still wants looking at, and what each needs before it will appear:

| Screen | Who sees it | How to reach it |
| --- | --- | --- |
| Security code box, in the job panel | everyone | hardest, and the one most worth checking |
| Pause sending, Settings > Applying | everyone | always there |
| Forwarding address, Settings > Applying | everyone | hidden unless `SMTP_USERNAME` is set |
| Your own OpenRouter key, Settings > Your plan | everyone | hidden unless `JAP_SECRET_KEY` is set |
| How long applying takes, System > Capacity | admin | always there; shows its empty state with no data |
| What each site did with them, System > Capacity | admin | needs real `apply.outcome` rows, so real submissions |

A card that hides itself when its setting is unset is behaving correctly, not failing.

The code box only shows while an application is `applying` **and** the site has asked, which
no fake form produces. Force it rather than waiting for a real Greenhouse code:

```sql
UPDATE application SET status = 'applying', code_wanted_at = now() WHERE id = '<app-id>';
```

then open that job. Nothing was sent; the row is only pretending to wait.

Do this on the VM, not the Mac, which has not the memory to run a stack any more
(`make vm-sync`, then `make start` there, then `make vm-tunnel`).

## JAP-8 — Bug — make backup ENV=live was refused at live's backups folder

**Status:** Fixed (v0.30.1). Found 29 Nov 2026, deploying v0.30.0.

The backup before the v0.30.0 deploy failed with "Permission denied". `infra/scripts/backup.sh`
ran `pg_dump` in the db container and wrote the gzip from the host, as the login user, into
`data-live/backups`. That folder is created and written by the daily backup inside the app
container, as root, so the host user could not write to it. Writing the dump anywhere else
worked, but `backup.sh` never encrypted, so that copy sat on the server in the clear while
every daily dump beside it is `.sql.gz.age` (IDEA-11). That is how the v0.30.0 backup was
taken: a clear dump in the login user's home folder.

Fix: `backup.sh` now runs `python -m pipeline.backup` in the app container, the same
`run_backup` the daily backup and **Back up now** use. The dump lands in the folder the
container owns, with the same name, encryption and 14-day pruning, and Health lists it.
Proved by `test_hardening.py::test_make_backup_writes_the_daily_backups_file_from_inside_the_app_container`.
On live since v0.30.1 (30 Nov 2026): the first run wrote `jap-20261130-112138.sql.gz.age` into `data-live/backups`.

The clear dump from 29 Nov 2026 (`~/public-jap-live-backups/` on the server) is worth deleting
once a v0.30.1 backup exists.

## JAP-9 — Bug — A request the guard refused left no log line and no request id

**Status:** Fixed (next release; Aditya assigns the version at merge). Found 12 Dec 2026, in an
architecture walkthrough, not from a report.

Starlette runs the middleware added last as the outermost. `backend/main.py` added
`RequestLog` (`observability/http.py`) and then called `guards.install` (`auth/guards.py`), so
the guard ran outside `RequestLog`, while the comment beside `RequestLog` said it was "outermost
of ours". A request the guard refused (a write from another site by `Origin` or
`Sec-Fetch-Site`, or a proxied call to `/api/inngest`) was answered before it reached
`RequestLog`: no `http.request` log line, no `X-Request-ID` on the 403 or 404, and no count in
`route_stat`. Nothing was let through that should not have been; the refusals were only
invisible, which is the one place a probe from another site would show up.

Fix: `main.py` adds `RequestLog` after `guards.install`, so it wraps the guard, CORS and the
error handlers, and the comment says why the order matters. A refused request is logged and
counted with the route `(no route)`, since it never reached routing. Proved by
`test_observability.py::test_a_request_the_guard_refuses_is_still_logged_with_an_id`, which
fails on the old order with no `x-request-id` header.
