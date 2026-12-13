"""Add scoped MENU/ACCESS grants."""

from alembic import op

revision = "0101_menu_access"
down_revision = "0100_connector_grants"
branch_labels = None
depends_on = None

_PRIOR = (
    "(resource_type = 'CONNECTOR' AND action = 'INVOKE') OR "
    "(resource_type = 'TOOL' AND action = 'INVOKE') OR "
    "(resource_type = 'SKILL' AND action = 'USE') OR "
    "(resource_type = 'METRIC' AND action = 'QUERY') OR "
    "(resource_type IN ('APPLICATION', 'TAB') AND action = 'ACCESS')"
)
_EXTENDED = _PRIOR + " OR (resource_type = 'MENU' AND action = 'ACCESS')"


def upgrade() -> None:
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _EXTENDED)


def downgrade() -> None:
    op.execute("LOCK TABLE resource_grants IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants WHERE resource_type = 'MENU') THEN
                RAISE EXCEPTION 'Menu grants must be retained. Roll forward with menu enforcement.';
            END IF;
        END $$;
    """)
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _PRIOR)
