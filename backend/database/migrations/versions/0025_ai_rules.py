"""The admin's allow and block rules for AI providers and models (Phase 7, PR 4: BILL-9), and
the guard counts Health shows (PRIV-4).

ai_rule is the admin's, not an account's: it is how the service is run, like the sign-up
switch, so it is not a private table. Its column is account_id, not user_id, on purpose:
every account must read the rules that name everyone as well as its own, and a user_id here
would make it private data under a policy that hides the shared rows (tests/test_tenancy.py).

A rule names a provider, and optionally one of its models. account_id NULL means everyone.
effect is allow or block. One rule per who, provider and model; the narrower one wins when two
apply (llm/rules.py). note is what the account is shown with the block, written by the admin.

jap_guard_counts(since) gives Health the number of calls per provider that passed the guard
and that it stopped, as counts only, never a row: llm_call is private, and like jap_spend it
runs as the owner so the admin's Health sees every account's totals and nothing else.

Revision ID: 0025_ai_rules
Revises: 0024_any_provider
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0025_ai_rules"
down_revision: str | None = "0024_any_provider"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "jap_app"


def upgrade() -> None:
    op.execute(
        f"""
        CREATE TABLE ai_rule (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          account_id uuid REFERENCES app_user (id) ON DELETE CASCADE,
          provider text NOT NULL,
          model text,
          effect text NOT NULL CHECK (effect IN ('allow', 'block')),
          note text NOT NULL DEFAULT '',
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE UNIQUE INDEX ai_rule_one ON ai_rule (
          COALESCE(account_id, '00000000-0000-0000-0000-000000000000'::uuid),
          provider, COALESCE(model, '')
        );
        CREATE TRIGGER ai_rule_touch BEFORE UPDATE ON ai_rule
          FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

        CREATE FUNCTION jap_guard_counts(since timestamptz)
        RETURNS TABLE (provider text, passed bigint, blocked bigint)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
          SELECT provider, count(*) FILTER (WHERE guarded), count(*) FILTER (WHERE blocked)
          FROM llm_call WHERE created_at >= since AND (guarded OR blocked)
          GROUP BY provider ORDER BY provider
        $$;
        REVOKE ALL ON FUNCTION jap_guard_counts(timestamptz) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION jap_guard_counts(timestamptz) TO {ROLE};
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP FUNCTION jap_guard_counts(timestamptz);
        DROP TABLE ai_rule;
        """
    )
