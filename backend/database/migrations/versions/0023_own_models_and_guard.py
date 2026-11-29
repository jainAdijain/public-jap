"""Your own models on your own key, and proof the guard ran on every call (Phase 7, BILL-7, PRIV-4).

user_secret gains the two models an account picked from its provider's list: model_extract
reads (job descriptions, resumes) and model_write drafts (answers, cover letters). Both are
NULL until chosen, which means the server's JAP_MODEL_EXTRACT and JAP_MODEL_WRITE. They sit
on the key's row, not on the profile, because they only apply to work paid for with that
key: a model an account chose must never be run on JAP's key or on the admin's credit.

llm_call gains `guarded` and `redactions`. `guarded` is true only on a row whose request
passed redaction and the personal-data guard before it left (llm/redact.py: GuardedBody);
`redactions` counts the personal values replaced in it. Older rows predate the record and
read false and 0, and the counts on Health start from this migration.

Revision ID: 0023_own_models_and_guard
Revises: 0022_launch_switches
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0023_own_models_and_guard"
down_revision: str | None = "0022_launch_switches"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE user_secret ADD COLUMN model_extract text")
    op.execute("ALTER TABLE user_secret ADD COLUMN model_write text")
    op.execute("ALTER TABLE llm_call ADD COLUMN guarded boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE llm_call ADD COLUMN redactions integer NOT NULL DEFAULT 0")


def downgrade() -> None:
    op.execute("ALTER TABLE llm_call DROP COLUMN redactions")
    op.execute("ALTER TABLE llm_call DROP COLUMN guarded")
    op.execute("ALTER TABLE user_secret DROP COLUMN model_write")
    op.execute("ALTER TABLE user_secret DROP COLUMN model_extract")
