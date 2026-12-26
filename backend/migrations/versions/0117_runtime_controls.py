"""Turn-bound worker commands and one-shot interactions."""

from alembic import op

revision = "0117_runtime_controls"
down_revision = "0116_conversation_files"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE runtime_worker_probes ADD COLUMN app_server_verified boolean NOT NULL DEFAULT false"
    )
    op.execute("""
        CREATE TABLE runtime_controls (
          id uuid PRIMARY KEY,
          run_id uuid NOT NULL REFERENCES runtime_runs(id) ON DELETE CASCADE,
          epoch bigint NOT NULL,
          turn uuid NOT NULL,
          kind text NOT NULL CHECK(kind IN ('channel','steer','command','file','input')),
          state text NOT NULL CHECK(state IN ('open','pending','queued','sending',
            'delivered','failed','expired','closed','uncertain')),
          client_id uuid,
          actor text,
          decision text,
          display jsonb NOT NULL DEFAULT '{}',
          answer text,
          created_at timestamptz NOT NULL DEFAULT now(),
          expires_at timestamptz NOT NULL,
          updated_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE(run_id,client_id)
        )
    """)
    op.execute(
        "CREATE INDEX runtime_controls_run ON runtime_controls(run_id,epoch,turn,created_at)"
    )
    op.execute(
        "CREATE INDEX runtime_controls_pending ON runtime_controls(expires_at) WHERE state IN ('open','pending','queued','sending')"
    )


def downgrade() -> None:
    op.drop_column("runtime_worker_probes", "app_server_verified")
    op.drop_table("runtime_controls")
