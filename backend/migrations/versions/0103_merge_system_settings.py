"""Join the system settings migration chain with the merged integration chain.

The config-files branch added 0100_system_settings on top of 0099_engine_sessions
while integration merged that same revision into 0102_authz_engine_merge along
its workspace-authorization chain. After the branch merge alembic sees two heads
(0100_system_settings and 0102_authz_engine_merge) and refuses `upgrade head`.
This revision performs no schema change; it only records the single history.
"""

revision = "0103_system_settings_merge"
down_revision = ("0100_system_settings", "0102_authz_engine_merge")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
