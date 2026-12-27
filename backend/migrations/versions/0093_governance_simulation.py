"""Persist immutable scoped simulation inputs and coalesced operational alerts."""

from alembic import op

revision = "0093_governance_simulation"
down_revision = "0092_governance_batch"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE directory_sync_audit ADD COLUMN stream text")
    op.execute("""
        CREATE FUNCTION bind_directory_audit_stream() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.stream := NULLIF(current_setting('nexusdesk.directory_audit_stream', true),'');
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER bind_directory_audit_stream BEFORE INSERT ON directory_sync_audit
        FOR EACH ROW EXECUTE FUNCTION bind_directory_audit_stream()
    """)
    op.execute("""
        CREATE TABLE authorization_simulation_snapshots (
            id uuid PRIMARY KEY, tenant_id text NOT NULL, business_id text NOT NULL,
            workspace_id text NOT NULL, principal_id uuid NOT NULL,
            resource_id text NOT NULL, resource_version text NOT NULL,
            resource_type text NOT NULL, action text NOT NULL,
            revision bigint NOT NULL, effects jsonb NOT NULL, resource_enabled boolean NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE FUNCTION reject_authorization_history_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Authorization evidence is append-only';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER authorization_simulation_immutable
        BEFORE UPDATE OR DELETE OR TRUNCATE ON authorization_simulation_snapshots
        FOR EACH STATEMENT EXECUTE FUNCTION reject_authorization_history_mutation()
    """)
    op.execute("""
        CREATE TABLE authorization_governance_alerts (
            tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
            trigger text NOT NULL CHECK (trigger IN ('repeated_denials','broad_grant',
                'readiness_change','projection_failure','emergency_use')),
            window_start timestamptz NOT NULL, occurred_at timestamptz NOT NULL,
            correlation_id uuid NOT NULL,
            PRIMARY KEY (tenant_id,business_id,workspace_id,trigger,window_start)
        )
    """)


def downgrade() -> None:
    op.execute("""
        LOCK TABLE authorization_simulation_snapshots, authorization_governance_alerts
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM authorization_simulation_snapshots)
                OR EXISTS (SELECT 1 FROM authorization_governance_alerts)
            THEN RAISE EXCEPTION 'Governance evidence must be retained; use flag rollback';
            END IF;
        END $$
    """)
    op.execute("DROP TRIGGER bind_directory_audit_stream ON directory_sync_audit")
    op.execute("DROP FUNCTION bind_directory_audit_stream()")
    op.drop_column("directory_sync_audit", "stream")
    op.drop_table("authorization_governance_alerts")
    op.drop_table("authorization_simulation_snapshots")
    op.execute("DROP FUNCTION reject_authorization_history_mutation()")
