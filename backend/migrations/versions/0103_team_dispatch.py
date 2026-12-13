"""Persist multi-employee work plans alongside legacy single-run tasks."""

from alembic import op

revision = "0103_team_dispatch"
down_revision = "0102_authz_engine_merge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE ai_team_tasks ADD COLUMN plan jsonb,
        ADD COLUMN pending boolean NOT NULL DEFAULT false""")
    op.execute("""CREATE INDEX ix_team_pending ON ai_team_tasks(created_at)
        WHERE pending""")


def downgrade() -> None:
    op.drop_index("ix_team_pending", table_name="ai_team_tasks")
    op.drop_column("ai_team_tasks", "pending")
    op.drop_column("ai_team_tasks", "plan")
