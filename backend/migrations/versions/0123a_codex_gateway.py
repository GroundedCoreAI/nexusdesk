"""Scoped sandbox authority, usage and write receipts."""

from alembic import op

revision = "0123a_codex_gateway"
down_revision = "0123_codex_sandbox_runs"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE codex_gateway_grants (
            correlation_id uuid PRIMARY KEY REFERENCES codex_sandbox_runs,
            handle text NOT NULL, epoch bigint NOT NULL, runtime_epoch bigint NOT NULL,
            model_hash text UNIQUE NOT NULL, mcp_hash text UNIQUE NOT NULL,
            expires_at timestamptz NOT NULL, profile_id uuid NOT NULL,
            profile_version integer NOT NULL, tools text[] NOT NULL,
            request_limit integer NOT NULL CHECK(request_limit > 0),
            requests integer NOT NULL DEFAULT 0 CHECK(requests BETWEEN 0 AND request_limit),
            output_limit integer NOT NULL CHECK(output_limit > 0),
            output_reserved integer NOT NULL DEFAULT 0 CHECK(output_reserved BETWEEN 0 AND output_limit),
            input_used bigint NOT NULL DEFAULT 0, output_used bigint NOT NULL DEFAULT 0
        )
    """)
    op.execute("""
        CREATE TABLE codex_gateway_operations (
            tenant_id text NOT NULL, operation_id uuid NOT NULL,
            correlation_id uuid NOT NULL REFERENCES codex_gateway_grants,
            digest text NOT NULL, approval_id uuid UNIQUE NOT NULL,
            state text NOT NULL CHECK(state IN ('approved','unknown','completed','failed')),
            updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY(tenant_id,operation_id)
        )
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE codex_gateway_grants IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT FROM codex_gateway_grants) THEN
        RAISE EXCEPTION 'Retain gateway authority and operation evidence';
        END IF; END $$""")
    op.drop_table("codex_gateway_operations")
    op.drop_table("codex_gateway_grants")
