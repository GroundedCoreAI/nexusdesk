"""Join the team dispatch chain with the system settings merge head.

The team-management branch added 0103_team_dispatch on top of
0102_authz_engine_merge while integration converged its own chain through
0103_system_settings_merge. After the branch merge alembic sees two heads
(0103_team_dispatch and 0103_system_settings_merge) and refuses
`upgrade head`. This revision performs no schema change; it only records
the single history.
"""

revision = "0104_team_dispatch_merge"
down_revision = ("0103_team_dispatch", "0103_system_settings_merge")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
