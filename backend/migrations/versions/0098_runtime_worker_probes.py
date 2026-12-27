"""Store per-worker Codex CLI probe reports."""

from alembic import op

revision = "0098_runtime_worker_probes"
down_revision = "0097_conversation_channel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE runtime_worker_probes (
            worker_id uuid PRIMARY KEY,
            tenant_id text NOT NULL,
            host text NOT NULL,
            status text NOT NULL,
            version text,
            checked_at timestamptz NOT NULL,
            beat_at timestamptz NOT NULL
        )
    """)
    op.execute(
        "CREATE INDEX runtime_worker_probes_tenant_beat ON runtime_worker_probes (tenant_id, beat_at)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE runtime_worker_probes")
