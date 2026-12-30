"""Calculation adapter and shared HTTPS transport. Never accept a host, command or handle from an API caller."""

import asyncio
import hashlib
import json
import re
import time
from datetime import timedelta
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from opensandbox import Sandbox, SandboxManager
from opensandbox.config import ConnectionConfig
from opensandbox.exceptions.sandbox import SandboxApiException
from opensandbox.models.execd import ExecutionHandlers, RunCommandOpts
from opensandbox.models.sandboxes import NetworkPolicy, SandboxFilter
from opensandbox.transport.retry import RetryPolicy

from agent_platform.core_platform.platform_services.persistence.store import DomainError

from .contracts import Stage


class GatewayConnection:
    domain: str
    key: str

    def config(self) -> ConnectionConfig:
        # The SDK sends the management key to proxy endpoints returned by the server.
        gateway = httpx.URL("https://" + self.domain)

        async def require_gateway(request: httpx.Request) -> None:
            if (
                request.url.scheme != "https"
                or request.url.netloc != gateway.netloc
                or request.url.userinfo
                or request.headers["host"] != gateway.netloc.decode("ascii")
            ):
                raise ValueError("unexpected OpenSandbox gateway")

        return ConnectionConfig(
            domain=self.domain,
            protocol="https",
            api_key=self.key,
            request_timeout=timedelta(seconds=8),
            disable_metrics=True,
            follow_redirects=False,
            use_server_proxy=True,
            event_hooks={"request": [require_gateway]},
            retry_policy=RetryPolicy(max_retries=0, wake_retry_enabled=False),
        )


class OpenSandboxClient(GatewayConnection):
    cleanup_timeout = 3.0

    def __init__(self, settings):
        self.image = settings.opensandbox_image
        self.key = settings.opensandbox_api_key.get_secret_value()
        self.domain = urlsplit(settings.opensandbox_endpoint).netloc
        if not (
            settings.skill_sandbox_backend == "opensandbox"
            and self.key.strip()
            and re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]+)?/?", settings.opensandbox_endpoint)
            and re.fullmatch(
                r"[a-z0-9.-]+(?::[0-9]+)?(?:/[a-z0-9._-]+)+@sha256:[a-f0-9]{64}", self.image
            )
            and re.fullmatch(r"[a-f0-9]{64}", settings.opensandbox_qualification)
        ):
            raise DomainError("sandbox_not_qualified", 503)
        self.deployment = hashlib.sha256(self.domain.lower().encode()).hexdigest()

    async def execute(
        self, correlation: UUID, script: bytes, items: list[int], deadline: float, stage: Stage
    ) -> int:
        if deadline - time.monotonic() <= 5:
            raise TimeoutError
        box = await Sandbox.create(
            image=self.image,
            metadata={"correlation_id": correlation.hex},
            network_policy=NetworkPolicy(defaultAction="deny", egress=[]),
            secure_access=False,
            resource={"cpu": "500m", "memory": "256Mi"},
            timeout=timedelta(seconds=90),
            ready_timeout=timedelta(seconds=20),
            connection_config=self.config(),
        )

        def matches(info) -> bool:
            return (
                info.id == box.id and (info.metadata or {}).get("correlation_id") == correlation.hex
            )

        owned = None
        cancelled = False
        try:
            await stage("created", box.id)
            info = await box.get_info()
            owned = matches(info)
            if (
                not owned
                or not info.image
                or info.image.image != self.image
                or not info.expires_at
                or not timedelta(0) < info.expires_at - info.created_at <= timedelta(seconds=90)
            ):
                raise ValueError("invalid controls")
            await stage("writing", None)
            await box.files.write_file("/workspace/scripts/main.py", script, mode=444)
            await box.files.write_file(
                "/workspace/input.json", json.dumps({"items": items}), mode=444
            )
            await stage("running", None)
            budget = min(30, int(deadline - time.monotonic()) - 5)
            if budget <= 0:
                raise TimeoutError
            received = 0

            async def count(line):
                nonlocal received
                received += len(line.text.encode())
                if received > 65536:
                    raise ValueError("output limit")

            result = await box.commands.run(
                ["python3", "-I", "scripts/main.py"],
                handlers=ExecutionHandlers(on_stdout=count, on_stderr=count),
                opts=RunCommandOpts(
                    working_directory="/workspace", timeout=timedelta(seconds=budget)
                ),
            )
            output = "".join(line.text for line in result.logs.stdout)
            if (
                received > 65536
                or result.error
                or result.exit_code != 0
                or result.logs.stderr
                or len(output.encode()) > 65536
            ):
                raise ValueError("command failed")
            value = json.loads(output)
            if (
                not isinstance(value, dict)
                or set(value) != {"total_cents"}
                or type(value["total_cents"]) is not int
                or value["total_cents"] != sum(items)
            ):
                raise ValueError("invalid output")
            await stage("validated", None)
            return value["total_cents"]
        except asyncio.CancelledError:
            cancelled = True
            raise
        finally:
            # The command deadline can already have delivered cancellation. Bound
            # cleanup independently and leave uncertain handles for reconciliation.
            try:
                try:
                    async with asyncio.timeout(min(0.5, max(0, deadline - time.monotonic()))):
                        await stage("destroying", None)
                finally:
                    remaining = max(0, deadline - time.monotonic())
                    async with asyncio.timeout(min(self.cleanup_timeout, remaining)):
                        # A cancellation during the created callback can precede
                        # the ownership check. Never destroy an unverified handle.
                        try:
                            if owned is None:
                                owned = matches(await box.get_info())
                            if owned:
                                await box.destroy()
                        finally:
                            if not owned:
                                await box.close()
            except Exception:
                if not cancelled:
                    raise

    async def cancel(self, handle: str, correlation: UUID) -> None:
        manager = await SandboxManager.create(connection_config=self.config())
        try:
            info = await manager.get_sandbox_info(handle)
            if info.id == handle and (info.metadata or {}).get("correlation_id") == correlation.hex:
                await manager.kill_sandbox(handle)
        finally:
            await manager.close()

    async def inspect(self, handle: str | None, correlation: UUID) -> str:
        manager = await SandboxManager.create(connection_config=self.config())
        try:
            if handle:
                try:
                    info = await manager.get_sandbox_info(handle)
                except SandboxApiException as exc:
                    return "absent" if exc.status_code == 404 else "unknown"
                return (
                    "active"
                    if info.id == handle
                    and (info.metadata or {}).get("correlation_id") == correlation.hex
                    else "unknown"
                )
            matches = set()
            total = None
            for page in range(1, 101):
                result = await manager.list_sandbox_infos(
                    SandboxFilter(
                        metadata={"correlation_id": correlation.hex}, page=page, page_size=20
                    )
                )
                meta = result.pagination
                if meta.page != page or total not in (None, meta.total_items):
                    return "unknown"
                total = meta.total_items
                for info in result.sandbox_infos:
                    if (info.metadata or {}).get(
                        "correlation_id"
                    ) != correlation.hex or info.id in matches:
                        return "unknown"
                    matches.add(info.id)
                if not meta.has_next_page:
                    if total == len(matches) == 1 and meta.total_pages == page:
                        return "match:" + matches.pop()
                    return "unknown"
            return "unknown"
        finally:
            await manager.close()
