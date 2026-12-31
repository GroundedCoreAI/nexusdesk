"""Store scoped sandbox phase measurements without provider payloads."""

from alembic import op

revision = "0125_codex_phase_metrics"
down_revision = "0124_codex_artifacts"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE codex_sandbox_runs
        ADD COLUMN phase_ms jsonb NOT NULL DEFAULT '{}'::jsonb,
        ADD COLUMN allocating_at timestamptz
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE codex_sandbox_runs DROP COLUMN phase_ms, DROP COLUMN allocating_at")
