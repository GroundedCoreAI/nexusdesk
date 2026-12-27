"""One bounded, bidirectional Codex stdio connection per managed process."""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any
from uuid import UUID

from ...host.runtime_host import RuntimeHost
from .app_server import (
    MAX_FRAME_BYTES,
    AppServerProtocolError,
    CodexAppServerProtocol,
    classify_message,
    decode_message,
    validate_initialize_result,
)
from .config import CodexConfig


class AppServerConnection:
    def __init__(self, host: RuntimeHost, managed_id: UUID, config: CodexConfig) -> None:
        self.version = config.version
        self.host = host
        self.managed_id = managed_id
        self.protocol = CodexAppServerProtocol(config)
        self.pending: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self.lock = asyncio.Lock()
        self.closed = False
        self.interactive = False
        self.requests: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)

    async def _write(self, frame: bytes) -> None:
        if len(frame) > MAX_FRAME_BYTES:
            raise AppServerProtocolError("outbound frame too large")
        async with self.lock:
            if self.closed:
                raise BrokenPipeError
            await self.host.write_frame(self.managed_id, frame)

    async def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if self.closed:
            raise BrokenPipeError
        req = self.protocol.request(method, params)
        future = asyncio.get_running_loop().create_future()
        self.pending[req.request_id] = future
        try:
            async with asyncio.timeout(15):
                await self._write(req.encode())
                message = await future
            result = message.get("result")
            if "error" in message or not isinstance(result, dict):
                raise AppServerProtocolError("RPC failed")
            return result
        finally:
            self.pending.pop(req.request_id, None)
            self.protocol.state.resolve(req.request_id)

    async def initialize(self) -> None:
        result = await self.call(
            "initialize",
            {
                "clientInfo": {"name": "nexusdesk", "version": "1.0.0", "title": "NexusDesk"},
                "capabilities": {"experimentalApi": self.interactive},
            },
        )
        if (
            validate_initialize_result(result).protocol_version != "v2"
            or result["userAgent"].partition(" ")[0].partition("/")[2] != self.version
        ):
            raise AppServerProtocolError("unexpected handshake")
        await self._write(b'{"method":"initialized","params":{}}\n')

    async def reply(self, key: str | int, result: dict[str, Any] | None) -> None:
        body = (
            {"result": result}
            if result is not None
            else {"error": {"code": -32601, "message": "Unsupported request"}}
        )
        await self._write(json.dumps({"id": key, **body}).encode() + b"\n")

    async def read(
        self, lines: AsyncIterator[bytes], notify: Callable[[str, dict[str, Any]], None]
    ) -> None:
        try:
            async for line in lines:
                message = decode_message(line)
                kind = classify_message(message)
                if kind == "response":
                    key = message["id"]
                    if not isinstance(key, str):
                        raise AppServerProtocolError("invalid response id")
                    future = self.pending.get(key)
                    if future is not None and not future.done():
                        future.set_result(message)
                elif kind == "request":
                    key = message["id"]
                    if type(key) not in (int, str):
                        raise AppServerProtocolError("invalid server request")
                    if not self.interactive or self.requests.full():
                        await self.reply(key, None)
                    else:
                        self.requests.put_nowait(message)
                else:
                    params = message.get("params", {})
                    if not isinstance(params, dict):
                        raise AppServerProtocolError("invalid notification")
                    notify(message["method"], params)
        finally:
            self.closed = True
            self.protocol.disconnect()
            for future in self.pending.values():
                if not future.done():
                    future.set_result({})
