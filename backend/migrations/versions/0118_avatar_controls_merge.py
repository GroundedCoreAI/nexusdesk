"""Join avatar storage and runtime controls without rewriting deployed revisions."""

revision = "0118_avatar_controls_merge"
down_revision = ("0117_entity_avatars", "0117_runtime_controls")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
