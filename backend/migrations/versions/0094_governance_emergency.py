"""Add an append-only ledger for exact emergency intents and their lifecycle."""

from alembic import op

revision = "0094_governance_emergency"
down_revision = "0093_governance_simulation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE authorization_emergency_requests (
            id uuid PRIMARY KEY, tenant_id text NOT NULL, business_id text NOT NULL,
            workspace_id text NOT NULL, requester uuid NOT NULL, resource_id text NOT NULL,
            resource_version text NOT NULL, action text NOT NULL, reason text NOT NULL,
            requested_at timestamptz NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE authorization_emergency_events (
            id uuid PRIMARY KEY, request_id uuid NOT NULL REFERENCES authorization_emergency_requests(id),
            actor uuid NOT NULL, kind text NOT NULL CHECK (kind IN ('approved','used','revoked','reviewed')),
            occurred_at timestamptz NOT NULL, expires_at timestamptz,
            reviewed_use uuid REFERENCES authorization_emergency_events(id),
            CHECK ((kind='approved')=(expires_at IS NOT NULL)),
            CHECK ((kind='reviewed')=(reviewed_use IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX authorization_emergency_terminal
            ON authorization_emergency_events (request_id,kind)
            WHERE kind IN ('approved','revoked')
    """)
    op.execute("""
        CREATE UNIQUE INDEX authorization_emergency_review_once
            ON authorization_emergency_events (reviewed_use) WHERE reviewed_use IS NOT NULL
    """)
    op.execute("""
        CREATE INDEX authorization_emergency_event_history
            ON authorization_emergency_events (request_id,occurred_at DESC,id DESC)
    """)
    for table in ("authorization_emergency_requests", "authorization_emergency_events"):
        op.execute(f"""
            CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION reject_authorization_history_mutation()
        """)


def downgrade() -> None:
    op.execute("""
        LOCK TABLE authorization_emergency_requests,authorization_emergency_events
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM authorization_emergency_requests)
            THEN RAISE EXCEPTION 'Emergency evidence must be retained; use flag rollback';
            END IF;
        END $$
    """)
    op.drop_table("authorization_emergency_events")
    op.drop_table("authorization_emergency_requests")
