"""Add APPLICATION/ACCESS and TAB/ACCESS pairs to scoped grants."""

from alembic import op

revision = "0090_application_tab_grants"
down_revision = "0089_sealed_metric_grants"
branch_labels = None
depends_on = None

_PRIOR = (
    "(resource_type = 'TOOL' AND action = 'INVOKE') OR "
    "(resource_type = 'SKILL' AND action = 'USE') OR "
    "(resource_type = 'METRIC' AND action = 'QUERY')"
)
_EXTENDED = _PRIOR + " OR (resource_type IN ('APPLICATION', 'TAB') AND action = 'ACCESS')"


def upgrade() -> None:
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _EXTENDED)


def downgrade() -> None:
    op.execute("LOCK TABLE resource_grants IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants WHERE resource_type IN ('APPLICATION','TAB'))
            THEN
                RAISE EXCEPTION 'Application and Tab grants must be retained; use flag rollback';
            END IF;
        END $$;
    """)
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _PRIOR)
