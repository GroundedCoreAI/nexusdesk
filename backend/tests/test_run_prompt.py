from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import Response

from agent_platform.applications.customer_service import runtime_routes
from agent_platform.applications.platform_runtime.runtime_factory import (
    RuntimeFactory,
    freeze_prompt,
)
from agent_platform.business_capabilities.agent_config.service import AgentConfig
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import RuntimeBindings


def test_frozen_instructions_preserve_role_and_scope():
    base = Settings.model_fields["system_prompt"].default
    data = {"agent": {"config": AgentConfig(system_prompt="负责财务分析").model_dump()}}
    bindings = RuntimeBindings(policy=SimpleNamespace(check_rounds=lambda rounds, settings: rounds))
    factory = RuntimeFactory(None, bindings, None, Settings(system_prompt="later"), None)
    for entry in ("console", "workspace_employee", "customer_service"):
        snapshot = freeze_prompt(base, data, entry)["agent"]
        prompt = factory.effective(snapshot).system_prompt
        assert prompt == snapshot["run_system_prompt"]
        assert "负责财务分析" in prompt and "later" not in prompt and "你是客服助手" not in prompt
        assert ("propose_ticket" in prompt) == (entry == "customer_service")
    assert "run_system_prompt" not in data["agent"]


@pytest.mark.asyncio
@pytest.mark.parametrize("prompt", [None, "员工行为指令"])
async def test_prompt_detail_reads_only_saved_instruction(monkeypatch, prompt):
    agent = {"config": {"system_prompt": "do not reconstruct"}}
    if prompt:
        agent["run_system_prompt"] = prompt
    read = AsyncMock(return_value={"config": {"agent": agent}, "started_at": True})
    monkeypatch.setattr(runtime_routes, "get_run", read)
    response = Response()
    run_id = uuid4()
    request = object()
    result = await runtime_routes.get_run_prompt(run_id, request, response, "tenant")
    read.assert_awaited_once_with(run_id, request, "tenant")
    assert result == {"prompt": prompt}
    assert response.headers["Cache-Control"] == "no-store"
