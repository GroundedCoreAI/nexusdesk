"""Version-specific validity dates and append-only review events."""

from alembic import op

revision = "0121_wiki_governance"
down_revision = "0120_wiki_jobs"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE knowledge_wiki_revisions ADD COLUMN valid_until date")
    op.execute("""CREATE TABLE knowledge_wiki_reviews (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        page_id uuid NOT NULL,
        version int NOT NULL,
        action text NOT NULL CHECK(action IN ('publish','return','withdraw')),
        actor text NOT NULL,
        reason text NOT NULL CHECK(length(reason)<=1000),
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        FOREIGN KEY(page_id,version) REFERENCES knowledge_wiki_revisions(page_id,version)
            ON DELETE CASCADE,
        UNIQUE(page_id,version,action)
    )""")


def downgrade() -> None:
    op.execute("DROP TABLE knowledge_wiki_reviews")
    op.execute("ALTER TABLE knowledge_wiki_revisions DROP COLUMN valid_until")
