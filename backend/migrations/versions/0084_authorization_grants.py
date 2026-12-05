"""Add scoped Tool grants and tenant authorization revisions."""

from alembic import op

revision = "0084_authorization_grants"
down_revision = "0083_authorization_bindings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tenant_authorization_revisions (
            tenant_id varchar(128) PRIMARY KEY,
            revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
            ticket_lookup_enabled boolean NOT NULL DEFAULT true,
            readiness_id uuid,
            prepared_by uuid,
            prepared_at timestamptz,
            CHECK ((readiness_id IS NULL AND prepared_by IS NULL AND prepared_at IS NULL)
                OR (readiness_id IS NOT NULL AND prepared_by IS NOT NULL AND prepared_at IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE TABLE resource_grants (
            id uuid PRIMARY KEY,
            tenant_id varchar(128) NOT NULL,
            business_id varchar(128) NOT NULL,
            workspace_id varchar(128) NOT NULL,
            subject_type varchar(16) NOT NULL CHECK (subject_type IN ('USER', 'ROLE')),
            subject_id varchar(128) NOT NULL,
            resource_type varchar(32) NOT NULL DEFAULT 'TOOL' CHECK (resource_type = 'TOOL'),
            resource_id varchar(255) NOT NULL,
            resource_version varchar(64) NOT NULL,
            action varchar(64) NOT NULL DEFAULT 'INVOKE' CHECK (action = 'INVOKE'),
            effect varchar(8) NOT NULL CHECK (effect IN ('ALLOW', 'DENY')),
            status varchar(16) NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE', 'REVOKED', 'EXPIRED', 'DISABLED')),
            policy_version bigint NOT NULL CHECK (policy_version > 0),
            reason varchar(128) NOT NULL,
            effective_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz CHECK (expires_at > effective_at),
            created_by varchar(128) NOT NULL,
            updated_by varchar(128) NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            revoked_by varchar(128),
            revoked_at timestamptz
        )
    """)
    key = (
        "tenant_id,business_id,workspace_id,subject_type,subject_id,"
        "resource_type,resource_id,resource_version,action"
    )
    op.execute(
        f"CREATE UNIQUE INDEX uq_resource_grants_active ON resource_grants"
        f" ({key},effect) WHERE status = 'ACTIVE'"
    )
    op.execute(f"CREATE INDEX ix_resource_grants_lookup ON resource_grants ({key},status)")

    op.execute("""
        CREATE FUNCTION bump_authorization_revision() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO tenant_authorization_revisions(tenant_id, revision)
            VALUES (NEW.tenant_id, 1)
            ON CONFLICT (tenant_id) DO UPDATE
            SET revision=tenant_authorization_revisions.revision+1;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER authz_membership_revision AFTER UPDATE OF role, enabled ON enterprise_users
        FOR EACH ROW WHEN (OLD.role IS DISTINCT FROM NEW.role OR OLD.enabled IS DISTINCT FROM NEW.enabled)
        EXECUTE FUNCTION bump_authorization_revision()
    """)
    op.execute("""
        CREATE TRIGGER authz_agent_revision AFTER UPDATE OF published_version ON agents
        FOR EACH ROW WHEN (OLD.published_version IS DISTINCT FROM NEW.published_version)
        EXECUTE FUNCTION bump_authorization_revision()
    """)


def downgrade() -> None:
    op.execute(
        "LOCK TABLE resource_grants, tenant_authorization_revisions IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants)
                OR EXISTS (SELECT 1 FROM tenant_authorization_revisions)
            THEN
                RAISE EXCEPTION 'Authorization grants/revisions must be retained; use flag rollback';
            END IF;
        END $$
    """)
    op.execute("DROP TRIGGER authz_membership_revision ON enterprise_users")
    op.execute("DROP TRIGGER authz_agent_revision ON agents")
    op.execute("DROP FUNCTION bump_authorization_revision()")
    op.drop_table("resource_grants")
    op.drop_table("tenant_authorization_revisions")
