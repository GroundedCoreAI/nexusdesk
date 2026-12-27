"""Versioned tenant settings and immutable group revisions."""

from alembic import op

revision = "0100_system_settings"
down_revision = "0099_engine_sessions"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE system_settings (
        tenant_id text NOT NULL, group_key text NOT NULL, version bigint NOT NULL DEFAULT 0,
        overrides jsonb NOT NULL DEFAULT '{}'::jsonb, PRIMARY KEY (tenant_id, group_key)
    )""")
    op.execute("""CREATE TABLE system_setting_revisions (
        tenant_id text NOT NULL, group_key text NOT NULL, version bigint NOT NULL,
        overrides jsonb NOT NULL, actor text NOT NULL, operation text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id,group_key,version)
    )""")


def downgrade():
    op.drop_table("system_setting_revisions")
    op.drop_table("system_settings")
