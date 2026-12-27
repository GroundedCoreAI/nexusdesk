"""Persist scope-bound batch previews and idempotent commit outcomes."""

from alembic import op

revision = "0092_governance_batch"
down_revision = "0091_governance_explorer"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE authorization_bulk_previews (
            id uuid PRIMARY KEY, tenant_id text NOT NULL, business_id text NOT NULL,
            workspace_id text NOT NULL, user_id uuid NOT NULL,
            store text NOT NULL CHECK (store IN ('grants', 'knowledge')),
            digest text NOT NULL, revision bigint NOT NULL, commit_eligible boolean NOT NULL,
            expires_at timestamptz NOT NULL, consumed_at timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE authorization_bulk_replays (
            tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
            user_id uuid NOT NULL, store text NOT NULL, replay_key uuid NOT NULL,
            preview_id uuid NOT NULL, digest text NOT NULL, result jsonb NOT NULL,
            expires_at timestamptz NOT NULL,
            PRIMARY KEY (tenant_id,business_id,workspace_id,user_id,store,replay_key)
        )
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE authorization_bulk_replays IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM authorization_bulk_replays
                WHERE expires_at > statement_timestamp()) THEN
                RAISE EXCEPTION 'Unexpired governance replay evidence must be retained; use flag rollback';
            END IF;
        END $$
    """)
    op.drop_table("authorization_bulk_replays")
    op.drop_table("authorization_bulk_previews")
