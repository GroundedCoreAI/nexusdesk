"""Track executor liveness separately from role-level worker health."""

from alembic import op

revision = "0115_runtime_host_instances"
down_revision = "0114_workspace_attachments"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE runtime_host_instances (
        host_id text NOT NULL,
        host_instance_id text NOT NULL,
        started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        heartbeat_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (host_id, host_instance_id)
    )""")


def downgrade() -> None:
    op.drop_table("runtime_host_instances")
