"""Persist conversation execution mode and engine session bindings."""

from alembic import op

revision = "0099_engine_sessions"
down_revision = "0098_runtime_worker_probes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE runtime_conversations
        ADD COLUMN session_mode text NOT NULL DEFAULT 'ephemeral',
        ADD COLUMN session_execution_config jsonb,
        ADD CONSTRAINT runtime_conversations_session_config_check CHECK (
            (session_mode = 'ephemeral' AND session_execution_config IS NULL)
            OR (
                session_mode = 'persistent'
                AND session_execution_config IS NOT NULL
                AND jsonb_typeof(session_execution_config) = 'object'
                AND authorization_owner_id IS NOT NULL
            )
        )
    """)
    op.execute("""
        CREATE TABLE runtime_engine_sessions (
            id uuid PRIMARY KEY,
            conversation_id uuid NOT NULL REFERENCES runtime_conversations(id) ON DELETE CASCADE,
            engine_session_id text,
            storage_key uuid NOT NULL UNIQUE,
            status text NOT NULL CHECK (status IN ('starting', 'ready', 'restore_failed', 'closed')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CHECK (status <> 'ready' OR nullif(btrim(engine_session_id), '') IS NOT NULL)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX runtime_engine_sessions_one_active
        ON runtime_engine_sessions (conversation_id)
        WHERE status <> 'closed'
    """)
    op.execute("""
        CREATE INDEX runtime_engine_sessions_conversation
        ON runtime_engine_sessions (conversation_id)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE runtime_engine_sessions")
    op.execute("""
        ALTER TABLE runtime_conversations
        DROP CONSTRAINT runtime_conversations_session_config_check,
        DROP COLUMN session_execution_config,
        DROP COLUMN session_mode
    """)
