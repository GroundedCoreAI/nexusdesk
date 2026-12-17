"""Scoped outcomes recorded by operators for closed customer conversations."""

from alembic import op

revision = "0109_service_outcomes"
down_revision = "0108_chat_links"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE customer_service_outcomes(
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, archived_at timestamptz,
        conversation_id uuid NOT NULL REFERENCES runtime_conversations(id) ON DELETE CASCADE,
        tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
        resolved boolean NOT NULL, reason text NOT NULL DEFAULT '',
        rating smallint CHECK (rating BETWEEN 1 AND 5),
        actor text NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
        CHECK (resolved OR length(trim(reason))>0)
    )""")
    op.execute(
        """CREATE UNIQUE INDEX active_service_outcome ON customer_service_outcomes(conversation_id) WHERE archived_at IS NULL"""
    )


def downgrade() -> None:
    op.drop_table("customer_service_outcomes")
