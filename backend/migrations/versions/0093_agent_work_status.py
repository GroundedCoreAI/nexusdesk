"""Add the employee work status to agent profiles."""

from alembic import op

revision = "0093_agent_work_status"
down_revision = "0092_ai_teams"
branch_labels = None
depends_on = None

# working / idle mirror the console's 工作中 / 空闲 badges; error backs the 运行异常
# counter. The column is nullable so existing profiles keep their current meaning
# (unknown) instead of being silently reported as idle.
STATUSES = ("working", "idle", "error")


def upgrade() -> None:
    op.execute("ALTER TABLE agent_profiles ADD COLUMN work_status text")
    op.create_check_constraint(
        "agent_profiles_work_status_check",
        "agent_profiles",
        "work_status IS NULL OR work_status IN ('working', 'idle', 'error')",
    )


def downgrade() -> None:
    op.drop_constraint("agent_profiles_work_status_check", "agent_profiles", type_="check")
    op.drop_column("agent_profiles", "work_status")
