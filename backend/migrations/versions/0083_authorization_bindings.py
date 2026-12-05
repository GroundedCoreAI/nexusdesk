"""Add server-owned conversation and run bindings and a pre-dispatch ledger."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0083_authorization_bindings"
down_revision = "0082_knowledge_draft_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("runtime_conversations", sa.Column("authorization_owner_id", sa.Text()))
    op.add_column("runtime_runs", sa.Column("authorization_owner_id", sa.Text()))
    op.add_column("runtime_runs", sa.Column("authorization_binding", postgresql.JSONB()))
    op.create_table(
        "authorization_decision_records",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("decision", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_authorization_decisions_tenant_correlation",
        "authorization_decision_records",
        ["tenant_id", "correlation_id"],
    )

    # The platform playground route recorded authenticated enterprise creators.
    # Other historical sources can represent delegated or machine actors.
    op.execute("""
        WITH verified AS (
            SELECT c.id, min(u.id::text) AS principal_id
            FROM runtime_conversations c
            JOIN audit_records a ON a.tenant_id = c.tenant_id
                AND a.business_id = c.business_id AND a.workspace_id = c.workspace_id
                AND a.resource = c.id::text AND a.action = 'conversation.created'
            LEFT JOIN enterprise_users u ON u.tenant_id = c.tenant_id
                AND a.actor = 'enterprise:' || u.id::text
            WHERE c.source = 'playground'
            GROUP BY c.id
            HAVING count(DISTINCT a.actor) = 1 AND count(u.id) = count(*)
        )
        UPDATE runtime_conversations c SET authorization_owner_id = verified.principal_id
        FROM verified WHERE c.id = verified.id
    """)


def downgrade() -> None:
    op.execute("""
        LOCK TABLE runtime_conversations, runtime_runs, authorization_decision_records
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM runtime_conversations WHERE authorization_owner_id IS NOT NULL)
                OR EXISTS (SELECT 1 FROM runtime_runs WHERE authorization_owner_id IS NOT NULL
                    OR authorization_binding IS NOT NULL)
                OR EXISTS (SELECT 1 FROM authorization_decision_records)
            THEN
                RAISE EXCEPTION 'Authorization data must be retained; use flag rollback';
            END IF;
        END $$;
    """)
    op.drop_table("authorization_decision_records")
    op.drop_column("runtime_runs", "authorization_binding")
    op.drop_column("runtime_runs", "authorization_owner_id")
    op.drop_column("runtime_conversations", "authorization_owner_id")
