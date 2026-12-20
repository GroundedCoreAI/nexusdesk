"""Tenant-owned departments independent of synchronized subject proof."""

from alembic import op

revision = "0108_local_departments"
down_revision = "0107_workspace_delivery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE local_departments (
            tenant_id text NOT NULL,
            id uuid NOT NULL,
            parent_id uuid,
            name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
            normalized_name text NOT NULL,
            lead_user_id uuid,
            revision bigint NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            retired_at timestamptz,
            PRIMARY KEY (tenant_id,id),
            FOREIGN KEY (tenant_id,parent_id) REFERENCES local_departments,
            CHECK (id <> parent_id)
        )
    """)
    op.execute("""CREATE UNIQUE INDEX local_department_roots
        ON local_departments(tenant_id,normalized_name)
        WHERE parent_id IS NULL AND retired_at IS NULL""")
    op.execute("""CREATE UNIQUE INDEX local_department_children
        ON local_departments(tenant_id,parent_id,normalized_name)
        WHERE parent_id IS NOT NULL AND retired_at IS NULL""")
    op.execute("""
        CREATE TABLE local_department_members (
            tenant_id text NOT NULL,
            department_id uuid NOT NULL,
            user_id uuid NOT NULL,
            PRIMARY KEY (tenant_id,department_id,user_id),
            FOREIGN KEY (tenant_id,department_id) REFERENCES local_departments,
            FOREIGN KEY (tenant_id,user_id) REFERENCES enterprise_users(tenant_id,id)
        )
    """)
    op.execute("""
        ALTER TABLE local_departments ADD CONSTRAINT local_department_lead
            FOREIGN KEY (tenant_id,id,lead_user_id) REFERENCES local_department_members
            DEFERRABLE INITIALLY DEFERRED
    """)
    op.execute("""
        CREATE TABLE local_department_receipts (
            tenant_id text NOT NULL,
            actor_id uuid NOT NULL,
            replay_id uuid NOT NULL,
            digest text NOT NULL,
            response jsonb NOT NULL,
            PRIMARY KEY (tenant_id,actor_id,replay_id)
        )
    """)


def downgrade() -> None:
    op.execute(
        "LOCK TABLE local_departments, local_department_members, local_department_receipts IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM local_departments)
                OR EXISTS (SELECT 1 FROM local_department_receipts) THEN
                RAISE EXCEPTION 'Retain local directory data until lossless restore is available';
            END IF;
        END $$
    """)
    op.drop_constraint("local_department_lead", "local_departments", type_="foreignkey")
    op.drop_table("local_department_receipts")
    op.drop_table("local_department_members")
    op.drop_table("local_departments")
