# Feedback

What testers tell the admin from inside JAP, and how it stays safe (Phase 8, FB-1 to FB-4,
decision 40). The plan and its reasons are in
[phase-8-feedback.md](../intent/phase-8-feedback.md).

## The button (FB-1)

**Send feedback** sits after the screens in the sidebar on every signed-in screen, on a phone
too (it scrolls with the screen names). It opens a dialog with three optional tags and a text
box; Send is off until something is written. `POST /api/feedback` with kind `button` refuses an
empty message (422).

## Questions at good moments (FB-2)

`GET /api/feedback/next` answers the one question due now, or kind null
(`backend/pipeline/feedback.py`, `due`):

- Never for the admin.
- Never when a moment or check-in row (answered or closed) was made in the last 20 hours.
- Moments first, in order: `first_company` (earliest `board_follow`, and only for an account
  that skipped the first-time setup or had started before it, UI-2), `setup_done` (when the
  account finished that setup), `first_draft` (earliest
  application that reached Ready to send or beyond), `first_sent` (earliest submitted
  application). Each only when that first step is at most 7 days old, and only when the
  account has no row for that moment yet. A unique index (`feedback_moment_once`) keeps one row
  per moment, and a second answer from another tab is dropped.
- Then the check-in (below).

The browser (`frontend/src/components/Feedback.tsx`, `FeedbackNudge`) asks 15 seconds after the
app opens, on every change of screen and every 5 minutes, and shows the card only when the tab
is visible, no `.drawer-bg`, `.modal-bg` or setup step bar (`.setup-bar`, UI-2) is on the page, no input, select or text area has the
cursor, no search is running, and nothing was clicked, typed or scrolled for 5 seconds. Closing
it with × sends a skipped row (or the answer, if one was picked).

## The check-in (FB-3)

Due once the account is 7 days old and the last check-in row is older than 7 days while the
account is under 35 days old, or older than 30 days after that. 0 to 10, with an optional
reason; skipping counts as asked.

## What is kept, and who sees it (FB-4)

One row in `feedback` per entry, private to the account (row-level security). Stored with it:

| Field | From |
| --- | --- |
| `page` | the screen's name from the address, cut at the first `?`, `&` or `/` |
| `app_version` | the server's own version, not the browser's |
| `trace` | the browser's last steps, cleaned on the server (below) |
| `errors` | `log_event` warnings and errors of this account in the last 15 minutes: time, level, event name and request id, at most 10 |

The trace (`frontend/src/trace.ts`) holds screens, presses by label and API calls that change
something or fail, never a successful read, never typed text, never a query string, and ids
replaced by `{id}`. The server keeps the last 25 steps of known kinds, scrubs each text with
`observability/scrub.py`, and replaces UUIDs, numbers of five digits or more, and links
(`[LINK]`) again. The browser already skips a press whose label holds an `@`, a link or a run
of five digits.

The admin's page, `GET /api/admin/feedback` (Not Found to anyone else), lists up to 300
entries newest first with the account's address, filtered by `kind`, `status`, `user_id`, and
leaves out closed pop-ups unless `skipped=true`. It returns the count of new entries and, for
the last 12 weeks of check-ins, each week's count, average and recommend score (share of 9 and
10 minus share of 0 to 6). `PUT /api/admin/feedback/{id}` sets new, read or done.

The entry's text is never logged (the `feedback.sent` line has kind and skipped only), never
sent to a model, and no email is sent. It is in the account's export (`feedback.json`) and is
deleted with the account. The privacy notice lists it under what JAP stores and says it is the
one thing of a person's the administrator reads.

## Tests

`backend/tests/test_feedback.py`, plus `test_privacy_claims.py`,
`test_account_delete.py` and `test_tenancy.py` for the table's privacy. Rows in
[traceability.md](traceability.md).
