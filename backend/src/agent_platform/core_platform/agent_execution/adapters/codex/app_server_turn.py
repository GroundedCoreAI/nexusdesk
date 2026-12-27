"""Single ephemeral turn. Only allowlisted fields leave the provider boundary."""

import asyncio
from collections import deque
from typing import Any

from ...contracts import AgentEvent
from .activity import activity_details
from .app_server import AppServerProtocolError
from .events import CodexEventMapper, CodexNativeEvent, parse_usage

_ITEMS = {
    "agentMessage": "agent_message",
    "commandExecution": "command_execution",
    "fileChange": "file_change",
    "mcpToolCall": "mcp_tool_call",
    "webSearch": "web_search",
    "reasoning": "reasoning",
    "plan": "todo_list",
}
_USAGE = {
    "inputTokens": "input_tokens",
    "outputTokens": "output_tokens",
    "cachedInputTokens": "cached_input_tokens",
    "totalTokens": "total_tokens",
    "reasoningOutputTokens": "reasoning_output_tokens",
}


def identity(value: object) -> str:
    if not isinstance(value, str) or not 0 < len(value) <= 256:
        raise AppServerProtocolError("invalid execution identity")
    return value


class AppServerTurn:
    def __init__(self, mapper: CodexEventMapper) -> None:
        self.mapper = mapper
        self.thread: str | None = None
        self.turn: str | None = None
        self.started = False
        self.status: str | None = None
        self.output = ""
        self.usage: dict[str, Any] = {"status": "unknown"}
        self.events: deque[AgentEvent] = deque()
        self.changed = asyncio.Event()
        self.finished = asyncio.Event()

    def _emit(self, kind: str, **payload: Any) -> None:
        if len(self.events) >= 4096:
            raise AppServerProtocolError("event backlog exceeded")
        native = CodexNativeEvent(event_type=kind, payload=payload)
        event = self.mapper.map(native)
        if kind == "message.delta":
            # Use the Worker's transient SSE path instead of storing each token.
            event = event.model_copy(update={"event_type": "model.delta"})
        self.events.append(event)
        self.changed.set()

    def bind_turn(self, value: object) -> None:
        turn = identity(value)
        if self.turn is not None and turn != self.turn:
            raise AppServerProtocolError("turn mismatch")
        self.turn = turn

    def notify(self, method: str, data: dict[str, Any]) -> None:
        if not self.thread or data.get("threadId") != self.thread or self.status:
            return
        if method in ("turn/started", "turn/completed"):
            turn = data.get("turn")
            if not isinstance(turn, dict):
                raise AppServerProtocolError("invalid turn")
            self.bind_turn(turn.get("id"))
            if method == "turn/started":
                if not self.started:
                    self._emit("turn.started")
                    self.started = True
                return
            status = turn.get("status")
            if status not in ("completed", "interrupted", "failed"):
                raise AppServerProtocolError("invalid terminal status")
            self.status = status
            self._emit("turn." + status, usage=self.usage)
            self.finished.set()
            return
        if not self.turn or data.get("turnId") != self.turn:
            return
        if method == "thread/tokenUsage/updated":
            counters = data.get("tokenUsage")
            if not isinstance(counters, dict) or not isinstance(counters.get("total"), dict):
                raise AppServerProtocolError("invalid usage")
            usage = counters["total"]
            self.usage = parse_usage(
                {
                    "usage": {
                        dest: usage[key]
                        for key, dest in _USAGE.items()
                        if type(usage.get(key)) is int and usage[key] >= 0
                    }
                }
            )
        elif method in ("item/started", "item/completed"):
            item = data.get("item", {})
            if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                raise AppServerProtocolError("invalid item")
            kind = _ITEMS.get(item["type"])
            if not kind:
                return
            if kind == "agent_message" and method == "item/completed":
                text = item.get("text")
                if isinstance(text, str) and item.get("phase") in (None, "final_answer"):
                    self.output = text
            public = activity_details({**item, "type": kind})
            self._emit(method.replace("/", "."), item={"type": kind, **public})
        elif method == "item/agentMessage/delta":
            delta = data.get("delta")
            if isinstance(delta, str) and delta:
                for offset in range(0, len(delta), 1024):
                    self._emit("message.delta", text=delta[offset : offset + 1024], round=1)
        elif method == "turn/plan/updated":
            plan = activity_details({"type": "todo_list", "items": data.get("plan")})
            self._emit("item.updated", item={"type": "todo_list", **plan})
