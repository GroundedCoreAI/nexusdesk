"""Remote-only deployment and command boundaries."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from remote_fixture import qualified

from agent_platform.applications.platform_runtime.sandbox_deployment import qualified_client
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_client import (
    Limits,
    verified_limits,
)
from agent_platform.core_platform.platform_services.model_gateway.sandbox import Inference


def test_metadata_and_qualification():
    settings = qualified(codex_allowed_versions=("0.177.0",))
    client = qualified_client(settings)
    labels = client.metadata(uuid4())
    assert all(0 < len(v) <= 63 for v in labels.values())
    for key in ("policy", "deployment"):
        assert labels[key] + labels[key + "2"] == getattr(client, key)
    for k, v in (
        ("opensandbox_model_ip", "10.0.0.7"),
        ("opensandbox_endpoint", "https://other.invalid"),
        ("opensandbox_codex_enabled", False),
        ("opensandbox_codex_gateways_enabled", False),
    ):
        assert qualified_client(settings.model_copy(update={k: v})) is None


def test_container_disk_must_be_bounded():
    actual = [2, 2147483648, 128, 2147483648, 1000, False, "codex-cli 0.177.0"]
    assert verified_limits(json.dumps(actual), Limits())
    for index, value in enumerate([3, 4294967296, 256, 58 * 1024**3, 0, True, "codex-cli 0.169.0"]):
        changed = actual.copy()
        changed[index] = value
        assert not verified_limits(json.dumps(changed), Limits())


@pytest.mark.asyncio
async def test_interrupt_only_the_bound_command(monkeypatch):
    from contextlib import asynccontextmanager

    client = qualified_client(qualified(codex_allowed_versions=("0.177.0",)))
    box = SimpleNamespace(commands=AsyncMock(), kill=AsyncMock())

    @asynccontextmanager
    async def connect(handle):
        assert handle == "owned"
        yield box

    monkeypatch.setattr(client, "connect", connect)
    client.commands["owned"] = "cmd"
    await client.interrupt("other")
    await client.interrupt("owned")
    box.commands.interrupt.assert_awaited_once_with("cmd")
    box.kill.assert_not_called()


def test_cli_metadata_is_not_forwarded():
    body = Inference.model_validate(
        {
            "model": "fixture",
            "stream": True,
            "input": [{"type": "message", "id": "item", "role": "user", "content": "text"}],
            "client_metadata": {"marker": "private"},
            "prompt_cache_key": "marker",
            "reasoning": {"summary": "auto"},
            "include": ["reasoning.encrypted_content"],
            "tools": [{"type": "namespace", "name": "tools", "description": "", "tools": []}],
        }
    )
    payload = body.model_dump(exclude_none=True)
    assert "marker" not in json.dumps(payload)
    assert "id" not in payload["input"][0]


@pytest.mark.asyncio
async def test_bound_request_fails_before_staging_on_limit_drift(monkeypatch):
    from contextlib import asynccontextmanager

    from agent_platform.applications.platform_runtime.remote_codex import RemoteRun
    from agent_platform.core_platform.agent_execution.contracts import ExecutionRequest
    from agent_platform.core_platform.authorization.bindings import RunBinding

    settings = qualified(codex_allowed_versions=("0.177.0",))
    client = qualified_client(settings)
    aid = uuid4()
    binding = RunBinding(
        tenant_id="t",
        business_id="b",
        workspace_id="w",
        role="viewer",
        principal_id=str(uuid4()),
        conversation_id=uuid4(),
        run_id=uuid4(),
        assistant_version=f"{aid}:1",
    )
    row = {
        **binding.model_dump(),
        "id": binding.run_id,
        "authorization_owner_id": binding.principal_id,
        "authorization_binding": binding.model_dump(mode="json"),
        "config": {"agent": {"id": str(aid), "version": 1}},
    }
    context = SimpleNamespace(row=row, execution_id=binding.run_id, lease_epoch=2)
    request = ExecutionRequest(
        execution_id=binding.run_id,
        engine_id="codex",
        protocol_id="cli_exec",
        adapter_version="v1",
        tenant_id="t",
        agent_id=aid,
        conversation_id=binding.conversation_id,
        input="fixture",
    )
    resolver = AsyncMock()
    box = SimpleNamespace(id="owned", files=AsyncMock(), commands=AsyncMock())

    @asynccontextmanager
    async def connect(handle):
        yield box

    monkeypatch.setattr(client, "connect", connect)
    monkeypatch.setattr(client, "verify", AsyncMock(side_effect=ValueError("disk quota")))
    run = RemoteRun(object(), settings, context, client, resolver, None)
    run.worker = AsyncMock()

    async def execute(claim, command):
        return await command(box.id, claim, run.attempt.deadline, 65536)

    run.worker.execute.side_effect = execute
    managed = uuid4()
    with pytest.raises(ValueError, match="identity"):
        run.launch(managed, request.model_copy(update={"tenant_id": "other"}), b"x", 5)
    run.launch(managed, request, b"x", 5)
    result = await run.wait(managed, wall_seconds=5)
    assert result.exit_code != 0
    client.verify.assert_awaited_once_with(box)
    run.worker.cancel.assert_awaited_once_with(run.attempt)
    box.files.write_file.assert_not_called()
    resolver.resolve.assert_not_called()


def test_validation_deployment_requires_exact_workspace():
    from agent_platform.applications.platform_runtime.sandbox_deployment import (
        require_validation_scope,
    )
    from agent_platform.applications.platform_runtime.worker_probe import validation_enabled

    settings = qualified(
        environment="production",
        codex_allowed_versions=("0.177.0",),
        codex_validation_tenants=("trial", "other"),
        codex_trusted_tenants=("trial",),
        opensandbox_validation_scopes=(("trial", "support", "qa"), ("other", "support", "qa")),
    )
    assert validation_enabled(settings, "trial")
    assert not validation_enabled(settings, "other")
    binding = SimpleNamespace(tenant_id="trial", business_id="support", workspace_id="qa")
    require_validation_scope(settings, binding)
    for field in vars(binding):
        bad = SimpleNamespace(**{**vars(binding), field: "other"})
        with pytest.raises(ValueError, match="outside validation scope"):
            require_validation_scope(settings, bad)


@pytest.mark.asyncio
async def test_creation_requests_enforced_writable_layer(monkeypatch):
    from datetime import UTC, datetime, timedelta

    from opensandbox import Sandbox

    client = qualified_client(qualified(codex_allowed_versions=("0.177.0",)))
    create = AsyncMock(return_value=SimpleNamespace(id="box", close=AsyncMock()))
    monkeypatch.setattr(Sandbox, "create", create)
    await client.create(uuid4(), Limits(), datetime.now(UTC) + timedelta(seconds=60))
    assert create.await_args.kwargs["resource"] == {
        "cpu": "2",
        "memory": "2048Mi",
        "disk": "2048Mi",
    }


@pytest.mark.asyncio
async def test_private_input_never_redirects(monkeypatch):
    import httpx
    from pydantic import SecretStr

    from agent_platform.applications.platform_runtime.sandbox_files import SandboxFiles
    from agent_platform.core_platform.platform_services.persistence.store import DomainError

    settings = qualified(codex_allowed_versions=("0.177.0",))
    files = SandboxFiles(
        None,
        settings,
        {},
        SimpleNamespace(correlation_id=uuid4()),
        SimpleNamespace(id=str(uuid4())),
    )
    with pytest.raises(DomainError, match="artifact_input_unavailable"):
        await files.send_input("input-01.csv", b"qa", "x")

    import secrets

    files.settings = settings.model_copy(
        update={"opensandbox_input_key": SecretStr(secrets.token_hex(32))}
    )
    requests = []

    async def handle(self, request):
        requests.append(request)
        return httpx.Response(307, headers={"Location": "https://elsewhere.invalid"})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle)
    with pytest.raises(DomainError, match="artifact_input_unavailable"):
        await files.send_input("input-01.csv", b"qa", "x")
    assert len(requests) == 1
    assert str(requests[0].url) == "https://gateway.invalid/internal/inputs"
    assert requests[0].headers["X-Sandbox"] == files.box.id
    assert requests[0].headers["X-Correlation"] == files.claim.correlation_id.hex


def test_private_relay_is_paired_and_requires_new_qualification():
    from agent_platform.applications.platform_runtime.sandbox_deployment import (
        configured_client,
        destinations,
        listener_addresses,
    )

    direct = qualified(codex_allowed_versions=("0.177.0",))
    partial = direct.model_copy(update={"opensandbox_model_relay_ip": "172.17.0.2"})
    assert configured_client(partial) is None
    for ip in ("172.17.0.2", "127.0.0.1", "8.8.8.8"):
        assert (
            configured_client(partial.model_copy(update={"opensandbox_mcp_relay_ip": ip})) is None
        )
    paired = partial.model_copy(update={"opensandbox_mcp_relay_ip": "172.17.0.3"})
    assert listener_addresses(paired) == destinations(direct)
    assert qualified_client(paired) is None
    assert configured_client(paired).deployment != configured_client(direct).deployment
    assert configured_client(paired).network.default_action == "deny"
    home = destinations(paired).home("test")
    assert "https://172.17.0.2/v1" in home and "https://172.17.0.3/mcp" in home


def test_api_registration_does_not_require_management_credentials():
    from pydantic import SecretStr

    from agent_platform.applications.platform_runtime.sandbox_deployment import deployment_matches

    cfg = qualified(codex_allowed_versions=("0.177.0",))
    api = cfg.model_copy(update={"opensandbox_api_key": SecretStr("")})
    assert deployment_matches(api)
    assert qualified_client(api) is None
    assert not deployment_matches(api.model_copy(update={"opensandbox_codex_enabled": False}))
    assert not deployment_matches(api.model_copy(update={"opensandbox_model_ip": "10.0.0.7"}))


def test_worker_secrets_not_in_runtime_fingerprint():
    from pydantic import SecretStr

    from agent_platform.applications.platform_runtime.runtime_composition import (
        _runtime_fingerprint,
    )

    worker = qualified(codex_allowed_versions=("0.177.0",))
    api = worker.model_copy(
        update={"opensandbox_api_key": SecretStr(""), "opensandbox_input_key": SecretStr("")}
    )
    assert _runtime_fingerprint(api, []) == _runtime_fingerprint(worker, [])
    drift = worker.model_copy(update={"opensandbox_codex_image": "invalid"})
    assert _runtime_fingerprint(api, []) != _runtime_fingerprint(drift, [])


def test_private_attachment_tools_only_skip_catalog_for_codex():
    from agent_platform.applications.platform_runtime.attachment_tools import TOOLS
    from agent_platform.business_capabilities.agent_config.publishing import catalog_tools

    config = SimpleNamespace(codex=True, tool_names=[*TOOLS, "other_tool"])
    assert catalog_tools(config) == ["other_tool"]
    config.codex = None
    assert catalog_tools(config) == config.tool_names


def test_mcp_text_parts_and_metadata():
    from pydantic import ValidationError

    from agent_platform.core_platform.platform_services.model_gateway.sandbox import FunctionOutput

    item = {
        "type": "function_call_output",
        "call_id": "call",
        "status": "completed",
        "output": [
            {"type": "input_text", "text": "first"},
            {"type": "output_text", "text": "second"},
        ],
    }
    assert FunctionOutput.model_validate(item).model_dump() == {
        "type": "function_call_output",
        "call_id": "call",
        "output": "first\nsecond",
    }
    with pytest.raises(ValidationError):
        FunctionOutput.model_validate(
            {**item, "output": [{"type": "input_image", "url": "invalid"}]}
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("reports", [1, 2])
async def test_workbook_selection_with_inherited_csv(monkeypatch, reports):
    from unittest.mock import MagicMock

    from agent_platform.applications.platform_runtime import sandbox_exports as exports

    ids = [str(uuid4()) for _ in range(1 + reports)]
    files = MagicMock(runtime={"config": {"attachment_ids": ids}}, check=AsyncMock())
    monkeypatch.setattr(
        exports, "restore_binding", lambda _: SimpleNamespace(conversation_id=uuid4())
    )
    monkeypatch.setattr(exports.service, "owner", lambda _: {})
    monkeypatch.setattr(exports, "one", AsyncMock(return_value=None))
    monkeypatch.setattr(
        exports.service,
        "owned",
        AsyncMock(
            side_effect=[{"name": "sales.csv"}]
            + [{"name": "report.xlsx", "outline": {"artifact": {"version": 1}}}] * reports
        ),
    )
    bridge = exports.Exports(files)
    await bridge.prepare(1024)
    if reports == 1:
        assert bridge.source == "/workspace/input/input-02.xlsx"
        assert str(bridge.parents["report.xlsx"]) == ids[1]
    else:
        assert bridge.source is None
        assert not bridge.parents
