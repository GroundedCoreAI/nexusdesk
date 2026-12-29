"""Direct employee delivery and version-pinned team assignments."""

from alembic import op

revision = "0123_automation_targets"
down_revision = "0122_task_plans"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE task_plans
        ALTER COLUMN team_id DROP NOT NULL,
        ALTER COLUMN team_revision DROP NOT NULL,
        ALTER COLUMN timeout_minutes DROP NOT NULL,
        ADD COLUMN agent_id uuid GENERATED ALWAYS AS
            (CASE WHEN team_id IS NULL THEN executor_id END) STORED,
        ADD COLUMN mode text NOT NULL DEFAULT 'single',
        ADD COLUMN assignments jsonb NOT NULL DEFAULT '[]',
        ADD CONSTRAINT task_plan_target CHECK (
            (team_id IS NULL AND team_revision IS NULL AND timeout_minutes IS NULL
             AND mode='single' AND schedule->>'kind'<>'accepted')
            OR (team_id IS NOT NULL AND team_revision IS NOT NULL AND timeout_minutes IS NOT NULL)),
        ADD CONSTRAINT task_plan_assignments CHECK (
            (mode='single' AND assignments='[]'::jsonb)
            OR (mode IN ('serial','parallel') AND jsonb_array_length(assignments) BETWEEN 1 AND 10))""")
    op.execute("""ALTER TABLE task_plan_runs DROP CONSTRAINT task_plan_runs_check,
        ADD COLUMN direct_run_id uuid UNIQUE,
        ADD CONSTRAINT task_plan_receipt CHECK (
            num_nonnulls(task_id,direct_run_id) = CASE WHEN status='admitted' THEN 1 ELSE 0 END)""")


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM task_plans WHERE team_id IS NULL OR mode<>'single') THEN
            RAISE EXCEPTION 'Employee or collaborative plans require 0123_automation_targets';
        END IF;
    END $$""")
    op.execute("""ALTER TABLE task_plan_runs DROP CONSTRAINT task_plan_receipt,
        ADD CONSTRAINT task_plan_runs_check CHECK ((status='admitted')=(task_id IS NOT NULL)),
        DROP COLUMN direct_run_id""")
    op.execute("""ALTER TABLE task_plans
        DROP CONSTRAINT task_plan_target, DROP CONSTRAINT task_plan_assignments,
        DROP COLUMN mode, DROP COLUMN assignments, DROP COLUMN agent_id,
        ALTER COLUMN team_id SET NOT NULL, ALTER COLUMN team_revision SET NOT NULL,
        ALTER COLUMN timeout_minutes SET NOT NULL""")
