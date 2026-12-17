"""Personal references to employee requests and replies."""

from alembic import op

revision = "0108_chat_links"
down_revision = "0107_workspace_delivery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE workspace_chat_links (
        actor TEXT NOT NULL,
        message_id UUID NOT NULL REFERENCES conversation_messages(id) ON DELETE CASCADE,
        saved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY(actor, message_id)
    )""")
    op.execute("CREATE INDEX chat_links_recent ON workspace_chat_links(actor, saved_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE workspace_chat_links")
