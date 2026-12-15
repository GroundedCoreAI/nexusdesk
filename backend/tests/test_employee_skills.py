from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_platform.business_capabilities.agent_config.config_models import AgentConfig
from agent_platform.business_capabilities.skill_library import agent_bindings
from agent_platform.core_platform.platform_services.persistence.store import DomainError


def test_duplicate_pins_rejected():
    sid = uuid4()
    with pytest.raises(ValidationError, match="duplicate_skill"):
        AgentConfig(system_prompt="role", skill_refs=[{"id": sid, "version": v} for v in (1, 2)])


@pytest.mark.asyncio
async def test_pinned_instructions_preserve_order_and_leave_draft_unchanged(monkeypatch):
    first, second, aid = uuid4(), uuid4(), uuid4()
    config = AgentConfig(
        system_prompt="role", skill_refs=[{"id": first, "version": 1}, {"id": second, "version": 2}]
    )

    async def lookup(conn, sql, **params):
        assert params["aid"] == aid and params["tenant"] == "scope"
        return [
            {"id": second, "version": 2, "skill_key": "b", "instructions": "second"},
            {"id": first, "version": 1, "skill_key": "a", "instructions": "first"},
        ]

    monkeypatch.setattr(agent_bindings, "many", lookup)
    assert (
        await agent_bindings.employee_prompt(
            None, "scope", aid, AgentConfig(system_prompt="legacy")
        )
        == "legacy"
    )
    output = await agent_bindings.employee_prompt(None, "scope", aid, config)
    assert output == "role\n\n[Skill a v1]\nfirst\n\n[Skill b v2]\nsecond"
    assert config.system_prompt == "role"
    config.system_prompt = "x" * 16000
    with pytest.raises(DomainError, match="agent_skill_prompt_too_long"):
        await agent_bindings.employee_prompt(None, "scope", aid, config)
    config.skill_refs[0].version = 3
    with pytest.raises(DomainError, match="agent_skill_unavailable"):
        await agent_bindings.employee_prompt(None, "scope", aid, config)
