"""Join Codex sandbox metrics and desktop OIDC without modifying their schemas."""

revision = "0126_codex_oidc_merge"
down_revision = ("0125_codex_phase_metrics", "0122_desktop_oidc")
branch_labels = depends_on = None


def upgrade() -> None:
    """Both parents have applied their independent schema changes."""


def downgrade() -> None:
    """Restore both parent heads while preserving their data."""
