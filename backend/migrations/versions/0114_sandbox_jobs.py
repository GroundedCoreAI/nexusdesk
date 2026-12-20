"""Scoped offline execution evidence and one reservation per deployment."""

from alembic import op

revision = "0114_sandbox_jobs"
down_revision = "0113_execution_steps"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE sandbox_jobs (
            id uuid PRIMARY KEY, tenant_id text NOT NULL,business_id text NOT NULL,
            workspace_id text NOT NULL,actor text NOT NULL,resource text NOT NULL,
            origin text NOT NULL CHECK (origin IN ('live_run','skill_test')),
            request_id uuid NOT NULL, run_id uuid, round integer, tool_index integer, epoch bigint, fingerprint text NOT NULL,
            revision int NOT NULL, digest text NOT NULL, definition_digest text NOT NULL,
            image text NOT NULL, deployment text NOT NULL,
            profile text NOT NULL DEFAULT 'python-offline-v1',
            correlation_id uuid UNIQUE NOT NULL, handle text,
            status text NOT NULL DEFAULT 'accepted', cleanup text NOT NULL DEFAULT 'pending',
            cancelled boolean NOT NULL DEFAULT false, total_cents bigint,
            created_at timestamptz NOT NULL DEFAULT now(),
            check_at timestamptz NOT NULL DEFAULT now()+interval '100 seconds',
            expiry_bound timestamptz NOT NULL DEFAULT now()+interval '205 seconds',
            claim uuid, failures integer NOT NULL DEFAULT 0,
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE(tenant_id,business_id,workspace_id,actor,origin,request_id)
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX sandbox_reservation ON sandbox_jobs(deployment) WHERE cleanup <> 'verified'"
    )
    op.execute(
        "CREATE INDEX sandbox_scope ON sandbox_jobs(tenant_id,business_id,workspace_id,resource,updated_at)"
    )


def downgrade() -> None:
    op.execute("LOCK TABLE sandbox_jobs IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM sandbox_jobs) THEN
      RAISE EXCEPTION 'Retain sandbox execution evidence'; END IF; END $$""")
    op.drop_table("sandbox_jobs")
