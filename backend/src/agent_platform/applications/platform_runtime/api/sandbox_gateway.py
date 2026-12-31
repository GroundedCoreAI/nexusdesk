"""Two private ASGI applications. Never include in the management or public router."""

import asyncio
import hashlib
from collections.abc import AsyncIterator
from ipaddress import IPv4Address, IPv4Network
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from opensandbox.models.sandboxes import NetworkPolicy, NetworkRule
from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent_platform.core_platform.agent_execution.adapters.codex.home_config import (
    CodexEngineHomeConfig,
)
from agent_platform.core_platform.agent_execution.credentials.sandbox import Tickets, remaining
from agent_platform.core_platform.platform_services.model_gateway.sandbox import (
    Inference,
    SandboxInference,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.tool_gateway.sandbox import Invocation, SandboxTools


class Destinations(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    model: IPv4Address
    mcp: IPv4Address

    @model_validator(mode="after")
    def private(self) -> "Destinations":
        networks = [IPv4Network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
        if self.model == self.mcp or any(
            not any(ip in net for net in networks) for ip in (self.model, self.mcp)
        ):
            raise ValueError("distinct private listeners required")
        return self

    def home(self, model: str) -> str:
        """Key-free worker configuration. Pass the two tickets separately at launch."""
        provider = CodexEngineHomeConfig(
            model=model,
            model_provider="nexusdesk",
            base_url=f"https://{self.model}/v1",
            env_key="OPENAI_API_KEY",
        )
        return (
            'web_search = "disabled"\n'
            + provider.to_toml()
            + (
                "\n[features]\nmulti_agent = false\n"
                f'\n[mcp_servers.nexusdesk]\nurl = "https://{self.mcp}/mcp"\n'
                'bearer_token_env_var = "NEXUSDESK_MCP_TOKEN"\n'
            )
        )

    @staticmethod
    def environment(tickets: Tickets) -> dict[str, str]:
        return {
            "OPENAI_API_KEY": tickets.model.get_secret_value(),
            "NEXUSDESK_MCP_TOKEN": tickets.mcp.get_secret_value(),
        }

    def digest(self) -> str:
        policy = self.policy().model_dump_json(by_alias=True, exclude_none=True)
        return hashlib.sha256(policy.encode()).hexdigest()

    def policy(self) -> NetworkPolicy:
        return NetworkPolicy(
            defaultAction="deny",
            egress=[
                NetworkRule(action="allow", target=str(ip), ports=[443])
                for ip in (self.model, self.mcp)
            ],
        )


class RPC(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jsonrpc: Literal["2.0"]
    id: int | str | None = None
    method: Literal[
        "initialize",
        "notifications/initialized",
        "tools/list",
        "tools/call",
        "ping",
        "resources/list",
        "resources/templates/list",
    ]
    params: dict = {}


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    arguments: dict
    meta: dict | None = Field(default=None, alias="_meta")


async def receive(request: Request, host: IPv4Address) -> tuple[str, bytes]:
    headers = request.headers.getlist("authorization")
    if (
        request.url.scheme != "https"
        or request.url.hostname != str(host)
        or request.url.query
        or "origin" in request.headers
        or len(headers) != 1
        or not headers[0].startswith("Bearer ")
        or request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        raise DomainError("invalid_request", 403)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 1_000_000:
            raise DomainError("request_limit", 413)
    return headers[0][7:], bytes(data)


def failure(exc: Exception) -> JSONResponse:
    status = (
        exc.status if isinstance(exc, DomainError) else 400 if isinstance(exc, ValueError) else 503
    )
    return JSONResponse({"error": "gateway_rejected"}, status_code=status)


def private_apps(
    destinations: Destinations, inference: SandboxInference, tools: SandboxTools
) -> tuple[FastAPI, FastAPI]:
    authority = inference.authority
    if tools.authority is not authority or authority.policy != destinations.digest():
        raise ValueError("authority mismatch")
    model = FastAPI(openapi_url=None, redirect_slashes=False)
    mcp = FastAPI(openapi_url=None, redirect_slashes=False)

    @model.get("/ready")
    @mcp.get("/ready")
    async def ready() -> Response:
        return Response(
            status_code=204, headers={"X-Sandbox-Deployment": authority.runs.deployment}
        )

    @model.post("/v1/responses")
    async def responses(request: Request) -> Response:
        try:
            token, data = await receive(request, destinations.model)
            body = Inference.model_validate_json(data)
            row, plan = await inference.prepare(token, body)
        except Exception as exc:  # noqa: BLE001 - redact adapter failures at private ingress
            return failure(exc)

        async def events() -> AsyncIterator[bytes]:
            try:
                async for chunk in inference.stream(token, body, row, plan):
                    yield chunk
            except Exception:  # noqa: BLE001 - never expose upstream error bodies
                yield b'event: error\ndata: {"type":"error","code":"stream_failed"}\n\n'

        return StreamingResponse(
            events(), media_type="text/event-stream", headers={"Cache-Control": "no-store"}
        )

    @mcp.post("/mcp")
    async def rpc(request: Request) -> Response:
        try:
            token, data = await receive(request, destinations.mcp)
            scope = await authority.check(token, "mcp")
            msg = RPC.model_validate_json(data)
            async with asyncio.timeout(remaining(scope)):
                if msg.method == "notifications/initialized":
                    return Response(status_code=202)
                if msg.id is None:
                    raise DomainError("missing_id", 400)
                if msg.method == "initialize":
                    result = {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "nexusdesk", "version": "1"},
                    }
                elif msg.method == "resources/list":
                    result = {"resources": []}
                elif msg.method == "resources/templates/list":
                    result = {"resourceTemplates": []}
                elif msg.method == "tools/list":
                    result = {"tools": await tools.schemas(scope)}
                elif msg.method == "tools/call":
                    call = Call.model_validate(msg.params)
                    operation = Invocation.model_validate({**call.arguments, "name": call.name})
                    text = await tools.invoke(token, operation)
                    result = {
                        "content": [{"type": "text", "text": text}],
                        "isError": text in {"unknown", "failed"},
                    }
                else:
                    result = {}
                await authority.check(token, "mcp")
                return JSONResponse(
                    {"jsonrpc": "2.0", "id": msg.id, "result": result},
                    headers={"Cache-Control": "no-store"},
                )
        except Exception as exc:  # noqa: BLE001 - redact adapter failures at private ingress
            return failure(exc)

    return model, mcp
