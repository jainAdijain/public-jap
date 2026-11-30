"""What testers tell the admin from inside JAP (Phase 8: FB-1 to FB-4, decision 40).

feedback holds every entry: one from the sidebar button (kind button), one answer to a pop-up
at a good moment (kind moment, prompt the moment's key), and one answer to the check-in
question (kind checkin). A pop-up or check-in that was closed without an answer is a row as
well, with skipped true and nothing else in it, because "asked once" has to hold on every
device the person uses, so it is remembered on the server, not in a browser.

It is a private table like the rest (PRD S7): a user_id defaulted from app.user_id,
row-level security on, and a policy for jap_app, so an account only ever reaches its own
entries. The admin's Feedback page reads every account's as the service (auth/deps.py
admin_user). It is exported and deleted with the account (pipeline/erasure.py).

trace is the last few things the person did before writing (screen, button label, API route
and its answer), recorded in their browser with no typed text, no query strings and no ids,
and scrubbed again here (pipeline/feedback.py). errors is the request ids of their own
warnings and errors from the last 15 minutes, so the admin can find them in Logs.

feedback_moment_once makes a moment's pop-up something that can be answered once per account.

Revision ID: 0026_feedback
Revises: 0025_ai_rules
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0026_feedback"
down_revision: str | None = "0025_ai_rules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "jap_app"
USER_ID = "(NULLIF(current_setting('app.user_id', true), '')::uuid)"


def upgrade() -> None:
    op.execute(
        f"""
        CREATE TABLE feedback (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          user_id uuid NOT NULL REFERENCES app_user (id) DEFAULT {USER_ID},
          kind text NOT NULL CHECK (kind IN ('button', 'moment', 'checkin')),
          prompt text NOT NULL DEFAULT '',
          skipped boolean NOT NULL DEFAULT false,
          tag text CHECK (tag IN ('bug', 'idea', 'praise')),
          thumbs text CHECK (thumbs IN ('up', 'down')),
          score integer CHECK (score BETWEEN 0 AND 10),
          message text NOT NULL DEFAULT '',
          page text NOT NULL DEFAULT '',
          app_version text NOT NULL DEFAULT '',
          trace jsonb NOT NULL DEFAULT '[]',
          errors jsonb NOT NULL DEFAULT '[]',
          status text NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'read', 'done')),
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX feedback_user_kind ON feedback (user_id, kind, created_at);
        CREATE INDEX feedback_created ON feedback (created_at DESC);
        CREATE UNIQUE INDEX feedback_moment_once ON feedback (user_id, prompt)
          WHERE kind = 'moment';
        CREATE TRIGGER feedback_touch BEFORE UPDATE ON feedback
          FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

        ALTER TABLE feedback ENABLE ROW LEVEL SECURITY;
        CREATE POLICY feedback_own ON feedback TO {ROLE}
          USING (user_id = {USER_ID}) WITH CHECK (user_id = {USER_ID});
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE feedback;")
