"""Workable, SmartRecruiters and Recruitee join the ats enum (JOBS-9, Phase 8).

Every column that names an ATS (watched_board.ats, posting.source, dedup_override's
posting_source, form_check.ats) is the one ats type, so three new values are all it takes.
ADD VALUE cannot be undone in Postgres without rebuilding the type, and nothing needs it to
be: an enum value that no row uses is harmless, so downgrade leaves them.

Revision ID: 0028_more_ats
Revises: 0027_setup
Create Date: 2026-12-01
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0028_more_ats"
down_revision: str | None = "0027_setup"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW = ("workable", "smartrecruiters", "recruitee")


def upgrade() -> None:
    # A new enum value cannot be used in the transaction that adds it, so each is committed
    # on its own before anything later in the same upgrade could read it.
    with op.get_context().autocommit_block():
        for value in NEW:
            op.execute(f"ALTER TYPE ats ADD VALUE IF NOT EXISTS '{value}'")


def downgrade() -> None:
    pass
