"""The company list that "Add a company" suggests from (JOBS-10).

No job site publishes the companies it hosts, so JAP keeps its own list in watched_board,
which is already shared by every account (a board, not who follows it). Two columns:

- job_count: how many open jobs the board had when it was last read, for the suggestion row.
- listed: whether the board is suggested to everyone. True for the starter list (origin
  seed or directory) and, from the next daily fetch, for a board two or more accounts have
  followed. A board only one person found stays out of everyone else's suggestions, so the
  list never hints at what one person follows.

origin gains 'directory': a board the starter-list job (make directory) found by checking a
list of company names. Unlike 'seed' nobody follows it, so it is never fetched until someone
adds it (watched_board.active stays false).

Revision ID: 0030_company_directory
Revises: 0029_forward_confirm
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0030_company_directory"
down_revision: str | None = "0029_forward_confirm"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE watched_board DROP CONSTRAINT watched_board_origin_check")
    op.execute(
        "ALTER TABLE watched_board ADD CONSTRAINT watched_board_origin_check "
        "CHECK (origin IN ('seed','user','demo','directory'))"
    )
    op.execute(
        """
        ALTER TABLE watched_board
          ADD COLUMN job_count integer,
          ADD COLUMN listed boolean NOT NULL DEFAULT false;
        UPDATE watched_board SET listed = true WHERE origin = 'seed';
        UPDATE watched_board b SET listed = true
          WHERE (SELECT count(DISTINCT f.user_id) FROM board_follow f
                 WHERE f.board_id = b.id) >= 2;
        CREATE INDEX watched_board_name_prefix
          ON watched_board (lower(display_name) text_pattern_ops);
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX watched_board_name_prefix")
    op.execute("ALTER TABLE watched_board DROP COLUMN job_count, DROP COLUMN listed")
    op.execute("UPDATE watched_board SET origin = 'user' WHERE origin = 'directory'")
    op.execute("ALTER TABLE watched_board DROP CONSTRAINT watched_board_origin_check")
    op.execute(
        "ALTER TABLE watched_board ADD CONSTRAINT watched_board_origin_check "
        "CHECK (origin IN ('seed','user','demo'))"
    )
