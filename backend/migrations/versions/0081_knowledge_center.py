"""Knowledge Center: business metadata, applications and review governance.

``knowledge_bases`` has never had a ``spec`` column: 0002 created only
id/tenant_id/name/enabled/created_at and 0019 added the retrieval
configuration (settings/published_settings/revision).  ``spec`` deliberately
holds business metadata only (category, tags, status, description, owner) and
must never be confused with ``settings``, which configures retrieval.

The other two tables back the "consumption" and "governance" tabs.  Search
telemetry (knowledge_search_logs) is intentionally left for phase two.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0081_knowledge_center"
down_revision = "0080_skill_usage_ratings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_bases",
        sa.Column("spec", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
    )

    op.create_table(
        "knowledge_applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "knowledge_base_ids",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "agent_ids",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "retrieval",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "filters",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("citation_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "access",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "name", name="knowledge_applications_tenant_name"),
    )
    op.create_index(
        "knowledge_applications_tenant", "knowledge_applications", ["tenant_id"]
    )

    op.create_table(
        "knowledge_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("kb_id", sa.Uuid(), nullable=True),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("submitter", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column(
            "quality_report",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("reviewer", sa.Text(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "knowledge_reviews_tenant_status", "knowledge_reviews", ["tenant_id", "status"]
    )


def downgrade() -> None:
    op.drop_index("knowledge_reviews_tenant_status", table_name="knowledge_reviews")
    op.drop_table("knowledge_reviews")
    op.drop_index("knowledge_applications_tenant", table_name="knowledge_applications")
    op.drop_table("knowledge_applications")
    op.drop_column("knowledge_bases", "spec")
