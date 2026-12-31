"""Join sandbox execution and Wiki governance without changing either schema."""

revision = "0122_sandbox_wiki_merge"
down_revision = ("0121_wiki_governance", "0114_sandbox_jobs")
branch_labels = depends_on = None


def upgrade() -> None:
    """Both parents have already applied their independent changes."""


def downgrade() -> None:
    """Return to the two parent heads without dropping their data."""
