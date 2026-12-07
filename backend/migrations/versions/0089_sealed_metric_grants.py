"""Add sealed Metric snapshots and the exact METRIC/QUERY grant pair."""

from alembic import op

revision = "0089_sealed_metric_grants"
down_revision = "0088_skill_use_grants"
branch_labels = None
depends_on = None

_PRIOR = (
    "(resource_type = 'TOOL' AND action = 'INVOKE') OR (resource_type = 'SKILL' AND action = 'USE')"
)
_EXTENDED = _PRIOR + " OR (resource_type = 'METRIC' AND action = 'QUERY')"


def upgrade() -> None:
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _EXTENDED)
    op.execute("""
        CREATE TABLE sealed_run_count_snapshots (
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            day date NOT NULL,
            counts jsonb NOT NULL CHECK (jsonb_typeof(counts) = 'object'),
            PRIMARY KEY (tenant_id,business_id,workspace_id,day)
        )
    """)
    op.execute("""
        CREATE FUNCTION prevent_metric_snapshot_changes() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Sealed Metric snapshots are immutable';
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER sealed_metric_snapshot_immutable
        BEFORE UPDATE OR DELETE ON sealed_run_count_snapshots FOR EACH ROW
        EXECUTE FUNCTION prevent_metric_snapshot_changes()
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE resource_grants, sealed_run_count_snapshots IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM resource_grants WHERE resource_type='METRIC')
                OR EXISTS (SELECT 1 FROM sealed_run_count_snapshots) THEN
                RAISE EXCEPTION 'Metric grants and snapshots must be retained; use flag rollback';
            END IF;
        END $$;
    """)
    op.drop_table("sealed_run_count_snapshots")
    op.execute("DROP FUNCTION prevent_metric_snapshot_changes()")
    op.drop_constraint("resource_grants_type_action_check", "resource_grants", type_="check")
    op.create_check_constraint("resource_grants_type_action_check", "resource_grants", _PRIOR)
