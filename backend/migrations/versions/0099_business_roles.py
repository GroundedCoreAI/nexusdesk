"""Add workspace business roles for resource policy subjects."""

from alembic import op

revision = "0099_business_roles"
down_revision = "0098_runtime_worker_probes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE business_roles (
            id uuid PRIMARY KEY,
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
            retired_at timestamptz,
            FOREIGN KEY (tenant_id,business_id,workspace_id)
                REFERENCES tenant_workspaces (tenant_id,business_id,workspace_id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_business_roles_active_name
        ON business_roles (tenant_id,business_id,workspace_id,lower(name))
        WHERE retired_at IS NULL
    """)
    op.execute("""
        CREATE TABLE business_role_members (
            role_id uuid REFERENCES business_roles (id) ON DELETE CASCADE,
            user_id uuid REFERENCES enterprise_users (id) ON DELETE CASCADE,
            PRIMARY KEY (role_id,user_id)
        )
    """)
    op.execute("CREATE INDEX ix_business_role_members_user ON business_role_members (user_id)")
    for table, subjects in (
        ("resource_grants", "'USER','ROLE','BUSINESS_ROLE'"),
        ("knowledge_acl_bindings", "'USER','ROLE','ORGANIZATION','DEPARTMENT','BUSINESS_ROLE'"),
    ):
        constraint = f"{table}_subject_type_check"
        op.drop_constraint(constraint, table, type_="check")
        op.create_check_constraint(constraint, table, f"subject_type IN ({subjects})")


def downgrade() -> None:
    op.execute("LOCK TABLE resource_grants, knowledge_acl_bindings IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants WHERE subject_type='BUSINESS_ROLE')
               OR EXISTS (SELECT 1 FROM knowledge_acl_bindings WHERE subject_type='BUSINESS_ROLE')
               OR EXISTS (SELECT 1 FROM business_roles)
            THEN
                RAISE EXCEPTION 'Business role policy history exists; use configuration rollback';
            END IF;
        END $$
    """)
    for table, subjects in (
        ("resource_grants", "'USER','ROLE'"),
        ("knowledge_acl_bindings", "'USER','ROLE','ORGANIZATION','DEPARTMENT'"),
    ):
        constraint = f"{table}_subject_type_check"
        op.drop_constraint(constraint, table, type_="check")
        op.create_check_constraint(constraint, table, f"subject_type IN ({subjects})")
    op.drop_table("business_role_members")
    op.drop_table("business_roles")
