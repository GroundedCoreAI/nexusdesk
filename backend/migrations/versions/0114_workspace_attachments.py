"""Private workspace files. Run bindings double as expiring read grants."""

from alembic import op

revision = "0114_workspace_attachments"
down_revision = "0113_assistant_roles_merge"
branch_labels = depends_on = None


def upgrade():
    op.execute("""CREATE TABLE workspace_attachments (
        id uuid PRIMARY KEY, tenant_id text NOT NULL, business_id text NOT NULL,
        workspace_id text NOT NULL, principal_id text NOT NULL, name text NOT NULL,
        size_bytes integer NOT NULL, digest text NOT NULL, original bytea,
        bucket text, object_key text, ocr_text text, status text NOT NULL,
        error text, chars integer, parts integer, outline jsonb, grids jsonb,
        created_at timestamptz NOT NULL DEFAULT now(),
        retry_after timestamptz, expires_at timestamptz DEFAULT now()+interval '30 days',
        CHECK (status IN ('parsing','ready','failed','deleted'))
    )""")
    op.execute("CREATE INDEX workspace_files_queue ON workspace_attachments(status,created_at)")
    op.execute("CREATE INDEX workspace_files_expiry ON workspace_attachments(expires_at)")
    op.execute("""CREATE TABLE workspace_attachment_chunks (
        attachment_id uuid REFERENCES workspace_attachments ON DELETE CASCADE,
        n integer, content text NOT NULL, location jsonb NOT NULL,
        PRIMARY KEY(attachment_id,n))""")
    op.execute("""CREATE TABLE workspace_attachment_bindings (
        run_id uuid REFERENCES runtime_runs ON DELETE CASCADE,
        attachment_id uuid REFERENCES workspace_attachments ON DELETE CASCADE,
        PRIMARY KEY(run_id,attachment_id))""")
    op.execute("CREATE INDEX workspace_files_bound ON workspace_attachment_bindings(attachment_id)")
    op.execute(
        """ALTER TABLE ai_team_tasks ADD COLUMN attachment_ids uuid[] NOT NULL DEFAULT '{}'"""
    )


def downgrade():
    op.execute("ALTER TABLE ai_team_tasks DROP COLUMN attachment_ids")
    for name in ("bindings", "chunks"):
        op.execute("DROP TABLE workspace_attachment_" + name)
    op.execute("DROP TABLE workspace_attachments")
