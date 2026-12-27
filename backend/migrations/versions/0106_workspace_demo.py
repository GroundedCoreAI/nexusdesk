"""Record first-boot decisions independently of removable example data."""

from alembic import op

revision = "0106_workspace_demo"
down_revision = "0105_team_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE workspace_demo_installations (
        tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
        state text NOT NULL CHECK (state IN ('drafts','published','skipped')),
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(tenant_id,business_id,workspace_id)
    )""")


def downgrade() -> None:
    op.execute("DROP TABLE workspace_demo_installations")
