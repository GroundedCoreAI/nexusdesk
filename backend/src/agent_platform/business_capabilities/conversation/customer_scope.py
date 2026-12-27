"""Shared workbench filter. Aliases are internal constants."""

from typing import Literal


def customer_scope(alias: Literal["runtime_conversations", "r", "v"]) -> str:
    return """COALESCE(@.source,'business') IN ('business','open_platform')
    AND COALESCE(@.channel,'api') NOT IN ('workspace','console')
    AND @.external_id NOT LIKE 'ai-team-%'
    AND NOT (@.channel IS NULL AND @.external_id LIKE 'workspace-%')
    AND (@.authorization_owner_id IS NULL OR
        (@.authorization_owner_id=:bound_owner AND @.workspace_id=:bound_workspace))""".replace(
        "@.", alias + "."
    )
