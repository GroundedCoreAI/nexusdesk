"""Add tenant-scoped organization directory projections."""

from alembic import op

revision = "0086_directory_projection"
down_revision = "0085_knowledge_acl"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_enterprise_users_tenant_id", "enterprise_users", ["tenant_id", "id"]
    )
    op.execute("""
        CREATE TABLE directory_sources (
            tenant_id text NOT NULL,
            namespace text NOT NULL,
            stream text NOT NULL,
            cursor bigint CHECK (cursor >= 0),
            digest bytea,
            observed_at timestamptz,
            quarantined boolean NOT NULL DEFAULT false,
            PRIMARY KEY (tenant_id, namespace),
            CHECK ((cursor IS NULL) = (digest IS NULL)),
            CHECK ((cursor IS NULL) = (observed_at IS NULL))
        )
    """)
    op.execute("""
        CREATE TABLE directory_nodes (
            tenant_id text NOT NULL,
            namespace text NOT NULL,
            id uuid NOT NULL,
            external_id text NOT NULL CHECK (octet_length(external_id) BETWEEN 1 AND 128),
            kind text NOT NULL CHECK (kind IN ('ORGANIZATION', 'DEPARTMENT')),
            parent_id uuid,
            active boolean NOT NULL DEFAULT true,
            PRIMARY KEY (tenant_id, namespace, id),
            UNIQUE (tenant_id, namespace, external_id),
            FOREIGN KEY (tenant_id, namespace) REFERENCES directory_sources,
            FOREIGN KEY (tenant_id, namespace, parent_id) REFERENCES directory_nodes
                DEFERRABLE INITIALLY DEFERRED
        )
    """)
    op.execute("""
        CREATE TABLE directory_memberships (
            tenant_id text NOT NULL,
            namespace text NOT NULL,
            node_id uuid NOT NULL,
            user_id uuid NOT NULL,
            valid_until timestamptz,
            removed_cursor bigint CHECK (removed_cursor >= 0),
            PRIMARY KEY (tenant_id, namespace, user_id, node_id),
            FOREIGN KEY (tenant_id, namespace, node_id) REFERENCES directory_nodes,
            FOREIGN KEY (tenant_id, user_id)
                REFERENCES enterprise_users (tenant_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE directory_reporting (
            tenant_id text NOT NULL,
            namespace text NOT NULL,
            user_id uuid NOT NULL,
            manager_id uuid NOT NULL CHECK (manager_id <> user_id),
            PRIMARY KEY (tenant_id, namespace, user_id),
            FOREIGN KEY (tenant_id, namespace) REFERENCES directory_sources,
            FOREIGN KEY (tenant_id, user_id)
                REFERENCES enterprise_users (tenant_id, id) ON DELETE CASCADE,
            FOREIGN KEY (tenant_id, manager_id)
                REFERENCES enterprise_users (tenant_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE directory_sync_audit (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            tenant_id text NOT NULL,
            namespace text NOT NULL,
            cursor bigint,
            reason text NOT NULL,
            revision bigint,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)


def downgrade() -> None:
    op.execute("""
        LOCK TABLE directory_sync_audit, directory_reporting, directory_memberships,
            directory_nodes, directory_sources IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM directory_sources)
                OR EXISTS (SELECT 1 FROM directory_sync_audit)
            THEN
                RAISE EXCEPTION 'Directory projection exists; retain rows when rolling back';
            END IF;
        END $$
    """)
    for table in (
        "directory_sync_audit",
        "directory_reporting",
        "directory_memberships",
        "directory_nodes",
        "directory_sources",
    ):
        op.drop_table(table)
    op.drop_constraint("uq_enterprise_users_tenant_id", "enterprise_users", type_="unique")
