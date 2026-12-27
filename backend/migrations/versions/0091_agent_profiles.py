"""Add employee profiles and formal work admission state."""

from alembic import op

revision = "0091_agent_profiles"
down_revision = "0090_application_tab_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing publication and archival checks still control eligibility.
    op.execute("ALTER TABLE agents ADD COLUMN work_enabled boolean NOT NULL DEFAULT true")
    op.create_unique_constraint("uq_agents_tenant_id", "agents", ["tenant_id", "id"])
    op.execute("""
        CREATE TABLE agent_profiles (
            agent_id uuid PRIMARY KEY,
            tenant_id text NOT NULL,
            employee_no varchar(64),
            job_title varchar(128),
            job_description text,
            department_namespace text,
            department_id uuid,
            owner_id uuid,
            work_scope text,
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, employee_no),
            FOREIGN KEY (tenant_id, agent_id) REFERENCES agents (tenant_id, id)
                ON DELETE CASCADE,
            FOREIGN KEY (tenant_id, department_namespace, department_id)
                REFERENCES directory_nodes (tenant_id, namespace, id),
            FOREIGN KEY (tenant_id, owner_id) REFERENCES enterprise_users (tenant_id, id)
                ON DELETE SET NULL (owner_id),
            CHECK ((department_namespace IS NULL) = (department_id IS NULL))
        )
    """)


def downgrade() -> None:
    op.drop_table("agent_profiles")
    op.drop_constraint("uq_agents_tenant_id", "agents", type_="unique")
    op.drop_column("agents", "work_enabled")
