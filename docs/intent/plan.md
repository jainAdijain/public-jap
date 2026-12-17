# Plan

public-jap goes from single-user JAP to a public service one phase at a time. **One phase is
open at a time.** Each phase names its goal, the requirements it delivers (ids from
[requirements.md](requirements.md)), the test that closes it, and its status: planned, open or
done.

- A phase opens when the one before it is done, or when Aditya says to start it.
- A phase closes when its exit test passes: every requirement it delivers is Proved in
  [traceability.md](../behaviour/traceability.md) or an accepted gap, [state.md](../state.md) is
  updated, and Aditya agrees.
- An idea that comes up mid-phase goes to [ideas.md](../ideas.md). It joins a phase only when
  Aditya moves it here.
- A phase may be split (5a, 5b) when part of it waits on evidence.

Phases 1 to 5a were built before this page existed; their exit tests are written after the fact
from what each PR proved.

### Phase 0: Single-user JAP (done)
Goal: one person's job search, from following companies to submitting applications, on one Mac.
Built in v0.1.0 to v0.18.x, before the fork. (Single-user JAP had its own build-plan phases 0 to 8;
they are not these.)
Delivers: AUTH-2, AUTH-4, AUTH-5, AUTH-6, AUTH-8, PRIV-1, PRIV-2, PRIV-3, JOBS-1, JOBS-2, JOBS-3, JOBS-4, APPLY-1, APPLY-2, APPLY-3, APPLY-4, APPLY-5, OPS-2
Exit test: all Proved.

### Phase 1: Each user's own data (done)
Goal: open sign-up, every account a private workspace, per-account AI limits (PRD 1.18 step 2).
Built in v0.19.0, PR 1.
Delivers: AUTH-1, AUTH-3, AUTH-10, TEN-1, TEN-2, TEN-3, TEN-4, TEN-5, JOBS-5, BILL-2
Exit test: all Proved; `test_tenancy.py` makes a second user try every route.

### Phase 2: Consent, your data, searches side by side (done)
Goal: nothing done without agreement, data back or gone, accounts not waiting on each other.
Built in v0.20.0, PR 2.
Delivers: AUTH-7, CONSENT-1, CONSENT-2, CONSENT-3, DATA-1, DATA-2, JOBS-6, JOBS-7, JOBS-8
Exit test: all Proved.

### Phase 3: Live on a server (done)
Goal: live runs on one Linux server behind a Cloudflare Tunnel, released by tag (PRD H1 to H8).
Built in v0.21.0, PR 3.
Delivers: AUTH-9, TEN-8, DATA-3, OPS-1, OPS-3, OPS-4
Exit test: all Proved or accepted gaps. OPS-4 (release by tag) has never run: it is closed by
Phase 6, stage 3.

### Phase 4: Applying at scale (done)
Goal: many accounts applying side by side, paced, each with its own security-code address and
optionally its own key.
Built in v0.22.0, PR 4.
Delivers: TEN-6, TEN-7, APPLY-6, APPLY-7, BILL-3
Exit test: all Proved. The screens were never looked at by hand (JAP-7).

### Phase 5a: Plus, a paid plan (done)
Goal: a plan that can be paid for through Razorpay, behind `limits_for` (IDEA-21).
Built in v0.23.0, PR 5.
Delivers: BILL-1, BILL-4, BILL-5
Exit test: all Proved. Never run against Razorpay itself.

### Phase 5b: Submitting from the user's machine (planned)
Goal: a browser extension that submits from the user's own browser (IDEA-22), only if job sites
block server-side submission.
Delivers: nothing yet; requirements are written when Aditya moves IDEA-22 here.
Exit test: to be written with the requirements.

### Phase 6a: Live, invite-only (done)
Goal: JAP runs on the server for invited people, with the launch safeguards on. The steps, with
Aditya's decisions marked, are in [launch-plan.md](launch-plan.md).
Built in v0.24.0, PR 6: encrypted backups, the real terms and privacy notice, load test,
supply-chain checks. v0.25.0 built Aditya's stage 2 decisions: no AI on JAP's key without a
grant, Automatic mode per account, and the invite list. v0.25.3 is live at
https://jappilot.tutorial.monster (decisions 31 and 32). v0.26.0 gave the site its name,
icon and link preview in the browser (UI-1).
Delivers: AUTH-11, APPLY-8, BILL-6, UI-1
Exit test: all Proved, and the live stack up with sign-up paused and the restore drill passed
(29 Nov 2026). Split from Phase 6 by Aditya on 29 Nov 2026 (decision 35).

### Phase 6b: Public launch, 1.0.0 (planned)
Goal: strangers can sign up, and 1.0.0 is tagged. What is left of [launch-plan.md](launch-plan.md)
stages 4 to 6.
Delivers: DATA-4, OPS-5
Exit test: [launch-plan.md](launch-plan.md) stage 6 done, DATA-4 and OPS-5 Proved, OPS-4 run for
real, own keys from at least three AI providers used by real users on live (moved from Phase 7,
decision 39), `v1.0.0` tagged and running in prod.

