"""Protocol and gate acceptance cases with no provider credentials."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from agent_platform.applications.platform_runtime.runtime_composition import _codex_stage_gate
from agent_platform.core_platform.agent_execution.adapters.codex.app_server import (
    AppServerProtocolError,
)
from agent_platform.core_platform.agent_execution.adapters.codex.config import CodexProtocol
from agent_platform.core_platform.agent_execution.adapters.codex.interactions import TurnControls


@pytest.mark.parametrize(
    ("environment", "tenant", "allowed"),
    [
        ("development", "trial", True),
        ("development", "other", False),
        ("production", "trial", False),
        ("development", "untrusted", False),
    ],
)
def test_validation_is_scoped(environment, tenant, allowed):
    from remote_fixture import qualified

    settings = qualified(
        environment=environment,
        codex_allowed_versions=("0.177.0",),
        codex_trusted_tenants=("trial", "other"),
        codex_validation_tenants=("trial", "untrusted"),
    )
    gate = _codex_stage_gate(settings)
    assert gate.permits(CodexProtocol.APP_SERVER, version="0.177.0", tenant_id=tenant) is allowed
    assert not gate.permits(CodexProtocol.APP_SERVER, version="0.169.0", tenant_id=tenant)


def controls(timeout=10):
    mailbox = AsyncMock()
    mailbox.create.return_value = uuid4()
    turn = SimpleNamespace(thread="thread", turn="turn", finished=asyncio.Event())
    return TurnControls(
        mailbox,
        AsyncMock(),
        turn,
        {"interactive_input": True, "terminal_execution": True},
        True,
        timeout,
        "/work",
    )


def message(method="commandExecution/requestApproval", **params):
    return {
        "method": "item/" + method,
        "id": 1,
        "params": {
            "threadId": "thread",
            "turnId": "turn",
            "kind": "command",
            "cwd": "/work",
            "command": "pwd",
            **params,
        },
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("changes", "allowed"),
    [
        ({}, True),
        ({"command": "ls"}, True),
        ({"command": "pwd; other"}, False),
        ({"cwd": "/other"}, False),
        ({"kind": "writeStdin"}, False),
        ({"networkApprovalContext": {"host": "example.org"}}, False),
        ({"proposedExecpolicyAmendment": ["pwd"]}, False),
    ],
)
async def test_approval_is_narrow(changes, allowed):
    control = controls()
    request = message(**changes)
    await control._request(request)
    assert control.mailbox.create.await_args.args[1]["allow"] is allowed
    with pytest.raises(AppServerProtocolError):
        await control._request(request)
    await control._deliver(
        {
            "kind": "command",
            "id": control.mailbox.create.return_value,
            "decision": "approve_once" if allowed else "deny",
        }
    )
    control.rpc.reply.assert_awaited_once_with(1, {"decision": "accept" if allowed else "decline"})


@pytest.mark.asyncio
async def test_expired_command_denied():
    control = controls(0)
    await control._request(message())
    key = control.mailbox.create.return_value
    await control._deliver({"kind": "command", "id": key, "decision": "approve_once"})
    control.rpc.reply.assert_awaited_once_with(1, {"decision": "decline"})
    control.mailbox.settle.assert_awaited_once_with(key, "expired")


@pytest.mark.asyncio
@pytest.mark.parametrize("secret", [True, False])
async def test_question(secret):
    control = controls()
    await control._request(
        message(
            "tool/requestUserInput",
            questions=[{"id": "question", "question": "Select", "isSecret": secret}],
        )
    )
    if secret:
        control.mailbox.create.assert_not_awaited()
        control.rpc.reply.assert_awaited_once_with(1, {"answers": {}})
        return
    await control._deliver(
        {
            "kind": "input",
            "id": control.mailbox.create.return_value,
            "decision": "answer",
            "answer": "choice",
        }
    )
    control.rpc.reply.assert_awaited_once_with(
        1, {"answers": {"question": {"answers": ["choice"]}}}
    )


@pytest.mark.asyncio
async def test_steer_requires_matching_ack():
    control = controls()
    control.rpc.call.return_value = {"turnId": "wrong"}
    with pytest.raises(AppServerProtocolError):
        await control._deliver({"kind": "steer", "id": uuid4(), "answer": "text"})
    assert control.rpc.call.await_args.args[1]["expectedTurnId"] == "turn"
    control.mailbox.settle.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["approve_once", "deny"])
async def test_fixed_guest_inspection_requires_user_response(decision):
    control = controls()
    host = control.rpc.host
    host.artifact_tools = [{"name": "inspect_project_directory"}]
    host.stage_artifact.return_value = "/workspace/project"
    request = message("tool/call", tool="inspect_project_directory", arguments={})
    await control._request(request)
    control.mailbox.create.assert_awaited_once_with(
        "command", {"allow": True, "command": "pwd"}, 10
    )
    host.stage_artifact.assert_not_awaited()
    await control._deliver(
        {"kind": "command", "id": control.mailbox.create.return_value, "decision": decision}
    )
    if decision == "approve_once":
        host.stage_artifact.assert_awaited_once_with("inspect_project_directory", {})
    else:
        host.stage_artifact.assert_not_awaited()
    assert control.rpc.reply.await_args.args[1]["success"] == (decision == "approve_once")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        {"arguments": {"command": "ls"}},
        {"turnId": "other"},
        {"namespace": "other"},
        {"tool": "unknown"},
    ],
)
async def test_inspection_rejects_unbound_request(change):
    control = controls()
    control.rpc.host.artifact_tools = [{"name": "inspect_project_directory"}]
    req = message("tool/call", tool="inspect_project_directory", arguments={})
    req["params"].update(change)
    await control._request(req)
    control.mailbox.create.assert_not_awaited()
    control.rpc.host.stage_artifact.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("timeout,decision", [(15, "deny"), (0, "approve_once")])
async def test_inspection_denial_returns_nonempty_tool_output(timeout, decision):
    control = controls(timeout)
    control.rpc.host.artifact_tools = [{"name": "inspect_project_directory"}]
    await control._request(message("tool/call", tool="inspect_project_directory", arguments={}))
    await control._deliver(
        {"kind": "command", "id": control.mailbox.create.return_value, "decision": decision}
    )
    control.rpc.host.stage_artifact.assert_not_awaited()
    result = control.rpc.reply.await_args.args[1]
    assert not result["success"]
    assert result["contentItems"] and result["contentItems"][0]["text"]
