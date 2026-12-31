"""Immutable private outputs. Keep lineage after attachment retention cleanup."""

from alembic import op

revision = "0124_codex_artifacts"
down_revision = "0123a_codex_gateway"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE codex_artifacts (
            id uuid PRIMARY KEY,
            correlation_id uuid NOT NULL REFERENCES codex_sandbox_runs,
            logical_name text NOT NULL, version integer NOT NULL CHECK(version > 0),
            parent_id uuid UNIQUE REFERENCES codex_artifacts,
            mime text NOT NULL, digest text NOT NULL, size_bytes integer NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            UNIQUE(correlation_id,logical_name),
            CHECK ((version=1) = (parent_id IS NULL))
        )
    """)
    op.execute("CREATE INDEX codex_artifact_runs ON codex_sandbox_runs(run_id)")
    op.execute("""
        CREATE TABLE codex_project_snapshots (
            id uuid PRIMARY KEY, correlation_id uuid UNIQUE NOT NULL REFERENCES codex_sandbox_runs,
            parent_id uuid UNIQUE REFERENCES codex_project_snapshots,
            version integer NOT NULL CHECK(version > 0), manifest jsonb NOT NULL,
            digest text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK ((version=1) = (parent_id IS NULL))
        )
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE codex_artifacts,codex_project_snapshots IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT FROM codex_artifacts)
        OR EXISTS (SELECT FROM codex_project_snapshots) THEN
        RAISE EXCEPTION 'Retain private artifact versions and project snapshots';
        END IF; END $$""")
    op.drop_table("codex_project_snapshots")
    op.drop_index("codex_artifact_runs", table_name="codex_sandbox_runs")
    op.drop_table("codex_artifacts")
