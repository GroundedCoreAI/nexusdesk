"""Ordered owner-scoped file references. An empty row overrides legacy history."""

from alembic import op

revision = "0116_conversation_files"
down_revision = "0115_runtime_host_instances"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE workspace_conversation_attachments (
        conversation_id uuid NOT NULL REFERENCES runtime_conversations(id) ON DELETE CASCADE,
        tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
        principal_id text NOT NULL, attachment_ids uuid[] NOT NULL,
        revision bigint NOT NULL DEFAULT 1,
        updated_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (conversation_id,tenant_id,business_id,workspace_id,principal_id),
        CHECK (cardinality(attachment_ids) <= 10)
    )""")


def downgrade() -> None:
    op.drop_table("workspace_conversation_attachments")
