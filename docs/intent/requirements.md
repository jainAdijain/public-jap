# Requirements

Every requirement public-jap holds itself to, with an id named after its area. The PRD is the
source of truth but is private (`docs/intent/sources/`), so this page is its public summary;
where an id like `S14` or `A2` appears under Source, it is the PRD's own id. Where there is no PRD
id yet the source is the `IDEA-N`, a decision in [decisions.md](decisions.md) or the version that
built it.

Rules for this page:

- An id is never reused or renumbered. A requirement that is dropped stays, marked **Dropped**.
- A new requirement gets the next number in its area, a row in
  [traceability.md](../behaviour/traceability.md) in the same pull request, and a phase in
  [plan.md](plan.md).
- Phase 0 is single-user JAP before the fork; everything since is in [plan.md](plan.md).

Areas: `AUTH` accounts and sign-in, `TEN` one user's data kept from another's, `CONSENT`
agreements, `DATA` a person's data back or gone, `PRIV` models and logs, `JOBS` fetching, dedup,
matching and searches, `APPLY` applying, `BILL` limits, AI budgets and paying, `OPS` running it,
`UI` the site in a browser, `FB` what testers tell the admin.

## Accounts and sign-in

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| AUTH-1 | Anyone can sign up; every account after the first confirms its address by an emailed single-use link, and the answer is the same whether or not the address is taken | PRD 1.18 | 1 | feature |
| AUTH-2 | The first account is the admin; `JAP_ADMIN_EMAIL` restricts it to one address | v0.13.0 | 0 | security |
| AUTH-3 | Sign-up and sign-in tries are limited per visitor and per address, and five wrong passwords lock sign-in for 15 minutes | PRD 1.18 | 1 | security |
| AUTH-4 | Sessions are HttpOnly host-only cookies that end after 7 days idle or 30 days, and can be ended everywhere | v0.13.0 | 0 | security |
| AUTH-5 | Two-step sign-in with TOTP and single-use recovery codes | v0.13.0 | 0 | security |
| AUTH-6 | A forgotten password is reset by an emailed single-use link that expires and ends other sessions | v0.13.0 | 0 | feature |
| AUTH-7 | Sign in with Google is optional, and joins an existing account only when Google says the address is verified | S16, IDEA-1 | 2 | feature |
| AUTH-8 | Every `/api` route needs a session except a listed open set, and adding to that set is a decision | AGENTS.md | 0 | security |
| AUTH-9 | A write that began on another site is refused | IDEA-13 | 3 | security |
| AUTH-10 | The admin can pause sign-up and turn an account off; a turned-off account cannot sign in and its work stops | PRD 1.18 | 1 | feature |
| AUTH-11 | While sign-up is paused, only an address on the admin's invite list can create an account, by password or by Google (which must vouch for the address); the invite is used up | launch D4, IDEA-9 | 6 | feature |
| AUTH-12 | The admin manages accounts and invites on a Users page of its own, out of Settings: a table of every account (status, joined, last sign-in, plan and limits, whose money its AI runs on, mode) with search, filters, sorting and a CSV, each row's actions, and an Invites tab with the date each address was added and a sign-up link to copy; nobody else reaches the page or any call behind it | Aditya, 8 Dec 2026 | 8 | feature |
| AUTH-13 | The admin sees how JAP is running for everyone on a System page of its own in the sidebar, apart from Users and out of Settings, so Settings is only an account's own settings: tabs for Status, Health, AI providers and Capacity, each opening with a line saying what it tells and what it is for; nobody else reaches the page or any call behind it | Aditya, 8 Dec 2026 | 8 | feature |
| AUTH-15 | Reminding unused invites and letting them lapse is the admin's: Send reminder emails one invite now with its sign-up link; a switch on the Invites tab, off until the admin turns it on, has JAP (while sign-up is paused) remind an invite unused after N days (7) and take it off the list M days (3) after a reminder, never before a reminder was sent; the tab shows when each was reminded and when it lapses | Aditya, 17 Dec 2026 | 8 | feature |
| AUTH-14 | The admin runs the service from an admin console at `/admin`, apart from the job-seeking app: every signed-in browser is in member mode (looking for jobs) or admin mode (running the service), never both; only the admin's account may switch to admin mode, with one press; member mode reaches only job-seeking routes and admin mode only `/api/admin/*`; admin mode lapses back to member mode after `JAP_ADMIN_IDLE_MINUTES` idle; the console (Users, Invites, System, AI rules, Duplicates, Feedback) has its own sidebar and look, and the job-seeking app shows no admin page or button but Switch to admin, for the admin only | Aditya, 11 Dec 2026 | 8 | security |

