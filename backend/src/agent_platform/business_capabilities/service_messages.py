"""Service and tool copy. Do not transform customer-provided content."""

from pathlib import Path

from agent_platform.core_platform.platform_services.i18n import Catalog, customer_language
from agent_platform.extension_contracts.tools import ToolDefinition

service_text = Catalog(Path(__file__).with_name("service_messages.json"))


def tool_language(row: dict) -> str:
    agent = (row.get("config") or {}).get("agent") or {}
    language = customer_language(
        (agent.get("config") or {}).get("reply_language"), row.get("input") or ""
    )
    return "en" if language == "hi" else language


def localized_tool(tool: ToolDefinition, row: dict) -> ToolDefinition:
    return tool.model_copy(update={"description": service_text.text(tool.name, tool_language(row))})
