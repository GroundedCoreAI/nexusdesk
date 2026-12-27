"""Expand Knowledge ACL subjects while preserving the generic Tool constraints."""

from alembic import op

revision = "0087_knowledge_org_subjects"
down_revision = "0086_directory_projection"
branch_labels = None
depends_on = None

CONSTRAINT = "knowledge_acl_bindings_subject_type_check"


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, "knowledge_acl_bindings", type_="check")
    op.create_check_constraint(
        CONSTRAINT,
        "knowledge_acl_bindings",
        "subject_type IN ('USER', 'ROLE', 'ORGANIZATION', 'DEPARTMENT')",
    )


def downgrade() -> None:
    op.execute("LOCK TABLE knowledge_acl_bindings IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM knowledge_acl_bindings
                       WHERE subject_type IN ('ORGANIZATION', 'DEPARTMENT'))
            THEN
                RAISE EXCEPTION 'Organization ACL bindings exist; use configuration rollback';
            END IF;
        END $$
    """)
    op.drop_constraint(CONSTRAINT, "knowledge_acl_bindings", type_="check")
    op.create_check_constraint(
        CONSTRAINT, "knowledge_acl_bindings", "subject_type IN ('USER', 'ROLE')"
    )
