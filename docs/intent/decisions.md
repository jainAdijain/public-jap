# Decisions

Taken decisions, so they are not re-argued, and the ones still open. Add a row when a pull
request chooses between real alternatives. Newest at the bottom of each table. The full
reasoning usually sits in the PR, `README.md` version history or [ideas.md](../ideas.md).

## Taken

| # | Decision | Why | Where |
| --- | --- | --- | --- |
| 1 | Job facts are shared, everything about a person is private | a company followed by many is fetched and read once; each person's list stays theirs | v0.19.0, `0011_tenancy` |
| 2 | Isolation is checked twice: in the app and by Postgres row-level security | a query that forgets its filter must return nothing, not someone else's rows | `0013_rls`, `database/tenant.py` |
| 3 | Another user's id answers 404, never 403 | a 403 confirms the id exists | `tests/test_tenancy.py` |
| 4 | Open sign-up with email confirmation, not invite-only | the admin can pause sign-up and turn accounts off; invites (IDEA-9) wait for need. **The PRD still says invite-only at first** | v0.19.0 |
| 5 | The first account is the admin; `JAP_ADMIN_EMAIL` pins it | a fresh JAP needs an owner without a CLI step | v0.13.0 |
| 6 | The admin sees counts, dates, addresses and health, never user content; no Adminer on live | the operator must not be able to read resumes and answers from the UI | IDEA-12, v0.21.0 |
| 7 | Three separate consents (terms; apply in my name; apply without asking) and the version agreed is stored | three different things to agree to; a migration never writes a consent | S14, v0.20.0 |
| 8 | Export and delete work without agreeing to the notice | refusing the notice must not trap a person | S15, v0.20.0 |
| 9 | Delete is immediate, no grace period; `llm_call` and `log_event` survive with the user nulled | erasure means erasure; the bill and the service record carry no personal content | `0016_erasure` |
| 10 | No personal data to any model; contact fields filled by code | the model is a third party | `llm/redact.py` |
| 11 | One file talks to OpenRouter | one place to redact, guard, cap and log | `llm/client.py`, `test_isolation.py` |
| 12 | Submit is pressed at most once; unknown outcome is Failed | a duplicate application in someone's name is worse than asking them to check | A2 |
| 13 | Skills never hide a job; they score it | a filter on skills hid good jobs whose description listed none | v0.18.0, PRD 1.21 |
| 14 | live is one server behind a Cloudflare Tunnel, no inbound port | nothing to attack but SSH; one machine is enough for a long time | v0.21.0, H1 to H8 |
| 15 | `app` and `worker` are one image, `JAP_ROLE` apart; `/api/inngest` is absent from `app` | the endpoint that runs functions is not reachable from a browser at all | v0.21.0 |
| 16 | Release by tag; live builds nothing | what runs, the compose files and the migrations are always one version; rollback is one command | v0.21.0 |
| 17 | Three AI budgets: per account, the service's for shared reading, and a total | one person reaching theirs stops only them; the total bounds the bill | v0.19.0, `llm/spend.py` |
| 18 | `limits_for` is the only place that decides limits; order admin > plan > free, owner can only lower | billing must not leak into the rest of the code | v0.23.0 |
| 19 | Checkout is a redirect to a page Razorpay hosts; the webhook trusts only a signature | no card data, no third-party script, CSP untouched | v0.23.0 |
| 20 | A failed payment keeps the plan to period end plus grace | the provider is still retrying; Indian e-mandates give notice before debit | v0.23.0 |
| 21 | Security codes matched by recipient address, one per account | "newest code in the mailbox" would cross accounts once applications run side by side | v0.22.0, IDEA-16 |
| 22 | An outbound proxy per user is a seam only (`JAP_APPLY_PROXY`) | costs money per account; build it when the per-site refusal rates say so | IDEA-18 |
| 23 | Full-disk encryption dropped; dumps encrypted with `age` instead (PR 6) | the key would have to live on an unattended machine | IDEA-11 |
| 24 | Product documents (PRD etc.) stay private in `docs/intent/sources/`; `docs/` is the public, tracked description | the repo is public and the PRD carries personal data; harnesses still need one readable source | `docs/`, `.gitignore` |
| 25 | Versions come from git tags only; two environments, dev (local) and prod (live); 1.0.0 is the first public launch | one place for the number ends the forgotten fourth file and the clash between parallel branches; a tag is already the release (16) | OPS-5, [plan.md](plan.md) Phase 6 |
| 26 | `docs/` follows the project docs framework: intent, structure, behaviour, requirement ids by area, one open phase, a drift check in CI | any harness can pick the work up; code, tests and docs can be checked against each other | `AGENTS.md`, `infra/scripts/check_docs.py` |

