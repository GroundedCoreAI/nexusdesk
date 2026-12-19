"""Scoped custom actions and atomic role assignment receipts."""

from alembic import op

revision = "0109_role_actions"
down_revision = "0108_local_departments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Scope is derived from the role FK. A role cannot be reused outside its workspace.
    op.execute("""
        CREATE TABLE role_actions (
            role_id uuid REFERENCES business_roles(id) ON DELETE CASCADE,
            action_code text NOT NULL,
            PRIMARY KEY (role_id, action_code)
        )
    """)
    op.execute("""
        CREATE TABLE role_change_receipts (
            tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
            actor text NOT NULL, request_key uuid NOT NULL,
            payload_hash text NOT NULL, event_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id,business_id,workspace_id,actor,request_key)
        )
    """)


def downgrade() -> None:
    op.execute("""
        LOCK TABLE role_actions, role_change_receipts IN ACCESS EXCLUSIVE MODE;
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM role_actions) OR EXISTS (SELECT 1 FROM role_change_receipts)
            THEN RAISE EXCEPTION 'Retained role changes require reconciliation before rollback';
            END IF;
        END $$
    """)
    op.drop_table("role_change_receipts")
    op.drop_table("role_actions")
