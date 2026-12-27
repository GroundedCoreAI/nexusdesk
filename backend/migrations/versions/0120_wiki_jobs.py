"""Per-library Wiki compilation queue and offline source checkpoints."""

from alembic import op

revision = "0120_wiki_jobs"
down_revision = "0119_knowledge_wiki"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE knowledge_wiki_settings
        ADD COLUMN next_scan timestamptz NOT NULL DEFAULT now(),
        ADD COLUMN snapshot text""")
    op.execute("""ALTER TABLE knowledge_wiki_pages
        ADD COLUMN source_document uuid,
        ADD COLUMN part int,
        ADD COLUMN generated_version int,
        ADD COLUMN fingerprint text,
        ADD CONSTRAINT wiki_source_part UNIQUE(kb_id,source_document,part)""")
    op.execute("""CREATE TABLE knowledge_wiki_jobs (
        id uuid PRIMARY KEY, kb_id uuid NOT NULL REFERENCES knowledge_wiki_settings(kb_id)
            ON DELETE CASCADE,
        generation bigint NOT NULL,
        mode text NOT NULL CHECK(mode IN ('full','incremental')),
        status text NOT NULL CHECK(status IN ('queued','running','completed','failed','cancelled')),
        created_at timestamptz NOT NULL DEFAULT now(),
        finished_at timestamptz,
        lease_until timestamptz,
        owner uuid,
        attempts int NOT NULL DEFAULT 0,
        total int NOT NULL DEFAULT 0,
        processed int NOT NULL DEFAULT 0,
        drafted int NOT NULL DEFAULT 0,
        protected int NOT NULL DEFAULT 0,
        target text,
        error_code text
    )""")
    op.execute("""CREATE UNIQUE INDEX wiki_active ON knowledge_wiki_jobs(kb_id)
        WHERE status IN ('queued','running')""")
    op.execute("CREATE INDEX wiki_job_history ON knowledge_wiki_jobs(kb_id,created_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE knowledge_wiki_jobs")
    op.execute("""ALTER TABLE knowledge_wiki_pages
        DROP COLUMN fingerprint,DROP COLUMN generated_version,
        DROP COLUMN part,DROP COLUMN source_document""")
    op.execute("ALTER TABLE knowledge_wiki_settings DROP COLUMN snapshot,DROP COLUMN next_scan")
