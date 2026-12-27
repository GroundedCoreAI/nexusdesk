"""Opt-in Wiki settings, page heads and append-only evidence-bearing revisions."""

from alembic import op

revision = "0119_knowledge_wiki"
down_revision = "0118_avatar_controls_merge"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE knowledge_wiki_settings (
            kb_id uuid PRIMARY KEY REFERENCES knowledge_bases(id) ON DELETE CASCADE,
            enabled boolean NOT NULL DEFAULT false,
            auto_update boolean NOT NULL DEFAULT false,
            generation bigint NOT NULL CHECK(generation>0)
        )""")
    op.execute("""
        CREATE TABLE knowledge_wiki_pages (
            id uuid PRIMARY KEY,
            kb_id uuid NOT NULL REFERENCES knowledge_wiki_settings(kb_id) ON DELETE CASCADE,
            head int NOT NULL CHECK(head>0),
            published int CHECK(published BETWEEN 1 AND head)
        )""")
    op.execute("CREATE INDEX wiki_library_pages ON knowledge_wiki_pages(kb_id,id)")
    op.execute("""
        CREATE TABLE knowledge_wiki_revisions (
            page_id uuid NOT NULL REFERENCES knowledge_wiki_pages(id) ON DELETE CASCADE,
            version int NOT NULL CHECK(version>0),
            title text NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 180),
            body text NOT NULL CHECK(length(body) BETWEEN 1 AND 100000),
            author text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY(page_id,version)
        )""")
    for pointer in ("head", "published"):
        op.execute(f"""ALTER TABLE knowledge_wiki_pages ADD CONSTRAINT wiki_{pointer}_fk
            FOREIGN KEY(id,{pointer}) REFERENCES knowledge_wiki_revisions(page_id,version)
            DEFERRABLE INITIALLY DEFERRED""")
    # Deliberately retain evidence IDs after upstream deletion. A missing chunk blocks reads.
    op.execute("""
        CREATE TABLE knowledge_wiki_evidence (
            page_id uuid NOT NULL,
            version int NOT NULL,
            document_id uuid NOT NULL,
            published_version int NOT NULL CHECK(published_version>0),
            chunk_id uuid NOT NULL,
            digest text NOT NULL,
            PRIMARY KEY(page_id,version,chunk_id),
            FOREIGN KEY(page_id,version) REFERENCES knowledge_wiki_revisions(page_id,version)
                ON DELETE CASCADE
        )""")
    op.execute(
        "CREATE INDEX wiki_source_lookup ON knowledge_wiki_evidence(document_id,published_version)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE knowledge_wiki_evidence")
    for pointer in ("head", "published"):
        op.execute(f"ALTER TABLE knowledge_wiki_pages DROP CONSTRAINT wiki_{pointer}_fk")
    op.execute("DROP TABLE knowledge_wiki_revisions")
    op.execute("DROP TABLE knowledge_wiki_pages")
    op.execute("DROP TABLE knowledge_wiki_settings")
