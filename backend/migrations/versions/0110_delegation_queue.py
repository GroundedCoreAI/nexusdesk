"""Bound the coordinator poll to runs with outstanding delegated work."""

from alembic import op

revision = "0110_delegation_queue"
down_revision = "0109_service_outcomes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE INDEX runtime_pending_delegations ON runtime_runs(tenant_id,created_at)
        WHERE config->>'delegation_phase' IN ('dispatching','waiting','summarizing')""")


def downgrade() -> None:
    op.execute("DROP INDEX runtime_pending_delegations")
