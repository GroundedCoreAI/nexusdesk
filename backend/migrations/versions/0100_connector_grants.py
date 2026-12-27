"""Add scoped CONNECTOR/INVOKE grants."""

from alembic import op
from sqlalchemy import text

revision = "0100_connector_grants"
down_revision = "0099_business_roles"
branch_labels = None
depends_on = None

_PRIOR = (
    "(resource_type = 'TOOL' AND action = 'INVOKE') OR "
    "(resource_type = 'SKILL' AND action = 'USE') OR "
    "(resource_type = 'METRIC' AND action = 'QUERY') OR "
    "(resource_type IN ('APPLICATION', 'TAB') AND action = 'ACCESS')"
)
_EXTENDED = _PRIOR + " OR (resource_type = 'CONNECTOR' AND action = 'INVOKE')"


def upgrade() -> None:
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _EXTENDED)
    op.create_index(
        "resource_grants_connector_scope",
        "resource_grants",
        ["tenant_id", "business_id", "workspace_id", "resource_id", "resource_version"],
        postgresql_where=text("resource_type = 'CONNECTOR'"),
    )


def downgrade() -> None:
    op.execute("LOCK TABLE resource_grants IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants WHERE resource_type = 'CONNECTOR') THEN
                RAISE EXCEPTION 'Connector grants must be retained; use configuration rollback';
            END IF;
        END $$;
    """)
    op.drop_index("resource_grants_connector_scope", table_name="resource_grants")
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _PRIOR)
