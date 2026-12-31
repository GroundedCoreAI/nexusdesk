"""One-time desktop consent, code exchange and rotating refresh families."""

from alembic import op

revision = "0122_desktop_oidc"
down_revision = "0121_wiki_governance"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE oidc_requests (
        handle_hash text PRIMARY KEY,
        tenant_id text NOT NULL,
        issuer text NOT NULL,
        browser_hash text NOT NULL,
        params jsonb NOT NULL,
        expires_at timestamptz NOT NULL,
        code_hash text UNIQUE,
        source text CHECK (source IN ('local','sso')),
        web_session_id uuid,
        user_id uuid REFERENCES enterprise_users(id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX oidc_request_expiry ON oidc_requests(tenant_id,expires_at)")
    op.execute("""CREATE TABLE oidc_grants (
        id uuid PRIMARY KEY,
        tenant_id text NOT NULL,
        issuer text NOT NULL,
        scope text NOT NULL,
        local_id uuid UNIQUE REFERENCES local_admin_sessions(id) ON DELETE CASCADE,
        sso_id uuid UNIQUE REFERENCES enterprise_sessions(id) ON DELETE CASCADE,
        access_hash text UNIQUE NOT NULL,
        access_until timestamptz NOT NULL,
        expires_at timestamptz NOT NULL,
        CHECK ((local_id IS NULL) <> (sso_id IS NULL))
    )""")
    op.execute("""CREATE TABLE oidc_refresh (
        token_hash text PRIMARY KEY,
        grant_id uuid NOT NULL REFERENCES oidc_grants(id) ON DELETE CASCADE,
        used boolean NOT NULL DEFAULT false
    )""")
    op.execute("CREATE INDEX oidc_refresh_grant ON oidc_refresh(grant_id)")


def downgrade() -> None:
    op.execute("DELETE FROM local_admin_sessions WHERE id IN (SELECT local_id FROM oidc_grants)")
    op.execute("DELETE FROM enterprise_sessions WHERE id IN (SELECT sso_id FROM oidc_grants)")
    op.execute("DROP TABLE oidc_refresh")
    op.execute("DROP TABLE oidc_grants")
    op.execute("DROP TABLE oidc_requests")
