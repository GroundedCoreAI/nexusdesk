"""Add Knowledge-owned ACL rules, revisions and enrollment state."""

from alembic import op

revision = "0085_knowledge_acl"
down_revision = "0084_authorization_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE knowledge_acl_revisions (
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
            PRIMARY KEY (tenant_id, business_id, workspace_id)
        )
    """)
    op.execute("""
        CREATE TABLE knowledge_acl_enrollments (
            kb_id uuid PRIMARY KEY,
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            disposition_id uuid NOT NULL,
            enrolled_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id,business_id,workspace_id)
                REFERENCES knowledge_acl_revisions (tenant_id,business_id,workspace_id)
        )
    """)
    op.execute("""
        CREATE TABLE knowledge_acl_bindings (
            id uuid PRIMARY KEY,
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            target_kind text NOT NULL CHECK (target_kind IN ('KB', 'DOCUMENT')),
            target_id uuid NOT NULL,
            subject_type text NOT NULL CHECK (subject_type IN ('USER', 'ROLE')),
            subject_id text NOT NULL,
            action text NOT NULL CHECK (action IN ('READ', 'SEARCH')),
            effect text NOT NULL CHECK (effect IN ('ALLOW', 'DENY')),
            status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','REVOKED','EXPIRED')),
            expires_at timestamptz,
            created_by uuid NOT NULL,
            updated_by uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            revoked_at timestamptz,
            FOREIGN KEY (tenant_id,business_id,workspace_id)
                REFERENCES knowledge_acl_revisions (tenant_id,business_id,workspace_id)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_knowledge_acl_active ON knowledge_acl_bindings (
            tenant_id,business_id,workspace_id,target_kind,target_id,action,
            subject_type,subject_id,effect
        ) WHERE status='ACTIVE'
    """)
    op.execute("""
        CREATE TABLE knowledge_acl_create_operations (
            tenant_id text NOT NULL,
            business_id text NOT NULL,
            workspace_id text NOT NULL,
            actor_id uuid NOT NULL,
            operation_id uuid NOT NULL,
            binding_id uuid NOT NULL REFERENCES knowledge_acl_bindings (id),
            requested_expiry timestamptz,
            PRIMARY KEY (tenant_id,business_id,workspace_id,actor_id,operation_id)
        )
    """)


def downgrade() -> None:
    op.execute("""
        LOCK TABLE knowledge_acl_create_operations, knowledge_acl_bindings,
            knowledge_acl_enrollments, knowledge_acl_revisions IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM knowledge_acl_revisions)
            THEN
                RAISE EXCEPTION 'Knowledge ACL state must be retained; use mode rollback';
            END IF;
        END $$
    """)
    op.drop_table("knowledge_acl_create_operations")
    op.drop_table("knowledge_acl_bindings")
    op.drop_table("knowledge_acl_enrollments")
    op.drop_table("knowledge_acl_revisions")
