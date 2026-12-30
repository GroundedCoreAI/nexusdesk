import re
from typing import Protocol

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from agent_platform.core_platform.agent_runtime.schemas import RuntimeFault
from agent_platform.core_platform.platform_services.i18n import customer_language
from agent_platform.core_platform.platform_services.platform_messages import platform_text
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


class ChatModel(Protocol):
    async def ainvoke(self, messages: list[BaseMessage]) -> AIMessage: ...


class DemoModel:
    """Deterministic plumbing demo. Never represents real model or business results."""

    is_demo = True

    #: Application skill lookups the demo model can drive, so the example
    #: applications demonstrate their HTTP skill chain against mock-business
    #: without a real model backend. Each entry: keyword, tool name, argument
    #: name, fixture-ID regex, fallback fixture ID.
    _SKILL_ROUTES: tuple[tuple[str, str, str, str, str], ...] = (
        (r"订单|訂單|\border\b", "order_lookup", "order_no", r"PO\d+", "PO20261110001"),
        (r"行程|\btrip\b", "trip_lookup", "trip_no", r"TR\d+", "TR20261110001"),
        (r"作品|\bwork status\b", "content_status", "work_id", r"WK\d+", "WK20261110001"),
        (r"角色|\bplayer\b", "player_lookup", "role_id", r"ROLE-\d+", "ROLE-1001"),
    )

    def __init__(self, schemas=None):
        self.available = {s["function"]["name"] for s in (schemas or [])}

    async def ainvoke(self, messages):
        user_text = next(
            (str(msg.content) for msg in reversed(messages) if isinstance(msg, HumanMessage)), ""
        )
        locale = customer_language(None, user_text)
        if locale == "hi":
            locale = "en"
        if isinstance(messages[-1], ToolMessage):
            return AIMessage(
                content=platform_text.text("demo_tool", locale) + str(messages[-1].content)
            )
        text = str(messages[-1].content)
        if text.strip() == "/demo-replay":
            if "ticket_lookup" not in self.available:
                return AIMessage(
                    content="[Demo] Enable ticket_lookup on the published employee to run /demo-replay."
                )
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "demo_replay_lookup",
                        "name": "ticket_lookup",
                        "args": {"ticket_id": "00000000-0000-4000-8000-000000000000"},
                    }
                ],
            )
        demo_query = bool(re.search(r"查[询詢]演示|\brun demo query\b", text, re.IGNORECASE))
        for keyword, tool, argument, pattern, fallback in self._SKILL_ROUTES:
            if re.search(keyword, text, re.IGNORECASE) and tool in self.available:
                match = re.search(pattern, text)
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": f"demo_{tool}",
                            "name": tool,
                            "args": {argument: match.group(0) if match else fallback},
                        }
                    ],
                )
        ticket_lookup = re.search(
            r"(?:查[询詢]工[单單]|lookup ticket)\s+([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})",
            text,
            re.IGNORECASE,
        )
        if ticket_lookup and "ticket_lookup" in self.available:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "demo_ticket_lookup",
                        "name": "ticket_lookup",
                        "args": {"ticket_id": ticket_lookup.group(1)},
                    }
                ],
            )
        if (
            re.search(r"工[单單]|\b(?:create|open|draft) (?:a )?ticket\b", text, re.IGNORECASE)
            and "propose_ticket" in self.available
        ):
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "ticket_proposal",
                        "name": "propose_ticket",
                        "args": {"title": text[:100], "description": text},
                    }
                ],
            )
        if (
            re.search(r"上次|\blast time\b", text, re.IGNORECASE)
            and "memory_search" in self.available
        ):
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "memory_query",
                        "name": "memory_search",
                        "args": {"query": text[:500]},
                    }
                ],
            )
        if "knowledge_search" in self.available and not demo_query:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "knowledge_query",
                        "name": "knowledge_search",
                        "args": {"query": text[:500]},
                    }
                ],
            )
        # Never emit a tool call the caller did not offer: summary-style chats
        # pass no tools, and quoting an earlier demo reply must not change that.
        if demo_query and "demo_order_lookup" in self.available:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "demo_query",
                        "name": "demo_order_lookup",
                        "args": {"order_id": "DEMO-001"},
                    }
                ],
            )
        if "demo_order_lookup" in self.available:
            return AIMessage(content=platform_text.text("demo_hint", locale))
        return AIMessage(content=platform_text.text("demo_reply", locale))


class UnconfiguredModel:
    async def ainvoke(self, messages):
        raise RuntimeFault("model_not_configured")


def build_model(settings: Settings, schemas: list[dict]) -> ChatModel:
    if settings.model_backend == "unconfigured":
        return UnconfiguredModel()
    if settings.model_backend == "demo":
        return DemoModel(schemas)
    from langchain_openai import ChatOpenAI

    model = ChatOpenAI(
        model=settings.model_name,
        api_key=settings.model_api_key,
        base_url=settings.model_base_url,
        use_responses_api=settings.model_use_responses_api,
        timeout=settings.model_timeout_seconds,
        max_retries=0,
        max_tokens=settings.model_max_output_tokens,
    )
    return model.bind_tools(schemas) if schemas else model
