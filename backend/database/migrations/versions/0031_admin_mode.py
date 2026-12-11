"""Roles and modes: the admin console apart from job seeking (AUTH-14).

- app_user.role replaces app_user.is_admin: 'member' or 'admin'. Two roles today; the
  column leaves room for more (a read-only one was discussed and left for later).
- auth_session.mode: what this signed-in browser is doing now, 'member' (looking for
  jobs) or 'admin' (running the service). Every session starts as 'member'. Only an
  account whose role is admin may switch to 'admin' (api/auth.py set_mode).
- auth_session.admin_until: when admin mode lapses back to member mode if the console is
  left idle; each admin request moves it on (auth/deps.py admin_user).

Revision ID: 0031_admin_mode
Revises: 0030_company_directory
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0031_admin_mode"
down_revision: str | None = "0030_company_directory"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE app_user
          ADD COLUMN role text NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'admin'));
        UPDATE app_user SET role = 'admin' WHERE is_admin;
        ALTER TABLE app_user DROP COLUMN is_admin;
        ALTER TABLE auth_session
          ADD COLUMN mode text NOT NULL DEFAULT 'member' CHECK (mode IN ('member', 'admin')),
          ADD COLUMN admin_until timestamptz;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE auth_session DROP COLUMN admin_until, DROP COLUMN mode;
        ALTER TABLE app_user ADD COLUMN is_admin boolean NOT NULL DEFAULT false;
        UPDATE app_user SET is_admin = (role = 'admin');
        ALTER TABLE app_user DROP COLUMN role;
        """
    )
