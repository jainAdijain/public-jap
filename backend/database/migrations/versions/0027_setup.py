"""The first-time setup walkthrough (UI-2, Phase 8).

Two columns on app_user say whether this account's setup card is still to be shown:
setup_ended_at is when it went away, and setup_outcome why: done (every step finished),
skipped (the person pressed Skip setup), or before (the account had already started on its
own when the walkthrough shipped). Null on both means the card shows. It is the account's, not
the browser's, so it shows once per account on any device.

Accounts that already have a resume or follow a company are marked before, so only new
accounts and the empty ones see it. The steps themselves are not stored: they are read from
the account's own data each time (pipeline/setup.py).

Revision ID: 0027_setup
Revises: 0026_feedback
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0027_setup"
down_revision: str | None = "0026_feedback"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE app_user
          ADD COLUMN setup_ended_at timestamptz,
          ADD COLUMN setup_outcome text CHECK (setup_outcome IN ('done', 'skipped', 'before'));
        UPDATE app_user u SET setup_ended_at = now(), setup_outcome = 'before'
         WHERE u.is_admin
            OR EXISTS (SELECT 1 FROM resume_version r WHERE r.user_id = u.id)
            OR EXISTS (SELECT 1 FROM board_follow b WHERE b.user_id = u.id);
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE app_user DROP COLUMN setup_ended_at, DROP COLUMN setup_outcome;")
