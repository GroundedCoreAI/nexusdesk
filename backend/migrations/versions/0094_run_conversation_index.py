"""Index runtime runs by conversation for the merged records list."""

from alembic import op

revision = "0094_run_conversation_index"
down_revision = "0093_agent_work_status"
branch_labels = None
depends_on = None

# The merged employee records list expands a conversation to show its runs, and
# the list itself counts runs per conversation. Both look runs up by
# `conversation_id`, which until now only had a partial unique index covering
# queued/running rows, so every expansion fell back to a scan. Tenant stays in
# front so the same index also serves the tenant-scoped detail query.
INDEX = "runtime_runs_tenant_conversation_created_idx"


def upgrade() -> None:
    op.create_index(
        INDEX,
        "runtime_runs",
        ["tenant_id", "conversation_id", "created_at"],
        unique=False,
        postgresql_using="btree",
    )


def downgrade() -> None:
    op.drop_index(INDEX, table_name="runtime_runs")