| 27 | No free AI: an account's AI runs on its own OpenRouter key or on credit the admin grants it (D1) | 150 free accounts at $1 could spend $155 against a $20 cap; this way the bill is only what the admin chose to give. Signing in with a user's Claude or ChatGPT subscription was ruled out: those terms do not allow a third-party service to use them | v0.25.0, `pipeline/limits.py`, IDEA-25 |
| 28 | Automatic mode is the admin's to allow, account by account; everyone else is on Review (D2) | one server address for everyone: one account's automatic run getting JAP flagged (Ashby has bot detection) costs every account that site; a wrong submission cannot be taken back | v0.25.0, IDEA-20 |
| 29 | Plus stays off until real users have tried JAP; when it comes back it sells companies and applications, not AI (D3) | Razorpay activation, a postal address, a refund page and the tax position are all still to do, and nobody yet knows whether 1 and 1 a day is too little | v0.25.0, IDEA-21 |
| 30 | The soft launch admits people by an invite list while sign-up stays paused (D4); this replaces decision 4's open sign-up for now | a leaked link lets nobody in, unlike opening sign-up for a window; the same per-account control as D1 and D2 | v0.25.0, IDEA-9 |
| 31 | Release images are multi-arch (amd64 and arm64, native runners), and live has a Docker project and ports of its own (`public-jap-live`) | the first server is Aditya's ARM VM, which already runs the private JAP's live stack under `jap-live` on the ports public-jap had copied; a shared project name is a shared database volume. Emulated arm64 builds were the other way, much slower for the Chromium image | `release.yml`, `infra/env/live.env` |
| 32 | public-jap's live is https://jappilot.tutorial.monster (named by Aditya on 29 Nov 2026, after two days at jobs.tutorial.monster); jap.tutorial.monster stays the private JAP's. Agents stay off live (the guard stays on): the operator runs the live steps, from scripts an agent prepares | two products, two addresses, no cutover that could break the private one; keeping the guard means no agent can submit applications or read live secrets by mistake, at the cost of the operator typing a few commands | `infra/env/live.env`, operations.md |
| 33 | Agents reach live only inside a time-limited window Aditya opens (`make live-access`, at most 4 hours); otherwise the guard refuses them, and they can never open it themselves | keeping the guard always on made every live step a command for Aditya to type; turning it off per session was too coarse and easy to forget. A window closes by itself, and secrets files stay unreadable inside it | `infra/scripts/agent-guard.py`, `infra/scripts/live-access.sh` |
| 34 | In the browser the product is named **JAP** (Aditya, 29 Nov 2026: not "JAP Pilot", though the address is jappilot), and its icon is a white paper plane on JAP's teal | the browser's blank icon and a title that never changed looked unfinished next to strangers' other tabs. A plane says the app sends applications for you; letters in a 16-pixel square do not read | v0.26.0, `frontend/index.html`, `frontend/public/` |
| 35 | Phase 6 split into 6a (live, invite-only: done) and 6b (1.0.0: planned), and Phase 7 (any AI provider) opened (Aditya, 29 Nov 2026). An account's chosen models live on its own key's `user_secret` row, not on the profile, and the provider client takes only a body the guard produced | only one phase may be open and 6's exit needs v1.0.0, which waits on real users; closing 6 as it stood would have hidden that. Models on the key's row mean a chosen model can never run on JAP's key or the admin's credit. A type the guard alone can make turns "redact, guard, then send" from a habit into something mypy and the client check | `docs/intent/plan.md`, `backend/llm/redact.py`, `backend/llm/secrets.py` |
| 37 | Anthropic is spoken to in its own Messages format, through plain httpx in `llm/client.py`, with the reply held to the schema by structured outputs (`output_config.format`); it is on by default | The plan said a forced tool call, but Claude's current models (Opus 5.5, Sonnet 5.5) refuse a forced `tool_choice` with a 400, and the API version refuses `temperature`. Anthropic's SDK was the other way to send it; plain httpx keeps one request path for every provider, so the guard has seen exactly what leaves and the tests fake all providers alike. On by default because its commercial terms do not train on API data (decision 36) | `backend/llm/client.py`, `backend/llm/providers.py` |
| 36 | A direct AI provider is on by default only where its own API terms say it does not train on API data, as read on 29 Nov 2026: OpenAI, Google Gemini (paid tier; the card says so) and xAI. DeepSeek, Mistral (training is an opt-out), Groq, Together and Other are built but off until the admin lists them in `JAP_AI_PROVIDERS`. Only OpenRouter reports cost, so other providers' calls are logged with none; a provider's suggested models are picked only if the key is offered them | Aditya kept the "no logging or training" promise (29 Nov 2026); the alternatives were offering everything with a warning, or only OpenRouter. A price table of every provider's models would be wrong within weeks, and that money is outside JAP's budgets anyway. A hard-coded model name that a provider renamed would fail searches unseen | `backend/llm/providers.py`, `docs/intent/phase-7-any-provider.md` |

## Open (owner's call)

| # | Question | Notes | Where |
| --- | --- | --- | --- |
| D5 | The operator facts and legal wording of the notice | name, postal address, contact, governing law | PR 6, `frontend/src/legal.ts` |
