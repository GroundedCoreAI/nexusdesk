"""Track draft vector builds independently of published search indexes."""

from alembic import op

revision = "0082_knowledge_draft_index"
down_revision = "0081_knowledge_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE knowledge_bases ADD COLUMN draft_index_requested boolean NOT NULL DEFAULT false"
    )
    op.execute("ALTER TABLE knowledge_bases ADD COLUMN draft_vector_index jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN draft_vector_index")
    op.execute("ALTER TABLE knowledge_bases DROP COLUMN draft_index_requested")
