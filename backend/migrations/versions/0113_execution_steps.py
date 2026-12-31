"""Private execution diagnostics. No public event or job schema changes."""

from alembic import op

revision = "0113_execution_steps"
down_revision = "0112_roles_service_merge"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE execution_step_streams (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
            origin text NOT NULL CHECK(origin IN ('live_run','skill_test','simulation')),
            origin_id uuid NOT NULL, actor text NOT NULL, resource text NOT NULL,
            run_id uuid REFERENCES runtime_runs(id) ON DELETE CASCADE,
            schema_version integer NOT NULL DEFAULT 1,
            last_seq bigint NOT NULL DEFAULT 0, floor_seq bigint NOT NULL DEFAULT 0,
            coverage text NOT NULL DEFAULT 'complete',
            CHECK ((origin='live_run' AND run_id IS NOT NULL AND run_id=origin_id)
                OR (origin<>'live_run' AND run_id IS NULL)),
            UNIQUE(tenant_id,business_id,workspace_id,origin,origin_id,actor,resource)
        )
    """)
    op.execute("CREATE UNIQUE INDEX execution_run_stream ON execution_step_streams(run_id)")
    op.execute("""
        CREATE TABLE execution_steps (
            stream_id bigint NOT NULL REFERENCES execution_step_streams(id) ON DELETE CASCADE,
            step_seq bigint NOT NULL, delivery_id text NOT NULL,
            step_id text NOT NULL, parent_id text, kind text NOT NULL, phase text NOT NULL,
            attempt bigint NOT NULL, round integer, tool_index integer, event_seq bigint,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(), duration_ms bigint,
            facts jsonb NOT NULL,
            PRIMARY KEY(stream_id,step_seq), UNIQUE(stream_id,delivery_id)
        )
    """)
    op.execute("CREATE INDEX execution_round ON execution_steps(stream_id,round,step_seq)")
    op.execute("CREATE INDEX execution_prune ON execution_steps(created_at)")


def downgrade() -> None:
    op.execute("LOCK TABLE execution_step_streams IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
          IF EXISTS(SELECT FROM execution_step_streams) THEN
            RAISE EXCEPTION 'Cannot downgrade with retained execution diagnostics';
          END IF;
        END $$
    """)
    op.drop_table("execution_steps")
    op.drop_table("execution_step_streams")
