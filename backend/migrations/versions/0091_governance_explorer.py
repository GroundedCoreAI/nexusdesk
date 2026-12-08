"""Index validated decision scope and persist exact governance delegations."""

from alembic import op

revision = "0091_governance_explorer"
down_revision = "0090_application_tab_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE authorization_decision_records
            ADD COLUMN business_id text,
            ADD COLUMN workspace_id text,
            ADD COLUMN explorer_cursor uuid NOT NULL DEFAULT gen_random_uuid()
    """)
    op.execute("""
        CREATE FUNCTION bind_authorization_decision_scope() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.business_id := NULL;
            NEW.workspace_id := NULL;
            IF jsonb_typeof(NEW.decision->'business_id') = 'string'
                AND jsonb_typeof(NEW.decision->'workspace_id') = 'string'
                AND NEW.decision->>'tenant_id' = NEW.tenant_id
            THEN
                SELECT w.business_id, w.workspace_id INTO NEW.business_id, NEW.workspace_id
                FROM tenant_workspaces w
                WHERE w.tenant_id = NEW.tenant_id
                    AND w.business_id = NEW.decision->>'business_id'
                    AND w.workspace_id = NEW.decision->>'workspace_id';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER bind_authorization_decision_scope
        BEFORE INSERT OR UPDATE OF tenant_id, decision
        ON authorization_decision_records
        FOR EACH ROW EXECUTE FUNCTION bind_authorization_decision_scope()
    """)
    op.execute("""
        UPDATE authorization_decision_records SET decision = decision
        WHERE jsonb_typeof(decision->'business_id') = 'string'
            AND jsonb_typeof(decision->'workspace_id') = 'string'
            AND decision->>'tenant_id' = tenant_id
    """)
    op.execute("""
        CREATE INDEX ix_authorization_decisions_scope_page ON authorization_decision_records
            (tenant_id, business_id, workspace_id, created_at DESC, id DESC)
        WHERE business_id IS NOT NULL AND workspace_id IS NOT NULL
    """)
    op.execute("""
        CREATE UNIQUE INDEX ix_authorization_decisions_explorer_cursor
        ON authorization_decision_records (explorer_cursor)
    """)
    op.execute("""
        CREATE TABLE authorization_governance_delegations (
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            user_id uuid NOT NULL REFERENCES enterprise_users(id),
            operation text NOT NULL CHECK (operation IN (
                'explorer.read', 'explorer.export', 'batch.preview', 'batch.commit',
                'simulation.run', 'emergency.request', 'emergency.approve',
                'emergency.revoke', 'emergency.review'
            )),
            PRIMARY KEY (tenant_id, business_id, workspace_id, user_id, operation),
            FOREIGN KEY (tenant_id, business_id, workspace_id)
                REFERENCES tenant_workspaces(tenant_id, business_id, workspace_id),
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE authorization_governance_rate (
            tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
            user_id uuid NOT NULL, window_start timestamptz NOT NULL, calls integer NOT NULL,
            PRIMARY KEY (tenant_id, business_id, workspace_id, user_id)
        )
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE authorization_governance_delegations IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM authorization_governance_delegations) THEN
                RAISE EXCEPTION 'Governance delegations must be retained; use flag rollback';
            END IF;
        END $$
    """)
    op.drop_table("authorization_governance_rate")
    op.drop_table("authorization_governance_delegations")
    op.execute("DROP TRIGGER bind_authorization_decision_scope ON authorization_decision_records")
    op.execute("DROP FUNCTION bind_authorization_decision_scope()")
    op.drop_index("ix_authorization_decisions_scope_page")
    op.drop_index("ix_authorization_decisions_explorer_cursor")
    op.drop_column("authorization_decision_records", "explorer_cursor")
    op.drop_column("authorization_decision_records", "workspace_id")
    op.drop_column("authorization_decision_records", "business_id")
