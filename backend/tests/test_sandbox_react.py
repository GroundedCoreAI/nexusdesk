"""Synthetic agent tool calls exercise policy, branch propagation and safe event fields."""

import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent_platform.business_capabilities.skill_library.sandbox import SkillSandbox
from agent_platform.core_platform.agent_execution.events.step_context import (
    branch,
    current_round,
    deadline,
)
from agent_platform.core_platform.agent_runtime.engine import RuntimeEngine
from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.authorization.repository import GrantDecision, GrantRepository
from agent_platform.core_platform.platform_services.integrations.business_tools.platform_tools import (
    PlatformTools,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.policy_harness.service import ExecutionPolicy


@pytest.mark.asyncio
@pytest.mark.parametrize("granted", [True, False])
async def test_react_sandbox_authorization_and_feedback(monkeypatch, granted):
    aid = str(uuid4())
    identity = RunBinding(
        tenant_id="example",
        business_id="customer-service",
        workspace_id="default",
        principal_id=str(uuid4()),
        role="admin",
        conversation_id=uuid4(),
        run_id=uuid4(),
        assistant_version=aid + ":1",
        authorized_at=datetime.now(UTC),
    )
    row = {
        **identity.model_dump(),
        "id": identity.run_id,
        "authorization_owner_id": identity.principal_id,
        "conversation_authorization_owner_id": identity.principal_id,
        "authorization_binding": identity.model_dump(mode="json"),
        "config": {"agent": {"id": aid, "version": 1, "tools": [], "config": {}}},
    }
    settings = Settings(
        tenant_id="example",
        opensandbox_endpoint="https://fixture.invalid",
        opensandbox_qualification="b" * 64,
        opensandbox_image="fixture.invalid/python@sha256:" + "a" * 64,
    )
    service = SkillSandbox(None, settings)
    assert service.handler(row) is None
    grant = {
        "tenant": "example",
        "business": "customer-service",
        "workspace": "default",
        "actor": identity.principal_id,
        "origin": "live_run",
        "endpoint": settings.opensandbox_endpoint,
        "access_profile": "docker-server-proxy-v1",
        "qualification": settings.opensandbox_qualification,
        "image": settings.opensandbox_image,
        "skill": "sum",
        "revision": 1,
        "digest": "sha256:" + "a" * 64,
        "agent_id": aid,
        "agent_version": 2,
    }
    settings.skill_sandbox_approvals = [grant]
    assert service.handler(row) is None
    settings.skill_sandbox_approvals = [{**grant, "agent_version": 1}]
    assert service.handler(row) is None
    legacy = dict(settings.skill_sandbox_approvals[0])
    legacy.pop("access_profile")
    settings.skill_sandbox_approvals.append(legacy)
    pin = {k: grant[k] for k in ("skill", "revision", "digest")}
    row["config"]["agent"]["sandbox_pin"] = {**pin, "revision": 2}
    assert service.handler(row) is None
    row["config"]["agent"]["sandbox_pin"] = pin
    handler = service.handler(row)
    assert handler is not None
    registry = SimpleNamespace(enabled=AsyncMock(return_value=False))
    policy = ExecutionPolicy(registry)
    bindings = SimpleNamespace(
        settings=settings,
        engine=object(),
        policy=policy,
        tool_contributions=[],
        extensions=None,
        ledger=None,
    )
    decision = GrantDecision(
        "admin",
        1,
        (),
        granted,
        scope=(identity.principal_id, "example", "customer-service", "default"),
    )
    monkeypatch.setattr(GrantRepository, "evaluate", AsyncMock(return_value=decision))
    events = []

    async def emit(kind, data):
        events.append((kind, data))

    tools = PlatformTools(
        SimpleNamespace(specs={}),
        bindings,
        row,
        ["sandbox_calculate"],
        [],
        emit,
        calculation=handler,
    )
    monkeypatch.setattr(tools.authorization_ledger, "record", AsyncMock())
    assert [item["function"]["name"] for item in tools.schemas] == ["sandbox_calculate"]
    seen = []

    async def submit(target, body, binding, run):
        assert binding == identity and run["id"] == target.origin_id and target.resource == "sum"
        assert current_round.get() == 1 and branch.get() == 1
        assert 0 < deadline.get() - time.monotonic() <= 30
        assert body.input.items == [1250, 1250]
        seen.append(body.request_id)
        return {"status": "succeeded", "total_cents": 2500}

    monkeypatch.setattr(service, "submit", submit)

    async def ask(messages):
        if isinstance(messages[-1], ToolMessage):
            assert ("2500" in messages[-1].content) == granted
            return AIMessage(content="done")
        return AIMessage(
            content="",
            tool_calls=[
                {"name": "sandbox_calculate", "args": {"items": [1250, 1250]}, "id": "demo"}
            ],
        )

    engine = RuntimeEngine(SimpleNamespace(ainvoke=ask), tools, settings)
    for _ in range(2):
        await engine.run("demo", [], emit)
    registry.enabled.assert_not_awaited()
    assert len(seen) == (2 if granted else 0)
    assert len(set(seen)) == int(granted)
    assert "1250" not in str([data.get("args") for kind, data in events if kind == "tool.started"])


@pytest.mark.asyncio
async def test_calculation_grant_requires_reviewed_actor_independent_of_knowledge(monkeypatch):
    from agent_platform.core_platform.authorization.repository import GrantInput
    from agent_platform.core_platform.platform_services.persistence.store import DomainError
    from agent_platform.extension_contracts import BusinessScope

    actor = str(uuid4())
    scope = BusinessScope(tenant_id="example", business_id="customer-service", workspace_id="test")
    settings = Settings(
        tenant_id="example",
        opensandbox_endpoint="https://fixture.invalid",
        opensandbox_qualification="b" * 64,
        opensandbox_image="fixture.invalid/python@sha256:" + "a" * 64,
    )
    approval = {
        "tenant": scope.tenant_id,
        "business": scope.business_id,
        "workspace": scope.workspace_id,
        "actor": actor,
        "origin": "live_run",
        "endpoint": settings.opensandbox_endpoint,
        "access_profile": "docker-server-proxy-v1",
        "qualification": settings.opensandbox_qualification,
        "image": settings.opensandbox_image,
        "skill": "sum",
        "revision": 1,
        "digest": "sha256:" + "c" * 64,
        "agent_id": str(uuid4()),
        "agent_version": 1,
    }
    service = SkillSandbox(None, settings)
    repo = GrantRepository(None, approved_calculator=service.approved_actor)
    monkeypatch.setattr(repo, "_role", AsyncMock(return_value="admin"))
    grant = GrantInput(
        subject_type="USER",
        subject_id=actor,
        resource_id="tool:skill.calculate",
        resource_version="v1",
        effect="ALLOW",
        reason="TEST",
        effective_at=datetime.now(UTC),
    )
    with pytest.raises(DomainError):
        await GrantRepository(None, tool_pilot_scope=scope).validate_grant(None, scope, grant)
    for changes in (
        {"origin": "skill_test"},
        {"actor": str(uuid4())},
        {"workspace": "other"},
        {"agent_id": None},
        {"qualification": "c" * 64},
        {"business": "other"},
        {"tenant": "other"},
    ):
        settings.skill_sandbox_approvals = [{**approval, **changes}]
        with pytest.raises(DomainError):
            await repo.validate_grant(None, scope, grant)
    settings.skill_sandbox_approvals = [approval]
    assert await repo.validate_grant(None, scope, grant) == grant
    with pytest.raises(DomainError):
        await repo.validate_grant(
            None, scope, grant.model_copy(update={"resource_id": "tool:knowledge.search"})
        )
    with pytest.raises(DomainError):
        await repo.validate_grant(None, scope, grant.model_copy(update={"subject_type": "ROLE"}))
