"""Add `channel` so the records list can tell where a conversation came from.

`source` answers *why* a conversation exists (business / playground / debug /
open_platform), not *where* it was opened. A workspace employee chat and a real
customer chat through a service application are both `business`, so operators
looking at an AI employee's records could not tell which one they were reading.

`channel` is intentionally nullable: the runtime's unbound submission path
(`agent_runtime/repository.py`) inserts conversations in a single statement
without it, and pre-existing rows predate the column. Every read path falls back
to the same derivation this migration uses for the backfill, so no row is ever
blank — but the column stays nullable so neither path has to be rewritten.
"""

import sqlalchemy as sa
from alembic import op

revision = "0097_conversation_channel"
down_revision = "0096_merge_run_index_governance"
branch_labels = None
depends_on = None

COLUMN = "channel"
CONSTRAINT = "runtime_conversations_channel_check"
CHANNELS = ("console", "workspace", "application", "api")

# KEEP IN SYNC with derive_channel() in
# business_capabilities/conversation/service.py — the read path uses the same
# rule, so a backfilled row and a derived row always agree.
DERIVE = """
    CASE
        WHEN source IN ('playground', 'debug') THEN 'console'
        WHEN application_id IS NOT NULL THEN 'application'
        WHEN source = 'business' AND left(external_id, 10) = 'workspace-' THEN 'workspace'
        ELSE 'api'
    END
"""


def upgrade() -> None:
    op.add_column("runtime_conversations", sa.Column(COLUMN, sa.Text(), nullable=True))
    op.create_check_constraint(
        CONSTRAINT,
        "runtime_conversations",
        "channel IS NULL OR channel IN ('console', 'workspace', 'application', 'api')",
    )
    # Legacy rows keep working either way; the backfill just makes the stored
    # value match what the API would have derived on read.
    op.execute(
        f"UPDATE runtime_conversations SET {COLUMN} = {DERIVE} WHERE {COLUMN} IS NULL"
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, "runtime_conversations", type_="check")
    op.drop_column("runtime_conversations", COLUMN)
