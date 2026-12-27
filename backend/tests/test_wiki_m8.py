"""Test strategy selection with a real local Worker and a deterministic model."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError
from test_authorization_phase_3_profiles import _member, _settings
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform
from test_wiki_m2 import setup_library

from agent_platform.applications.customer_service.main import create_app
from agent_platform.business_capabilities.agent_config.config_models import AgentConfig
from agent_platform.business_capabilities.agent_config.global_resources import publication_config
from agent_platform.business_capabilities.knowledge.wiki.runtime import merge

platform = _platform


def test_binding_and_global_defaults():
    kid = uuid4()
    config = AgentConfig(system_prompt="test")
    assert not config.knowledge_strategies
    with pytest.raises(ValidationError):
        AgentConfig(system_prompt="test", knowledge_strategies={kid: "wiki"})
    with pytest.raises(ValidationError):
        AgentConfig(
            system_prompt="test", knowledge_base_ids=[kid], knowledge_strategies={kid: "other"}
        )
    all_resources = AgentConfig(
        system_prompt="test",
        resource_mode="global",
        knowledge_base_ids=[kid],
        knowledge_strategies={kid: "wiki"},
    )
    assert not publication_config(all_resources).knowledge_strategies


def test_fusion_deduplicates_and_bounds_context():
    rag = {"chunk_id": "a", "knowledge_base_ids": ["X"], "excerpt": "a"}
    page = {**rag, "page_id": "page", "excerpt": "ab"}
    merged = merge([[rag], [page], [{**rag, "knowledge_base_ids": ["Y"]}]], 2, 3)
    assert merged[0]["knowledge_base_ids"] == ["X", "Y"]
    assert merged[1]["page_id"] == "page"
    assert len(merge([[rag], [page]], 2, 2)) == 1
    assert len(merge([[rag], [page]], 1, 3)) == 1


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.parametrize("strategy", ["wiki", "wiki_fallback", "mixed"])
async def test_employee_wiki_withdrawal(platform, monkeypatch, strategy):
    _, _, original = platform
    settings = _settings(
        original,
        knowledge_directory_scope={
            "tenant": original.tenant_id,
            "business_id": "customer-service",
            "workspace_id": "default",
            "namespace": "runtime",
            "stream": "main",
            "max_age_seconds": 60,
        },
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        await check_withdrawal(client, app.state.runtime, settings, platform, monkeypatch, strategy)


async def check_withdrawal(client, runtime, settings, platform, monkeypatch, strategy):
    base = platform[0]
    admin = await _member(base, "m8-admin", "admin")
    operator = await _member(base, "m8-operator", "operator")
    wiki, page = await setup_library(platform)
    kid = wiki.split("/")[-2]
    assert (await base.put(wiki, json={"enabled": True, "generation": 0})).status_code == 200
    page["body"] = "Warranty curated-only"
    saved = await base.post(wiki + "/pages", json=page)
    url = wiki + "/pages/" + saved.json()["id"]
    version = {"generation": 1, "expected_version": 1}
    assert (await base.post(url + "/publish", json=version)).status_code == 200
    agent, body = await create_agent(base, ["knowledge_search"], [kid], publish=False)
    path = "/api/v1/agents/" + agent["id"]
    if strategy == "mixed":
        second_wiki, _ = await setup_library(platform)
        other = second_wiki.split("/")[-2]
        body["config"]["knowledge_base_ids"].append(other)
        body["config"]["knowledge_strategies"] = {kid: "wiki", other: "rag"}
    else:
        body["config"]["knowledge_strategies"] = {kid: strategy}
    assert (await base.put(path, json={**body, "revision": 1})).status_code == 200
    assert (await base.post(path + "/publish", json={"revision": 2})).status_code == 200
    grants = "/api/v1/authorization/grants"
    assert (await base.post(grants + "/seed", headers=admin)).status_code == 201
    grant = await client.post(
        grants,
        headers=admin,
        json={
            "subject_type": "ROLE",
            "subject_id": "operator",
            "resource_id": "tool:knowledge.search",
            "resource_version": "v1",
            "effect": "ALLOW",
            "reason": "PILOT",
            "effective_at": datetime.now(UTC).isoformat(),
        },
    )
    assert grant.status_code == 201, grant.text
    worker = runtime.worker
    payloads = []

    async def invoke(tenant, profile_id, version, request, run_id=None, **kwargs):
        payloads.append(request.model_dump_json())
        call = {"name": "knowledge_search", "args": {"query": "Warranty"}, "id": "m8-tool-call"}
        return {
            "payload": {
                "content": ""
                if len(payloads) == 1
                else "curated-only"
                if "curated-only" in payloads[-1]
                else "done",
                "tool_calls": [call] if len(payloads) == 1 else [],
            },
            "usage": None,
            "call_id": uuid4(),
            "model_name": "demo",
        }

    monkeypatch.setattr(worker.runtime.bindings.gateway, "invoke", invoke)

    conv = await client.post(
        "/api/v1/conversations",
        headers=operator,
        json={
            "agent_id": agent["id"],
            "external_id": "playground-" + str(uuid4()),
            "source": "playground",
        },
    )
    assert conv.status_code == 201, conv.text

    async def ask():
        payloads.clear()
        response = await client.post(
            "/api/v1/conversations/" + conv.json()["id"] + "/messages",
            headers=operator,
            json={"content": "Warranty"},
        )
        assert response.status_code == 202, response.text
        row = await runtime.repository.claim(worker.owner, 30, settings.tenant_id)
        await worker._execute(row)
        rid = response.json()["run"]["id"]
        result = (await client.get("/api/v1/runs/" + rid, headers=operator)).json()
        assert result["status"] == "completed", result
        events = await runtime.repository.events(
            UUID(rid), settings.tenant_id, scope=settings.assistant_profile_scope
        )
        return [e["data"] for e in events if e["type"] == "knowledge.retrieved"]

    first = await ask()
    if strategy == "mixed":
        assert {(s["kb_id"], s["retrieval"]) for s in first[0]["sources"]} == {
            (kid, "wiki"),
            (other, "rag"),
        }
        assert "curated-only" in payloads[-1] and "lasts one year" in payloads[-1]
        return
    assert first and first[0]["sources"][0]["retrieval"] == "wiki", payloads
    assert "curated-only" in payloads[-1] and "lasts one year" not in payloads[-1]
    assert (
        await base.post(
            url + "/review", json={**version, "action": "withdraw", "reason": "changed"}
        )
    ).status_code == 200
    second = await ask()
    assert second
    assert all("curated-only" not in p for p in payloads)
    if strategy == "wiki":
        assert not second[0]["sources"] and "lasts one year" not in payloads[-1]
        assert second[0]["routes"][0]["rag"] is False
        body["config"]["knowledge_strategies"] = {kid: "rag"}
        assert (await base.put(path, json={**body, "revision": 2})).status_code == 200
        assert (await base.post(path + "/publish", json={"revision": 3})).status_code == 200
        conv = await client.post(
            "/api/v1/conversations",
            headers=operator,
            json={
                "agent_id": agent["id"],
                "external_id": "playground-" + str(uuid4()),
                "source": "playground",
            },
        )
        third = await ask()
        assert third[0]["sources"][0]["retrieval"] == "rag"
        assert "lasts one year" in payloads[-1]
    else:
        assert second[0]["sources"][0]["retrieval"] == "rag"
        assert "lasts one year" in payloads[-1]
