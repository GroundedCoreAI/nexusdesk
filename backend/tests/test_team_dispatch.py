"""Pure contract cases for CLI team admission, handoff and request validation."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_platform.applications.platform_runtime.team_dispatch import prompt
from agent_platform.business_capabilities.agent_config.teams import (
    TeamTaskInput,
    execution_protocol,
)


@pytest.mark.parametrize("mode", ["persistent", "ephemeral"])
def test_only_cli_protocol_qualifies(mode: str) -> None:
    config = {
        "system_prompt": "Test",
        "engine": {"engine_id": "codex", "protocol_id": "cli_exec", "adapter_version": "v1"},
        "codex": {"version": "0.169.0", "session_mode": mode, "protocol": "cli_exec"},
        "react": None,
    }
    assert execution_protocol(config) == "cli_exec"
    config["engine"]["protocol_id"] = "app_server"
    assert execution_protocol(config) != "cli_exec"
    config["codex"]["protocol"] = "app_server"
    assert execution_protocol(config) != "cli_exec"
    assert execution_protocol({"system_prompt": "legacy"}) == "react"
    assert execution_protocol(None) is None


def test_assignment_contract() -> None:
    assignment = {"agent_id": uuid4(), "instruction": "research"}
    body = {"id": uuid4(), "content": "report"}
    for mode, items in [
        ("parallel", []),
        ("serial", [assignment, assignment]),
        ("single", [assignment]),
    ]:
        with pytest.raises(ValidationError):
            TeamTaskInput.model_validate({**body, "mode": mode, "assignments": items})


def test_summary_preserves_order_and_budget() -> None:
    results = [{"output": f"item-{n} " + "x" * 8000} for n in range(10)]
    message = prompt("a" * 5000, {"instruction": ""}, results)
    assert len(message) <= 8000
    assert all(f"item-{n} " in message for n in range(10))
    assert message.index("item-0 ") < message.index("item-9 ")


@pytest.mark.asyncio
async def test_publication_status_is_required(monkeypatch):
    from agent_platform.business_capabilities.agent_config import teams
    from agent_platform.extension_contracts import BusinessScope

    agent_id = uuid4()
    cli = {
        "system_prompt": "Fixture",
        "engine": {"engine_id": "codex", "protocol_id": "cli_exec", "adapter_version": "v1"},
        "codex": {"version": "0.169.0"},
        "react": None,
    }
    row = {
        "id": agent_id,
        "work_enabled": True,
        "archived": False,
        "published_version": 1,
        "config": cli,
    }

    async def read(*args, **kwargs):
        return [dict(row)]

    monkeypatch.setattr(teams, "many", read)
    for key, value in [("archived", True), ("work_enabled", False), ("published_version", None)]:
        original = row[key]
        row[key] = value
        status = await teams.executors(None, BusinessScope(tenant_id="test"), [agent_id])
        assert not status[agent_id]["executor_eligible"]
        row[key] = original


def test_task_cutover_preserves_operator_baseline_without_custom_defaults() -> None:
    from agent_platform.core_platform.platform_services.identity.machine_profiles import (
        MACHINE_PROFILES,
    )
    from agent_platform.core_platform.platform_services.identity.permissions import (
        ACTION_REGISTRY,
        permissions_for,
    )

    split = {"team.task.submit", "team.task.control", "team.task.review"}
    assert all(
        ACTION_REGISTRY[action].assignable and not ACTION_REGISTRY[action].delegable
        for action in split
    )
    assert not ACTION_REGISTRY["team.task.manage"].assignable
    baseline = split | {"team.task.manage"}
    for role in ("operator", "admin"):
        assert baseline <= permissions_for(role)
    for role in ("viewer", "custom"):
        assert baseline.isdisjoint(permissions_for(role))
    for (_, profile), actions in MACHINE_PROFILES.items():
        if profile == "viewer":
            assert baseline.isdisjoint(actions)
        else:
            assert baseline <= actions
