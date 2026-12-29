"""Durable per-plan ordering and conflict policies."""

from alembic import op

revision = "0125_automation_busy"
down_revision = "0124_automation_sessions"
branch_labels = depends_on = None


def upgrade() -> None:
    for table in ("task_plans", "task_plan_runs"):
        op.execute(f"""ALTER TABLE {table} ADD COLUMN busy_policy text
            CHECK (busy_policy IN ('queue','skip','coalesce','parallel')
            AND (busy_policy<>'parallel' OR session_policy='new_session'))""")
    op.execute("""ALTER TABLE task_plan_runs
        ADD COLUMN queue_order bigint GENERATED ALWAYS AS IDENTITY,
        ADD COLUMN coalesced_into_id uuid,
        ADD CONSTRAINT task_plan_merge CHECK (coalesced_into_id IS NULL OR
            (status='skipped' AND reason='coalesced' AND id<>coalesced_into_id))""")
    op.execute("""CREATE INDEX ix_task_plan_fifo ON task_plan_runs(plan_id,queue_order)
        WHERE status='pending' AND busy_policy='queue'""")
    # Keep the same readiness predicate for claiming, metrics and sleeping.
    op.execute("""CREATE VIEW task_plan_heads AS
        SELECT a.id,a.plan_id,a.retry_at FROM task_plan_runs a
        WHERE a.status='pending' AND (a.busy_policy IS DISTINCT FROM 'queue'
        OR NOT EXISTS (SELECT 1 FROM task_plan_runs earlier
            WHERE earlier.plan_id=a.plan_id AND earlier.status='pending'
            AND earlier.busy_policy='queue' AND earlier.queue_order<a.queue_order))""")


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM task_plans WHERE busy_policy IS NOT NULL)
          OR EXISTS (SELECT 1 FROM task_plan_runs WHERE busy_policy IS NOT NULL) THEN
            RAISE EXCEPTION 'Busy policies or history require 0125_automation_busy';
        END IF;
    END $$""")
    op.execute("DROP VIEW task_plan_heads")
    op.execute("""ALTER TABLE task_plan_runs DROP COLUMN queue_order,
        DROP COLUMN coalesced_into_id, DROP COLUMN busy_policy""")
    op.execute("ALTER TABLE task_plans DROP COLUMN busy_policy")
