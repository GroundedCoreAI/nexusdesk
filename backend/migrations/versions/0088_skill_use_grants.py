"""Permit the exact SKILL/USE grant pair alongside TOOL/INVOKE."""

from alembic import op

revision = "0088_skill_use_grants"
down_revision = "0087_knowledge_org_subjects"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("resource_grants_resource_type_check", "resource_grants", type_="check")
    op.drop_constraint("resource_grants_action_check", "resource_grants", type_="check")
    op.create_check_constraint(
        "resource_grants_type_action_check",
        "resource_grants",
        "(resource_type = 'TOOL' AND action = 'INVOKE') OR "
        "(resource_type = 'SKILL' AND action = 'USE')",
    )


def downgrade() -> None:
    op.execute("LOCK TABLE resource_grants IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants WHERE resource_type = 'SKILL') THEN
                RAISE EXCEPTION 'Skill grants must be retained; use flag rollback';
            END IF;
        END $$;
    """)
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint(
        "resource_grants_resource_type_check", "resource_grants", "resource_type = 'TOOL'"
    )
    op.create_check_constraint(
        "resource_grants_action_check", "resource_grants", "action = 'INVOKE'"
    )
