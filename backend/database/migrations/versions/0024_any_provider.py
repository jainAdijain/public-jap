"""A key from any provider, not only OpenRouter (Phase 7, PR 2: BILL-8).

user_secret.kind was the fixed string 'openrouter'. It now names the provider the key is for
(llm/providers.py), and an account keeps one key at a time: saving a key for another provider
replaces the old row (api/profile.py), so "which provider is this account on" is the one row
there is. The CHECK goes; the id is checked against the registry in code, where the list
lives. kind is bound into the AES-GCM seal, so a row moved to another provider will not open.

base_url is set only for Other, the OpenAI-compatible address the person gave.

llm_call.provider records where each call went, so Insights and the guard counts on Health
(PR 4) can be split by provider. Older rows were all OpenRouter.

Revision ID: 0024_any_provider
Revises: 0023_own_models_and_guard
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0024_any_provider"
down_revision: str | None = "0023_own_models_and_guard"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE user_secret DROP CONSTRAINT IF EXISTS user_secret_kind_check")
    op.execute("ALTER TABLE user_secret ADD COLUMN base_url text")
    op.execute("ALTER TABLE llm_call ADD COLUMN provider text NOT NULL DEFAULT 'openrouter'")


def downgrade() -> None:
    op.execute("ALTER TABLE llm_call DROP COLUMN provider")
    op.execute("DELETE FROM user_secret WHERE kind <> 'openrouter'")
    op.execute("ALTER TABLE user_secret DROP COLUMN base_url")
    op.execute(
        "ALTER TABLE user_secret ADD CONSTRAINT user_secret_kind_check "
        "CHECK (kind IN ('openrouter'))"
    )
