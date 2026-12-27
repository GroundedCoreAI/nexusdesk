"""Task materials, review decisions and revision links."""

from alembic import op

revision = "0107_workspace_delivery"
down_revision = "0106_workspace_demo"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""ALTER TABLE ai_team_tasks
        ADD COLUMN materials jsonb NOT NULL DEFAULT '[]',
        ADD COLUMN reviews jsonb NOT NULL DEFAULT '[]',
        ADD COLUMN delivery text NOT NULL DEFAULT 'pending'
            CHECK (delivery IN ('pending','approved','returned','accepted','revised')),
        ADD COLUMN revised_id uuid,
        ADD COLUMN delivered_output text""")
    op.execute("""CREATE INDEX ix_workspace_actor_history ON audit_records
        (tenant_id,actor,resource) WHERE action='conversation.created'""")


def downgrade():
    op.execute("DROP INDEX ix_workspace_actor_history")
    op.execute("""ALTER TABLE ai_team_tasks DROP COLUMN materials, DROP COLUMN reviews,
        DROP COLUMN delivery, DROP COLUMN revised_id, DROP COLUMN delivered_output""")
