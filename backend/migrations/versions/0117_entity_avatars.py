"""Workspace-scoped avatar images for AI employees and teams.

A polymorphic table keeps image bytes out of the frequently selected ``agents``
and ``ai_teams`` rows: list queries only touch the small digest when building
avatar URLs.  Each entity holds at most one ``official`` row (resource bundle)
and one ``upload`` row (operator upload); reads prefer the upload so restoring
the default only has to delete it.
"""

from alembic import op

revision = "0117_entity_avatars"
down_revision = "0116_conversation_files"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE entity_avatars (
        tenant_id text NOT NULL,
        business_id text NOT NULL,
        workspace_id text NOT NULL,
        entity_type text NOT NULL,
        entity_id uuid NOT NULL,
        mime text NOT NULL,
        bytes bytea NOT NULL,
        digest text NOT NULL,
        source text NOT NULL DEFAULT 'official',
        updated_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (tenant_id, business_id, workspace_id, entity_type, entity_id, source),
        CHECK (entity_type IN ('agent', 'team')),
        CHECK (source IN ('official', 'upload')),
        CHECK (octet_length(bytes) > 0)
    )""")


def downgrade() -> None:
    op.drop_table("entity_avatars")
