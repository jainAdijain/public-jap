"""Gmail's forwarding confirmation, kept for the account it was sent to (TEN-9).

Gmail will not forward to an address until that address confirms it receives mail: it sends a
confirmation code and a link there first. With a code domain (JAP_CODE_DOMAIN) nobody has a
mailbox to read that email in, so the inbound route keeps the code, the link and when it came
on the account, and Settings shows them until the person says they are done.

Revision ID: 0029_forward_confirm
Revises: 0028_more_ats
Create Date: 2026-12-01
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0029_forward_confirm"
down_revision: str | None = "0028_more_ats"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE app_user
          ADD COLUMN forward_confirm_code text,
          ADD COLUMN forward_confirm_link text,
          ADD COLUMN forward_confirm_at timestamptz;
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE app_user DROP COLUMN forward_confirm_code,"
        " DROP COLUMN forward_confirm_link, DROP COLUMN forward_confirm_at;"
    )
