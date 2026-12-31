"""Independent Codex reservations and terminal outbox."""

from alembic import op

revision = "0123_codex_sandbox_runs"
down_revision = "0122_sandbox_wiki_merge"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE codex_sandbox_runs (
            correlation_id uuid PRIMARY KEY,
            tenant_id text NOT NULL, business_id text NOT NULL,
            workspace_id text NOT NULL, actor text NOT NULL, run_id uuid NOT NULL,
            execution_id uuid NOT NULL, attempt integer NOT NULL CHECK (attempt > 0),
            fingerprint text NOT NULL, deployment text NOT NULL,
            image text NOT NULL, policy text NOT NULL, deadline timestamptz NOT NULL,
            handle text, owner uuid, epoch bigint NOT NULL DEFAULT 0, lease_until timestamptz,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            command_at timestamptz, revoked_at timestamptz,
            status text NOT NULL DEFAULT 'queued' CHECK (status IN
                ('queued','creating','ready','running','succeeded','cancelled',
                 'timed_out','failed','uncertain')),
            cleanup text NOT NULL DEFAULT 'none' CHECK (cleanup IN
                ('none','pending','unknown','verified')),
            CHECK ((status IN ('queued','creating','ready','running')) = (revoked_at IS NULL)),
            CHECK ((status='queued') = (cleanup='none')),
            CHECK (cleanup <> 'verified' OR revoked_at IS NOT NULL),
            UNIQUE (execution_id, attempt), UNIQUE (deployment, handle)
        )
    """)
    op.execute("""
        CREATE INDEX codex_pending ON codex_sandbox_runs(deployment, lease_until, deadline)
        WHERE cleanup <> 'verified'
    """)
    op.execute("""
        CREATE TABLE codex_sandbox_terminals (
            correlation_id uuid PRIMARY KEY REFERENCES codex_sandbox_runs,
            outcome text NOT NULL, recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE codex_sandbox_runs IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT FROM codex_sandbox_runs) THEN
        RAISE EXCEPTION 'Retain Codex execution evidence';
        END IF; END $$""")
    op.drop_table("codex_sandbox_terminals")
    op.drop_table("codex_sandbox_runs")
