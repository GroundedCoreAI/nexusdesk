"""One stateless, loopback-only MCP endpoint per CLI run."""

import asyncio
import json
import secrets

import h11


class WorkspaceBridge:
    def __init__(self, tools):
        self.tools = tools
        self.schemas = {s["function"]["name"]: s["function"] for s in tools.schemas}
        self.actions = (
            set(getattr(tools, "coordinated_actions", ()))
            & self.schemas.keys()
            & {"delegate_employee", "delegate_team", "cancel_task"}
        )
        self._token = secrets.token_urlsafe(32)
        self._tasks = set()
        self._server = None
        self._remaining = 30

    async def start(self) -> str:
        if not self.schemas:
            return ""
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0, backlog=8)
        port = self._server.sockets[0].getsockname()[1]
        self.host = f"127.0.0.1:{port}"
        rules = "".join(
            f'\n[mcp_servers.nexusdesk.tools.{name}]\napproval_mode="approve"\n'
            for name in sorted(self.actions)
        )
        return (
            f'\n[mcp_servers.nexusdesk]\nurl = "http://{self.host}/mcp"\n'
            f'http_headers = {{ "X-NexusDesk-Run" = "{self._token}" }}\n{rules}'
        )

    async def close(self):
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _handle(self, reader, writer):
        if not self._server or len(self._tasks) >= 8:
            writer.close()
            return
        task = asyncio.current_task()
        self._tasks.add(task)
        conn = h11.Connection(h11.SERVER, max_incomplete_event_size=8192)
        try:
            async with asyncio.timeout(5):
                status, message = await self._read(conn, reader)
            data = b""
            if message is not None:
                async with asyncio.timeout(65):
                    response = await self._dispatch(message)
                if response is None:
                    status = 202
                else:
                    data = json.dumps(response, ensure_ascii=False).encode()
            headers = [
                ("Content-Type", "application/json"),
                ("Connection", "close"),
                ("Content-Length", str(len(data))),
            ]
            writer.write(conn.send(h11.Response(status_code=status, headers=headers)))
            writer.write(conn.send(h11.Data(data=data)))
            writer.write(conn.send(h11.EndOfMessage()))
            await writer.drain()
        except (TimeoutError, OSError, h11.ProtocolError, ValueError, RecursionError):
            return
        finally:
            writer.close()
            self._tasks.discard(task)

    async def _read(self, conn, reader):
        body = bytearray()
        while True:
            event = conn.next_event()
            if event is h11.NEED_DATA:
                chunk = await reader.read(8192)
                if not chunk:
                    raise ValueError
                conn.receive_data(chunk)
            elif isinstance(event, h11.Request):
                headers = dict(event.headers)
                if (
                    event.target != b"/mcp"
                    or headers.get(b"host") != self.host.encode()
                    or b"origin" in headers
                    or not secrets.compare_digest(
                        headers.get(b"x-nexusdesk-run", b""), self._token.encode()
                    )
                ):
                    return 403, None
                if event.method != b"POST":
                    return 405, None
                if headers.get(b"content-type", b"").split(b";")[0] != b"application/json":
                    return 415, None
            elif isinstance(event, h11.Data):
                body.extend(event.data)
                if len(body) > 65536:
                    return 413, None
            elif isinstance(event, h11.EndOfMessage):
                msg = json.loads(body)
                if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
                    return 400, None
                return 200, msg
            else:
                raise ValueError

    async def _dispatch(self, msg):
        if "id" not in msg:
            return None
        base = {"jsonrpc": "2.0", "id": msg["id"]}
        method = msg.get("method")
        params = msg.get("params") or {}
        if not isinstance(params, dict):
            return {**base, "error": {"code": -32602, "message": "Invalid parameters"}}
        if method == "initialize":
            version = params.get("protocolVersion")
            result = {
                "protocolVersion": version
                if version in ("2025-03-26", "2025-06-18", "2025-11-25")
                else "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "nexusdesk", "version": "1.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {
                "tools": [
                    {
                        "name": name,
                        "description": spec["description"],
                        "inputSchema": spec["parameters"],
                        "annotations": {"readOnlyHint": name not in self.actions},
                    }
                    for name, spec in self.schemas.items()
                ]
            }
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments", {})
            if (
                not isinstance(name, str)
                or name not in self.schemas
                or not isinstance(args, dict)
                or self._remaining <= 0
            ):
                return {**base, "error": {"code": -32602, "message": "Tool unavailable"}}
            self._remaining -= 1
            try:
                value = await self.tools.execute(name, args)
                content = json.dumps(value, ensure_ascii=False, default=str)
            except Exception:  # noqa: BLE001 - never return handler details to the CLI
                value = {"ok": False}
                content = "Tool execution failed"
            if len(content) > 32000:
                value = {"ok": False}
                content = "Tool response too large"
            result = {
                "isError": not value.get("ok"),
                "content": [{"type": "text", "text": content}],
            }
        else:
            return {**base, "error": {"code": -32601, "message": "Method not found"}}
        return {**base, "result": result}
