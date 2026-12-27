"""Team task deadlines and linked attempts."""

from alembic import op

revision = "0105_team_operations"
down_revision = "0104_team_dispatch_merge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE ai_team_tasks
        ADD COLUMN deadline_at timestamptz,
        ADD COLUMN stop_reason text,
        ADD COLUMN previous_id uuid,
        ADD COLUMN operation text NOT NULL DEFAULT 'submit',
        ADD COLUMN executor_id uuid,
        ADD COLUMN timeout_minutes integer NOT NULL DEFAULT 60""")
    op.execute("""CREATE INDEX ix_team_deadlines ON ai_team_tasks(deadline_at)
        WHERE deadline_at IS NOT NULL AND stop_reason IS NULL""")
    op.execute("""CREATE INDEX ix_team_actor_tasks ON ai_team_tasks(created_by,created_at DESC)""")


def downgrade() -> None:
    op.drop_index("ix_team_actor_tasks", table_name="ai_team_tasks")
    op.drop_index("ix_team_deadlines", table_name="ai_team_tasks")
    op.execute("""ALTER TABLE ai_team_tasks DROP COLUMN timeout_minutes, DROP COLUMN executor_id,
        DROP COLUMN operation, DROP COLUMN previous_id, DROP COLUMN stop_reason, DROP COLUMN deadline_at""")
