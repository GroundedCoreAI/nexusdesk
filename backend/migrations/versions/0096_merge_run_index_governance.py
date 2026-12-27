"""Join the AI employee migration chain with the authorization governance chain.

Both chains branched off 0090_application_tab_grants and were developed
independently, so after merging them alembic sees two heads and
`alembic upgrade head` refuses to run. This revision performs no schema change;
it only records that the two heads are now one history.
"""

revision = "0096_merge_run_index_governance"
down_revision = ("0094_run_conversation_index", "0095_governance_review")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
