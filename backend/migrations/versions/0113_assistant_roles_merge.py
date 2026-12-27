"""Join the delegation queue and scoped permissions without rewriting deployed revisions."""

revision = "0113_assistant_roles_merge"
down_revision = ("0112_roles_service_merge", "0110_delegation_queue")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