## One user's data kept from another's

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| TEN-1 | Every private table carries a user and a row-level security policy; with no user in scope a query returns nothing | decision 2 | 1 | security |
| TEN-2 | An id that belongs to another user answers 404 on every route, the same as one that does not exist | decision 3 | 1 | security |
| TEN-3 | Facts about jobs are shared and fetched once; each user's list is their own, and hiding, applying or unfollowing changes only theirs | decision 1 | 1 | feature |
| TEN-4 | Files are kept per user and served only through the row that owns them | PRD 1.18 | 1 | security |
| TEN-5 | Background work runs as the user whose event started it | PRD 1.18 | 1 | security |
| TEN-6 | Counts across users (pacing, the service-wide ceiling) are read as numbers, never as other people's rows | IDEA-17 | 4 | security |
| TEN-7 | A security code is matched to the account by the address it was sent to, never by "newest in the mailbox" | IDEA-16 | 4 | security |
| TEN-9 | A security code reaches JAP by itself on a mailbox that refuses plus-addresses: each account's address is on a code domain whose mail an inbound service posts to JAP, and Gmail's confirmation for that address is shown to that account only | decision 43 | 8 | feature |
| TEN-8 | The admin sees counts, dates, addresses and health, never anything a user wrote | IDEA-12 | 3 | privacy |

## Agreements

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| CONSENT-1 | The terms and privacy notice are agreed at sign-up, the version agreed is stored, and a newer notice asks again before anything else | S14 | 2 | privacy |
| CONSENT-2 | Nothing is prepared or sent until the user agrees JAP may apply in their name; taking it back stops an attempt that is waiting | S14 | 2 | privacy |
| CONSENT-3 | Automatic mode needs its own agreement, and taking back the narrower one takes it too | S14 | 2 | privacy |

## A person's data back or gone

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| DATA-1 | Download my data holds everything of mine and nothing of anyone else's, and works without agreeing to a new notice | S15 | 2 | privacy |
| DATA-2 | Delete my account takes everything of mine at once and nothing of anyone else's, needs the password and the address typed out, and stops any payment first | S15 | 2 | privacy |
| DATA-3 | Traces, screenshots and log rows are kept only for their retention period | IDEA-14 | 3 | privacy |
| DATA-4 | Every claim the privacy notice makes is a test | IDEA-23 | 6 | privacy |

## Models and logs

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| PRIV-1 | No personal data reaches a model: it is redacted, and a guard refuses any request that still carries some; contact fields are filled by code | decision 10 | 0 | privacy |
| PRIV-2 | One file talks to OpenRouter or any other AI provider, and every call is redacted, capped, logged with its cost and validated | decision 11 | 0 | security |
| PRIV-4 | Every model call records that redaction and the guard ran before it left (`llm_call.guarded`, `redactions`), and the provider client accepts only a request the guard produced; Health shows, per provider, the calls that passed the guard and those it stopped over the last 7 days | Phase 7 | 7 | privacy |
| PRIV-3 | Logs are scrubbed of emails, phones, keys, tokens and codes; answers, resumes and letters are never logged | AGENTS.md | 0 | privacy |

