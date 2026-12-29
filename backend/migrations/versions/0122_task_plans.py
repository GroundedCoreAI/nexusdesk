"""Owner-scoped work plans and durable admission decisions."""

from alembic import op

revision = "0122_task_plans"
down_revision = "0121_wiki_governance"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE task_plans (
        id uuid PRIMARY KEY, tenant_id text NOT NULL, business_id text NOT NULL,
        workspace_id text NOT NULL, owner_id uuid NOT NULL, actor text NOT NULL,
        team_id uuid NOT NULL, team_revision int NOT NULL,
        executor_id uuid NOT NULL, executor_version int NOT NULL,
        revision int NOT NULL DEFAULT 1, name text NOT NULL, instruction text NOT NULL,
        timeout_minutes int NOT NULL, schedule jsonb NOT NULL, next_due_at timestamptz,
        state text NOT NULL CHECK (state IN ('draft','enabled','paused','finished','archived')),
        created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY (tenant_id, team_id) REFERENCES ai_teams(tenant_id,id)
    )""")
    op.execute("""CREATE INDEX ix_task_plan_owner ON task_plans
        (tenant_id,business_id,workspace_id,owner_id,updated_at DESC)""")
    op.execute("""CREATE INDEX ix_task_plan_due ON task_plans(next_due_at)
        WHERE state='enabled' AND next_due_at IS NOT NULL""")
    op.execute("""CREATE UNIQUE INDEX ux_task_plan_accept ON task_plans(team_id, owner_id)
        WHERE state='enabled' AND schedule->>'kind'='accepted'""")
    op.execute("""CREATE TABLE task_plan_runs (
        id uuid PRIMARY KEY, plan_id uuid NOT NULL REFERENCES task_plans(id),
        revision int NOT NULL, source text NOT NULL CHECK (source IN ('manual','schedule','accepted')),
        dedupe_key text NOT NULL, source_task_id uuid, scheduled_at timestamptz NOT NULL,
        status text NOT NULL CHECK(status IN ('pending','admitted','failed','skipped','blocked','cancelled')),
        reason text, attempts int NOT NULL DEFAULT 0, retry_at timestamptz NOT NULL DEFAULT now(),
        created_at timestamptz NOT NULL DEFAULT now(), decided_at timestamptz,
        task_id uuid UNIQUE, UNIQUE(plan_id,source,dedupe_key),
        CHECK ((status='admitted') = (task_id IS NOT NULL))
    )""")
    op.execute("""CREATE INDEX ix_task_plan_pending ON task_plan_runs(retry_at)
        WHERE status='pending'""")
    op.execute("CREATE INDEX ix_task_plan_history ON task_plan_runs(plan_id,created_at DESC)")


def downgrade() -> None:
    op.drop_table("task_plan_runs")
    op.drop_table("task_plans")