### Phase 7: Any AI provider (done)
Goal: an invited user brings an API key from any provider and picks the models that read and
write for them, so a stronger writing model gives better answers and letters on their own
money. Opened by Aditya on 29 Nov 2026 (decision 35). The detailed plan and its
progress are in [phase-7-any-provider.md](phase-7-any-provider.md). Subscriptions (Claude Pro, ChatGPT Plus)
stay out: they are not API keys (IDEA-25). Four PRs:
1. The OpenRouter key checked before it is saved, the reading and writing models picked from
   that key's own list, and every model call recording that the guard ran (done, v0.27.0, PR 27).
2. A provider registry and the OpenAI-style adapter: OpenAI, Gemini and xAI on by default;
   DeepSeek, Mistral, Groq, Together and Other (any OpenAI-compatible address, behind the
   outside-URL check) built but off until the admin lists them; each with its own key check,
   model list, and a Test button (done, v0.28.0, BILL-8).
3. The Anthropic adapter: the Messages format, with the reply held to the schema by
   structured outputs, on by default (done, v0.29.0, BILL-8, decision 37).
4. The admin allows or blocks providers and models per account or for everyone, the account is
   told why, and Health shows guard passes and blocks per provider (done, v0.30.0, BILL-9,
   PRIV-4, decision 38).
The "no logging or training" promise is kept: a direct provider is offered only where its API
terms already say it does not train on API data. PRs 2 to 4 add their requirement ids when they
are built.
Delivers: BILL-3 (widened), BILL-7, PRIV-4, BILL-8, BILL-9
Exit test: every requirement it delivers Proved, and Aditya agrees. Closed by Aditya on 30 Nov
2026 (decision 39): every requirement is Proved against stand-ins and v0.30.1 runs on live. The
hand test with real keys from three providers was in this exit test, but Aditya has no keys from
other providers, so it moved to Phase 6b, where real users bring their own.

### Phase 8: Tester feedback (open)
Goal: the first testers, friends and family invited by link, can tell Aditya what works and what
does not from inside JAP, at good moments and never in the middle of a task, and he reads it
all in one place with enough context to act on it. Opened by Aditya on 30 Nov 2026 with 6b and
5b on hold (decision 40). The detail is in [phase-8-feedback.md](phase-8-feedback.md). One PR
(v0.31.0): the sidebar button, the pop-ups after a first step, the check-in, and the admin's
Feedback page. No email alerts, by Aditya's choice. Added by Aditya on 30 Nov 2026 (decision
41): the first-time setup walkthrough on Jobs (UI-2), so the testers who arrive get to their
first search, in its own PR. Added by Aditya on 1 Dec 2026 (decision 42): three more job sites,
Workable, SmartRecruiters and Recruitee, on for every account (JOBS-9, v0.33.0). Added by
Aditya on 1 Dec 2026 (decision 43): security codes through a code domain, because the GoDaddy
mailbox bounces every per-account plus-address (TEN-9, v0.34.0, built; on live it waits for a
separate code domain, and codes are typed in by hand until then). Added by Aditya on 8 Dec 2026
(decision 44): the admin's Users page, accounts and invites out of Settings into a table of
their own (AUTH-12, v0.35.0). Added by Aditya on 8 Dec 2026 (decision 45): the admin's System
page, Status, Health, AI providers and Capacity out of Settings into tabs of their own, so
Settings is only an account's own settings (AUTH-13, v0.36.0). Added by Aditya on 9 Dec 2026
(decision 46): a brand icon on each Profile link, read from its address (UI-3). Added by Aditya
on 9 Dec 2026 (decision 47): Light, Dark or System in Settings, kept on the device (UI-4). Added
by Aditya on 10 Dec 2026 (decision 48): adding a company by typing its name, with suggestions
from JAP's own company list and a live look on all six job sites (JOBS-10). Added by Aditya on
11 Dec 2026 (decision 49): the admin console at `/admin`, apart from the job-seeking app, with
one account switching between member mode and admin mode (AUTH-14). Added by Aditya on 14 Dec
2026 (decision 50): a front door for signed-out visitors, what JAP does and an invite by email
(UI-5). Added by Aditya on 17 Dec 2026 (decision 51): Send reminder on each invite, and a switch, off until
Aditya turns it on, that reminds unused invites and lets them lapse three days later (AUTH-15).
Delivers: FB-1, FB-2, FB-3, FB-4, UI-2, JOBS-9, TEN-9, AUTH-12, AUTH-13, UI-3, UI-4, JOBS-10, AUTH-14, UI-5, AUTH-15
Exit test: every requirement it delivers Proved, v0.31.0 deployed on live, a tester's entry from
the button and from a pop-up read on the live Feedback page with its trace, and Aditya agrees.
