# Phase 8: tester feedback

The first testers are Aditya's friends and family, invited by link (AUTH-11). This phase lets
them tell him what works and what does not from inside JAP, and lets him read all of it in one
place with enough context to act. Opened by Aditya on 30 Nov 2026 (decision 40); one PR,
v0.31.0. Requirements FB-1 to FB-4 in [requirements.md](requirements.md); how it behaves is in
[feedback.md](../behaviour/feedback.md).

## What the tester sees

1. **Send feedback**, at the bottom of the sidebar's list of screens, on every screen (FB-1). It
   opens a small box: "What's working, and what isn't?", three optional tags (Something broke,
   An idea, I like this) and a text box. Send says thank you.
2. **A short question at a good moment** (FB-2), in a small card in the bottom left corner, never
   a dialog over the work. Three moments, each asked once: after following a first company,
   after JAP drafts a first application, after a first application is sent. A thumbs up or down,
   then an optional comment. It waits until the screen is calm: no drawer or dialog open, no
   field with the cursor, no search running, the tab in view, and five seconds without a click
   or a key. At most one question a day.
3. **The check-in** (FB-3), in the same card: "How likely are you to recommend JAP to a friend?"
   from 0 to 10, then "What is the main reason?" (optional). First at a week old, then weekly for
   the first five weeks, then every 30 days.

4. **First-time setup** (UI-2, added by Aditya on 30 Nov 2026, decision 41, in its own PR): a
   card on Jobs that walks a new tester through resume, skills, job titles and locations, one
   company, and the first search. While a setup step is open the question in point 2 waits;
   for someone who takes the walkthrough, "Was setting up clear?" replaces the first-company
   question ([the-site.md](../behaviour/the-site.md)).

Closing a card with × is an answer: the same question does not come back on any device.

## What the admin sees

A **Feedback** screen in the sidebar, for the admin only (FB-4). Every answered entry, newest
first, filterable by kind (button, pop-ups, check-ins), by state (new, read, done) and by account
(click an address). Each entry shows the account, when, the screen, the app version, and under
"What they did just before" the trace and the request ids of the account's own warnings and
errors in the 15 minutes before, which Settings > Logs finds. Each can be marked read, done or
new again. Above the list, the check-in's average and recommend score per week for 12 weeks.
No email is sent for an entry (Aditya, 30 Nov 2026).

## Design

- **One table**, `feedback` (`0026_feedback`): kind (`button`, `moment`, `checkin`), the
  moment's key, skipped, tag, thumbs, score, message, page, app version, trace, errors and
  state. It is a private table like any other (row-level security on `user_id`), so an account
  reaches only its own; the admin's page reads as the service. It is in `PRIVATE_TABLES`, so
  the export and the deletion take it with everything else.
- **Due on the server, shown in the browser.** `GET /api/feedback/next` says which one question
  is due (`pipeline/feedback.py`); `frontend/src/components/Feedback.tsx` asks 15 seconds after
  the app opens, on every change of screen and every 5 minutes, and shows it only at a calm
  moment. A moment is due only when its first step happened in the last 7 days, so an account
  that did it long ago is not asked. The admin is never asked.
- **The trace** (`frontend/src/trace.ts`): the last 20 steps in this tab's memory: screens by
  name, presses by label (40 characters), and API calls by method, route with ids replaced, and
  status, plus the request id when it failed. Reads that worked are left out, being the screen
  loading. Nothing inside a `data-no-trace` element is recorded, which covers the feedback
  controls themselves. The server keeps at most 25 steps, scrubs each with the log scrubber and
  replaces ids and long numbers again (`clean_trace`).
- **The version** stored is the server's own (`app.version` in `backend/main.py`), not one the
  browser claims.
- **Nothing is logged or sent to a model.** The `feedback.sent` log line carries the kind and
  whether it was skipped; the text stays in the table.

## Progress

| Part | State |
| --- | --- |
| Table, routes, due logic, trace cleaning, tests | done, v0.31.0 |
| Sidebar button, the card, the trace recorder | done, v0.31.0 |
| Admin Feedback page | done, v0.31.0 |
| Deployed on live, first entries read | not yet |

## Still to decide

- Whether the check-in should stay weekly for ever, as first asked, rather than easing off to
  monthly after five weeks (`CHECKIN_EARLY`, `EARLY` and `CHECKIN_LATER` in
  `backend/pipeline/feedback.py`).
- Whether more moments are worth asking about (the first answered question under Needs you,
  the first week of daily searches).
