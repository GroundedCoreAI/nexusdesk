"""Opt-in automation guardrails and occurrence approval."""

from alembic import op

revision = "0126_automation_guardrails"
down_revision = "0125_automation_busy"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE task_plans
        ADD COLUMN guardrails jsonb NOT NULL DEFAULT '{}',
        ADD COLUMN guard_check_at timestamptz,
        ADD COLUMN stop_reason text""")
    op.execute("""CREATE INDEX ix_plan_guard ON task_plans(guard_check_at)
        WHERE state='enabled' AND guard_check_at IS NOT NULL""")
    op.execute("""ALTER TABLE task_plan_runs
        ADD COLUMN approval_state text CHECK (approval_state IN ('pending','approved','rejected','expired')),
        ADD COLUMN approval_deadline timestamptz,
        ADD COLUMN reviewed_at timestamptz,
        ADD CONSTRAINT task_plan_review CHECK (
            (approval_state IS NULL)=(approval_deadline IS NULL)
            AND (status<>'admitted' OR approval_state IS NULL OR approval_state='approved'))""")
    op.execute("""CREATE INDEX ix_plan_gateway_run ON gateway_calls(run_id)
        WHERE run_id IS NOT NULL""")
    op.execute("""CREATE INDEX ix_plan_accepted_order ON task_plan_runs(plan_id,queue_order DESC)
        WHERE status='admitted'""")


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM task_plans WHERE guardrails<>'{}' OR stop_reason IS NOT NULL)
          OR EXISTS (SELECT 1 FROM task_plan_runs WHERE approval_state IS NOT NULL) THEN
            RAISE EXCEPTION 'Plan safeguards require 0126_automation_guardrails';
        END IF;
    END $$""")
    op.execute("DROP INDEX IF EXISTS ix_plan_gateway_run")
    op.execute("DROP INDEX ix_plan_accepted_order")
    op.execute("""ALTER TABLE task_plan_runs DROP COLUMN approval_state,
        DROP COLUMN approval_deadline, DROP COLUMN reviewed_at""")
    op.execute("""ALTER TABLE task_plans DROP COLUMN guardrails, DROP COLUMN guard_check_at,
        DROP COLUMN stop_reason""")
