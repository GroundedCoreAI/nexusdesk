"""Bind direct employee plans to Workspace conversations."""

from alembic import op

revision = "0124_automation_sessions"
down_revision = "0123_automation_targets"
branch_labels = depends_on = None


def upgrade() -> None:
    # Keep stale IDs so a deleted conversation can never silently start a new one.
    op.execute("""ALTER TABLE task_plans
        ADD COLUMN session_policy text NOT NULL DEFAULT 'new_session',
        ADD COLUMN conversation_id uuid,
        ADD CONSTRAINT task_plan_session CHECK (
            (session_policy='new_session' AND conversation_id IS NULL) OR
            (team_id IS NULL AND session_policy='existing_session' AND conversation_id IS NOT NULL) OR
            (team_id IS NULL AND session_policy='dedicated_session'))""")
    op.execute("""CREATE UNIQUE INDEX ux_task_plan_dedicated ON task_plans(conversation_id)
        WHERE session_policy='dedicated_session' AND conversation_id IS NOT NULL""")
    op.execute("""ALTER TABLE task_plan_runs ADD COLUMN session_policy text NOT NULL
        DEFAULT 'new_session' CHECK (session_policy IN ('new_session','existing_session','dedicated_session'))""")


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM task_plans WHERE session_policy<>'new_session')
          OR EXISTS (SELECT 1 FROM task_plan_runs WHERE session_policy<>'new_session') THEN
            RAISE EXCEPTION 'Bound session plans or history require 0124_automation_sessions';
        END IF;
    END $$""")
    op.execute("ALTER TABLE task_plan_runs DROP COLUMN session_policy")
    op.execute("""ALTER TABLE task_plans DROP CONSTRAINT task_plan_session,
        DROP COLUMN conversation_id, DROP COLUMN session_policy""")