## Jobs: fetching, dedup, matching, searches

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| JOBS-1 | A company is followed by its Greenhouse, Lever or Ashby board URL or name, and JAP fetches nothing but those job sites, on every redirect | v0.3.0, v0.21.0 | 0 | feature |
| JOBS-2 | Postings of the same job become one listing, at 95% or better on the labelled pairs and with no wrong merge | v0.4.0 | 0 | feature |
| JOBS-3 | A user sees jobs matching their role and location rules; skills score a job and never hide it | PRD 1.21 | 0 | feature |
| JOBS-4 | Unfollowing closes a company's postings and deletes nothing; following again reopens the same rows | PRD 1.20 | 0 | feature |
| JOBS-5 | A job description is read by the model once, and only when someone following that company wants that role | v0.19.0 | 1 | cost |
| JOBS-6 | Each account's daily search runs in its own time zone | T6, IDEA-4 | 2 | feature |
| JOBS-7 | One search at a time per account; another account's search never holds it up | IDEA-2 | 2 | performance |
| JOBS-8 | A board fetched recently for anyone is reused instead of fetched again | IDEA-3 | 2 | cost |
| JOBS-9 | Every account can follow companies on Workable, SmartRecruiters and Recruitee as well as Greenhouse, Lever and Ashby, with nothing to switch on, and JAP still fetches nothing but those job sites | v0.33.0, decision 42 | 8 | feature |
| JOBS-10 | A company is added by typing its name: as the person types, JAP suggests companies from its own list (the starter list, plus boards two or more accounts follow, plus the person's own), with job site and job count, without calling a job site; a name not on the list is looked up live on all six job sites and every board that answers is offered to pick from; a picked suggestion is checked live before it is followed; and nothing in a suggestion says who else follows a company | decision 48 | 8 | feature |

## Applying

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| APPLY-1 | Review mode fills the form and stops at Ready for review; facts only the person knows go to Needs input | v0.7.0 | 0 | feature |
| APPLY-2 | Submit is pressed at most once; an unconfirmed press becomes Failed with "Submit outcome unknown", and Applied is frozen | A2 | 0 | security |
| APPLY-3 | With sending off (`JAP_SUBMIT_ENABLED=false`) nothing is ever submitted | AGENTS.md | 0 | security |
| APPLY-4 | Automatic mode applies only at or above the required-skills bar, and waits when the work mode is unclear | A3, A4 | 0 | feature |
| APPLY-5 | A cover letter is written only when the form requires one, claim-checked against the resume | v0.8.0 | 0 | feature |
| APPLY-6 | Submissions are paced: a daily cap and gap per account, a gap per job site across everyone, a service-wide daily ceiling, and Pause sending | IDEA-17 | 4 | performance |
| APPLY-7 | Applications run side by side, one browser per account under a service ceiling | IDEA-15 | 4 | performance |
| APPLY-8 | Automatic mode is the admin's to allow, account by account; without it the account is held to Review mode, and a job is prepared in Review mode whatever the profile says | launch D2, IDEA-20 | 6 | security |

## Limits, AI budgets and paying

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| BILL-1 | `limits_for` alone decides an account's limits: the admin's numbers, then the plan, then free; the owner can only lower them | decision 18 | 5a | feature |
| BILL-2 | Three AI budgets: one account at its allowance stops only itself; the service budget and the total stop the rest | decision 17 | 1 | cost |
| BILL-3 | An account's own OpenRouter key is checked with OpenRouter before it is saved (a wrong or spent key is refused with the reason and not stored), sealed to it, shown only by its last four characters, and its work is billed to it | IDEA-19, Phase 7 | 4, 7 | feature |
| BILL-4 | The payment webhook trusts only a signature over the raw body, applies each delivery once and never backwards, and is 404 with no provider | IDEA-21 | 5a | security |
| BILL-5 | Checkout is a redirect to the provider's page, refused while not selling; a failed renewal keeps the plan to period end plus grace | IDEA-21 | 5a | feature |
| BILL-7 | An account with its own key picks its reading and writing models from the models that key can use (as its provider lists them, only those that return JSON to a schema); with no choice the server's models are used, and a chosen model never runs on JAP's key or the admin's credit | Phase 7 | 7 | feature |
| BILL-8 | An account's own key can be for any provider this JAP offers (by default those whose API terms say they do not train on API data; the admin may list more in `JAP_AI_PROVIDERS`), one key at a time; each provider's key is checked on that provider, its models come from that provider's list, its requests carry no OpenRouter routing, Anthropic is spoken to in its own Messages format with the reply held to the schema, and a custom OpenAI-compatible address must be public https | Phase 7 | 7 | feature |
| BILL-9 | The admin can allow or block an AI provider, or one of its models, for one account or for everyone, with a note; an account's rule wins over everyone's, an allow can offer a provider `JAP_AI_PROVIDERS` leaves off, a blocked provider is listed greyed out with the reason, and an account already on a blocked provider or model has its AI stop with that reason on Settings, on Jobs and at the step. Only work on an account's own key is bound | Phase 7 | 7 | feature |
| BILL-6 | No plan includes AI on JAP's key: an account's AI runs on its own key or on credit the admin grants it, and with neither the model is never called and the person is told what to do | launch D1 | 6 | cost |

## Running it

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| OPS-1 | The API process does not mount `/api/inngest`; only the worker does, and it refuses proxied requests | decision 15 | 3 | security |
| OPS-2 | `/api/health` reports each dependency, and health alerts are sent once, not on every check | v0.1.0 onward | 0 | operations |
| OPS-3 | The database is dumped daily and dumps are kept 14 days; dumps are encrypted before they leave the server | IDEA-11 | 3 | operations |
| OPS-4 | A version tag is the release: CI builds the images, live builds nothing, rollback is the previous tag | decision 16 | 3 | operations |
| OPS-5 | The version comes from git tags only, read at build time; no file holds it | decision 25 | 6 | operations |

## The site in a browser

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| UI-1 | The browser tab and a shared link name the site JAP, with its own icon and preview picture; a signed-in tab names the screen and the jobs that need you | Aditya, 29 Nov 2026 | 6 | feature |
| UI-2 | A new account is walked through one setup on Jobs: upload a resume, check its skills, add job titles and locations, follow a company (one on the free plan, and it says so), then save and wait for the first search. Each step is ticked from the account's own data, opens the screen and section it is about, and resumes on any device; the card goes away for good once every step is done or the person skips it, shows once per account, never to the admin nor to an account that had already started; while a step is open the feedback questions wait | Aditya, 30 Nov 2026 | 8 | feature |
| UI-3 | Each Profile link shows the logo, in its own colour, of the site its address is on (about 20 known sites), a globe for any other and a chain link while empty; a known site needs no name box and is named after the site, another site keeps one; a website field on a job form takes the link whose name says what it asks for | Aditya, 9 Dec 2026 | 8 | feature |
| UI-4 | Settings offers Light, Dark or System for how JAP looks. System, the default, follows the device and switches with it; Light and Dark hold whatever the device says. The choice is kept on the device (every page, sign-in too, and every open tab follow it), and a page never flashes light before it turns dark | Aditya, 9 Dec 2026 | 8 | feature |
| UI-5 | The front door is at one address, `/welcome`, for everyone; a signed-out stranger who opens the site's bare address is sent there before Sign in. It says what JAP does in plain words (following companies on the six job sites, only the jobs that fit, forms filled in, answers saved for next time, nothing sent without approval, CAPTCHAs left to the person, privacy) and a button that emails jap-admin to ask for an invite. Every claim is something JAP does today. Anyone, signed in or not, can open it at `/welcome`. From the bare address only strangers are sent there: a browser that has signed in before, the admin's invite link, an emailed link and any other address go straight to Sign in | Aditya, 14 Dec 2026 | 8 | feature |

## What testers tell the admin

| Id | Requirement | Source | Phase | Kind |
| --- | --- | --- | --- | --- |
| FB-1 | A Feedback button is in the sidebar on every signed-in screen; it takes a few words and an optional tag (something broke, an idea, I like this) | Aditya, 30 Nov 2026 | 8 | feature |
| FB-2 | After a first step done in the last week (first company followed, or setup finished in its place for an account that took the setup walkthrough of UI-2; first AI draft; first application sent) one short question is asked, once per account on any device, at most one pop-up a day, and only once nothing is open, no field has the cursor, no search runs and the person has paused; closing it counts as answered; the admin is never asked | Aditya, 30 Nov 2026 | 8 | feature |
| FB-3 | Once an account is a week old it is asked how likely it is to recommend JAP (0 to 10, with an optional reason): weekly for its first five weeks, every 30 days after; skipping counts as answered | Aditya, 30 Nov 2026 | 8 | feature |
| FB-4 | The admin's Feedback page lists every answered entry, newest first, filtered by kind, state and account, each with the account, screen, version, the trace of screens, presses and changing API calls just before (no typed text, no query strings, no ids, scrubbed again on the server) and the request ids of that account's own errors in the 15 minutes before; entries are marked new, read or done; the check-in's weekly average and recommend score are shown. Only the admin reaches it, an account's entries are private to it otherwise, exported and deleted with it, never logged and never sent to a model, and no email is sent | Aditya, 30 Nov 2026 | 8 | feature |
