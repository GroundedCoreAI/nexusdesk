"""Join workspace authorization and conversation engine session migrations."""

revision = "0102_authz_engine_merge"
down_revision = ("0101_menu_access", "0099_engine_sessions")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
