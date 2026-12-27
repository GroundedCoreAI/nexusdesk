"""Persist AI teams, membership and submitted team tasks."""

from alembic import op

revision = "0092_ai_teams"
down_revision = "0091_agent_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE ai_teams (
            id uuid PRIMARY KEY,
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            created_by text NOT NULL,
            name varchar(50) NOT NULL,
            description varchar(200) NOT NULL,
            identifier varchar(50),
            settings jsonb NOT NULL DEFAULT '{}',
            revision integer NOT NULL DEFAULT 1,
            owner_agent_id uuid,
            owner_user_id uuid,
            default_agent_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, business_id, workspace_id, identifier),
            UNIQUE (tenant_id, id),
            FOREIGN KEY (tenant_id, owner_user_id) REFERENCES enterprise_users (tenant_id, id)
                ON DELETE SET NULL (owner_user_id),
            CHECK (owner_agent_id IS NULL OR owner_user_id IS NULL)
        )
    """)
    op.execute("""
        CREATE TABLE ai_team_members (
            tenant_id text NOT NULL,
            team_id uuid NOT NULL,
            agent_id uuid NOT NULL,
            role varchar(128) NOT NULL,
            responsibility varchar(100) NOT NULL,
            position integer NOT NULL,
            joined_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (team_id, agent_id),
            FOREIGN KEY (tenant_id, team_id) REFERENCES ai_teams (tenant_id, id) ON DELETE CASCADE,
            FOREIGN KEY (tenant_id, agent_id) REFERENCES agents (tenant_id, id)
        )
    """)
    op.create_index("ix_ai_team_members_agent", "ai_team_members", ["agent_id"])
    op.execute("""
        ALTER TABLE ai_teams
          ADD FOREIGN KEY (id, default_agent_id) REFERENCES ai_team_members (team_id, agent_id)
              DEFERRABLE INITIALLY DEFERRED,
          ADD FOREIGN KEY (id, owner_agent_id) REFERENCES ai_team_members (team_id, agent_id)
              DEFERRABLE INITIALLY DEFERRED
    """)
    op.execute("""
        CREATE TABLE ai_team_tasks (
            team_id uuid NOT NULL REFERENCES ai_teams(id) ON DELETE CASCADE,
            id uuid NOT NULL,
            created_by text NOT NULL,
            content varchar(8000) NOT NULL,
            agent_name text NOT NULL,
            run_id uuid REFERENCES runtime_runs(id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (team_id, created_by, id)
        )
    """)
    op.create_index(
        "ix_ai_team_tasks_history", "ai_team_tasks", ["team_id", "created_by", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("ai_team_tasks")
    op.drop_constraint("ai_teams_id_default_agent_id_fkey", "ai_teams", type_="foreignkey")
    op.drop_constraint("ai_teams_id_owner_agent_id_fkey", "ai_teams", type_="foreignkey")
    op.drop_table("ai_team_members")
    op.drop_table("ai_teams")
