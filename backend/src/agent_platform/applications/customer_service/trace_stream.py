"""One owner-scoped SSE connection for the current run tree.

A snapshot replaces the entire per-run cursor vector (node.id, node.event_seq).
Never compare sequences across runs. Reconnecting starts from a fresh snapshot;
transient text is best effort, the completed answer comes from durable state.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from anyio import CancelScope
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder

from agent_platform.core_platform.agent_runtime.notify import Listener, channel
from agent_platform.core_platform.agent_runtime.schemas import TERMINAL

from .trace_safety import safe

Snapshot = dict[str, Any]


def _frame(kind: str, data: Snapshot) -> str:
    body = json.dumps(jsonable_encoder(data), ensure_ascii=False, separators=(",", ":"))
    return f"event: trace.{kind}\ndata: {body}\n\n"


async def trace_events(
    listener: Listener, initial: Snapshot, reload: Callable[[], Awaitable[Snapshot]]
) -> AsyncIterator[str]:
    wake = asyncio.Event()
    dirty = False
    cursors: dict[str, int] = {}
    handlers: dict[str, Callable[[str], None]] = {}
    previews: dict[str, str] = {}
    changed: set[str] = set()

    def callback(key: str) -> Callable[[str], None]:
        def receive(raw: str) -> None:
            nonlocal dirty
            try:
                message = json.loads(raw)
            except ValueError:
                return
            if not isinstance(message, dict) or key not in handlers:
                return
            if message.get("k") == "delta":
                text = message.get("text")
                if not isinstance(text, str) or not text:
                    return
                previews[key] = (previews.get(key, "") + text)[-4096:]
                changed.add(key)
            else:
                seq = message.get("seq")
                if type(seq) is int and seq <= cursors.get(key, 0):
                    return
                dirty = True
            wake.set()

        return receive

    async def remove(key: str) -> None:
        await listener.off(channel(key), handlers[key])
        del handlers[key]
        previews.pop(key, None)
        changed.discard(key)

    loop = asyncio.get_running_loop()
    current = initial
    try:
        while True:
            cursors = {str(n["id"]): n["event_seq"] for n in current["nodes"]}
            active = {str(n["id"]) for n in current["nodes"] if n["status"] not in TERMINAL}
            for key in handlers.keys() - active:
                await remove(key)
            for key in active - handlers.keys():
                handlers[key] = callback(key)
                await listener.on(channel(key), handlers[key])
            yield _frame("snapshot", current)
            if changed:
                wake.set()
            if not active:
                return
            # Periodic discovery recovers missed notifications and new children.
            deadline = loop.time() + 2
            while loop.time() < deadline:
                try:
                    await asyncio.wait_for(wake.wait(), max(0, deadline - loop.time()))
                except TimeoutError:
                    break
                wake.clear()
                await asyncio.sleep(0.1)
                if changed:
                    batch = {key: safe(previews[key], 4096) for key in changed}
                    changed.clear()
                    yield _frame("preview", {"trace_id": current["trace_id"], "text": batch})
                if dirty:
                    await asyncio.sleep(0.15)
                    break
            dirty = False
            wake.clear()
            try:
                current = await reload()
            except HTTPException:
                yield _frame("revoked", {})
                return
    finally:
        with CancelScope(shield=True):
            for key in list(handlers):
                await remove(key)
