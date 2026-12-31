"""Run one TLS listener on its designated private address, never the public router."""

import argparse
import asyncio
import json
from pathlib import Path

import uvicorn

from agent_platform.core_platform.agent_execution.credentials.broker import (
    ExecutionCredentialBroker,
)
from agent_platform.core_platform.agent_execution.credentials.sandbox import SandboxAuthority
from agent_platform.core_platform.agent_execution.credentials.vault import ExecutionCredentialVault
from agent_platform.core_platform.authorization.sandbox import live_run
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_client import (
    CodexClient,
)
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import CodexRuns
from agent_platform.core_platform.platform_services.model_gateway.codex_route import (
    CodexProviderResolver,
)
from agent_platform.core_platform.platform_services.model_gateway.sandbox import SandboxInference
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.tool_gateway.sandbox import SandboxTools, Tool

from .api.sandbox_gateway import private_apps
from .attachment_tools import TOOLS, AttachmentTools
from .runtime_composition import runtime_services
from .sandbox_deployment import destinations, listener_addresses


class ReadOnlyAttachments:
    def __init__(self, engine):
        self.engine = engine

    async def resolve(self, scope, name):
        if name not in TOOLS or name not in scope["tools"]:
            return None
        return Tool(
            name=name,
            version="1",
            target=str(scope["run_id"]),
            risk="read",
            parameters=TOOLS[name][0].model_json_schema(),
        )

    async def authorize(self, scope, tool, arguments):
        async with self.engine.connect() as conn:
            return tool == await self.resolve(scope, tool.name) and await live_run(conn, scope)

    async def dispatch(self, scope, tool, call):
        async with self.engine.begin() as conn:
            if (
                call.name != tool.name
                or tool != await self.resolve(scope, tool.name)
                or not await live_run(conn, scope)
            ):
                raise DomainError("invalid_binding", 403)
            row = await one(
                conn,
                "SELECT * FROM runtime_runs WHERE id=:id AND tenant_id=:tenant",
                id=scope["run_id"],
                tenant=scope["tenant_id"],
            )
            body = TOOLS[tool.name][0].model_validate(call.arguments)
            data = await AttachmentTools(None, self.engine, row).invoke(conn, tool.name, body)
            return json.dumps(data, ensure_ascii=False)


async def serve(args):
    settings = Settings()
    target = destinations(settings)
    if (
        not settings.opensandbox_codex_gateways_enabled
        or CodexClient.identity(settings, target.policy())[2]
        != settings.opensandbox_codex_qualification
    ):
        raise RuntimeError("Private gateways disabled or unqualified")
    async with runtime_services(settings) as services:
        runtime = services.groups.runtime
        engine = runtime.engine
        runs = CodexRuns(
            engine, settings.opensandbox_codex_qualification, settings.opensandbox_codex_max_active
        )
        authority = SandboxAuthority(runs, settings, target.digest())
        broker = ExecutionCredentialBroker(
            engine,
            ExecutionCredentialVault(settings.execution_credential_key_file),
            repository=services.execution_credentials,
            grant_ttl_seconds=settings.execution_credential_grant_ttl_seconds,
        )
        resolver = CodexProviderResolver(engine, settings, runtime.gateway.catalog)
        apps = private_apps(
            target,
            SandboxInference(authority, resolver, broker),
            SandboxTools(
                authority,
                ReadOnlyAttachments(engine),
                services.groups.tools.policy,
                builtin_reads=frozenset(TOOLS),
            ),
        )
        app = apps[0 if args.role == "model" else 1]
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host=str(getattr(listener_addresses(settings), args.role)),
                port=443,
                ssl_certfile=str(args.cert),
                ssl_keyfile=str(args.key),
                access_log=False,
                proxy_headers=False,
            )
        )
        await server.serve()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=("model", "mcp"))
    parser.add_argument("--cert", required=True, type=Path)
    parser.add_argument("--key", required=True, type=Path)
    asyncio.run(serve(parser.parse_args()))
