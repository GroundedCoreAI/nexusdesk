"""Exercise real SDK request options against an in-process double."""

import asyncio
import secrets
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from opensandbox.adapters.factory import AdapterFactory
from opensandbox.exceptions.sandbox import SandboxException
from opensandbox.models.sandboxes import SandboxEndpoint

from agent_platform.core_platform.platform_services.integrations.sandbox.opensandbox_client import (
    OpenSandboxClient,
    Sandbox,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", ["success", "foreign", "oversize", "invalid", "cancel", "cancel_foreign"]
)
async def test_adapter_contract(monkeypatch, case):
    settings = Settings(
        opensandbox_endpoint="https://fixture.invalid",
        opensandbox_api_key=secrets.token_hex(16),
        opensandbox_image="fixture.invalid/python@sha256:" + "a" * 64,
        opensandbox_qualification="b" * 64,
    )
    adapter = OpenSandboxClient(settings)
    token = uuid4()
    now = datetime.now(UTC)
    box = SimpleNamespace(
        id="fixture",
        destroy=AsyncMock(),
        close=AsyncMock(),
        files=AsyncMock(),
        commands=AsyncMock(),
    )
    box.get_info = AsyncMock(
        return_value=SimpleNamespace(
            id=box.id,
            created_at=now,
            expires_at=now + timedelta(seconds=90),
            metadata={"correlation_id": "other" if case.endswith("foreign") else token.hex},
            image=SimpleNamespace(image=adapter.image),
        )
    )

    async def command(args, opts, handlers):
        assert args == ["python3", "-I", "scripts/main.py"]
        line = SimpleNamespace(
            text="x" * 65537
            if case == "oversize"
            else ("{}" if case == "invalid" else '{"total_cents":2500}')
        )
        await handlers.on_stdout(line)
        return SimpleNamespace(
            logs=SimpleNamespace(stdout=[line], stderr=[]), error=None, exit_code=0
        )

    box.commands.run.side_effect = command
    create = AsyncMock(return_value=box)
    monkeypatch.setattr(Sandbox, "create", create)
    stage = AsyncMock()
    call = adapter.execute(token, b"fixture", [1250, 1250], time.monotonic() + 65, stage)
    if case.startswith("cancel"):
        stage.side_effect = [asyncio.CancelledError(), None]
        with pytest.raises(asyncio.CancelledError):
            await call
        box.get_info.assert_awaited_once()
        box.files.write_file.assert_not_called()
    elif case == "success":
        assert await call == 2500
    else:
        with pytest.raises(ValueError):
            await call
    assert create.await_count == 1
    assert create.await_args.kwargs["secure_access"] is False
    assert create.await_args.kwargs["connection_config"].use_server_proxy is True
    if case.endswith("foreign"):
        box.destroy.assert_not_called()
        box.close.assert_awaited_once()
        box.commands.run.assert_not_called()
    else:
        box.destroy.assert_awaited_once()
    assert stage.await_args.args[0] == "destroying"


@pytest.mark.asyncio
async def test_destroy_timeout(monkeypatch):
    """An already cancelled command must not wait indefinitely for destruction."""
    import asyncio

    adapter = OpenSandboxClient(
        Settings(
            opensandbox_endpoint="https://fixture.invalid",
            opensandbox_api_key=secrets.token_hex(16),
            opensandbox_image="fixture.invalid/python@sha256:" + "a" * 64,
            opensandbox_qualification="b" * 64,
        )
    )
    token = uuid4()
    now = datetime.now(UTC)
    started = asyncio.Event()
    blocked = asyncio.Event()

    async def hang(*args, **kwargs):
        started.set()
        await blocked.wait()

    box = SimpleNamespace(
        id="fixture",
        destroy=AsyncMock(side_effect=hang),
        commands=SimpleNamespace(run=AsyncMock(side_effect=hang)),
        files=AsyncMock(),
        get_info=AsyncMock(
            return_value=SimpleNamespace(
                id="fixture",
                created_at=now,
                expires_at=now + timedelta(seconds=90),
                metadata={"correlation_id": token.hex},
                image=SimpleNamespace(image=adapter.image),
            )
        ),
    )
    monkeypatch.setattr(Sandbox, "create", AsyncMock(return_value=box))
    monkeypatch.setattr(adapter, "cleanup_timeout", 0.02, raising=False)
    task = asyncio.create_task(adapter.execute(token, b"", [1], time.monotonic() + 30, AsyncMock()))
    await asyncio.wait_for(started.wait(), 1)
    task.cancel()
    done, _ = await asyncio.wait({task}, timeout=0.5)
    blocked.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task in done
    box.destroy.assert_awaited_once()


@pytest.mark.asyncio
async def test_proxy_upload_cannot_send_key_to_a_direct_endpoint():
    key = secrets.token_hex(16)
    adapter = OpenSandboxClient(
        Settings(
            opensandbox_endpoint="https://fixture.invalid:18443",
            opensandbox_api_key=key,
            opensandbox_image="fixture.invalid/python@sha256:" + "a" * 64,
            opensandbox_qualification="b" * 64,
        )
    )
    sent = []

    async def receive(request):
        sent.append(request)
        return httpx.Response(200)

    config = adapter.config()
    config.transport = httpx.MockTransport(receive)
    factory = AdapterFactory(config)
    for destination in ("foreign.invalid:18443", "fixture.invalid:40001", "fixture.invalid:18443"):
        files = factory.create_filesystem_service(
            SandboxEndpoint(endpoint=destination + "/v1/sandboxes/fixture/proxy/44772")
        )
        if destination != adapter.domain:
            with pytest.raises(SandboxException):
                await files.write_file("/workspace/input.json", "{}")
            assert not sent
        else:
            await files.write_file("/workspace/input.json", "{}")
    assert len(sent) == 1
    assert (
        str(sent[0].url)
        == "https://fixture.invalid:18443/v1/sandboxes/fixture/proxy/44772/files/upload"
    )
    assert sent[0].headers["OPEN-SANDBOX-API-KEY"] == key
