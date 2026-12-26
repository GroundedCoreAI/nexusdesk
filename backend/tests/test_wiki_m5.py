import json
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from test_platform_postgres import platform as _platform_fixture
from test_wiki_m2 import setup_library

from agent_platform.business_capabilities.knowledge.wiki.ranking import rank
from agent_platform.business_capabilities.knowledge.wiki.synthesis import (
    request_for,
    validate_article,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError

platform = _platform_fixture


def answer(*claims: tuple[int, str]) -> dict:
    return {
        "call_id": uuid4(),
        "demo": False,
        "payload": {
            "content": json.dumps(
                {
                    "title": "Terms",
                    "claims": [{"statement": "Policy", "source": i, "quote": q} for i, q in claims],
                }
            )
        },
    }


def test_two_documents_and_invalid_citations() -> None:
    rows = [{"doc": 1, "content": "7 days"}, {"doc": 2, "content": "5 days"}]
    assert not request_for(rows).tools
    title, body = validate_article(answer((1, "7 days"), (2, "5 days")), rows)
    assert title == "Terms" and "[1]" in body and "[2]" in body
    for response in (
        answer((2, "7 days")),
        answer((1, "7 days")),
        answer((3, "5 days")),
        {"payload": {"content": "not JSON"}},
        {"payload": {"tool_calls": [{}]}},
    ):
        with pytest.raises(DomainError):
            validate_article(response, rows)
    with pytest.raises(DomainError):
        request_for([{"doc": 1, "content": "a" * 25000}])


def test_rank_title_and_no_evidence() -> None:
    assert rank("退款", "退款", "")[0] > rank("退款", "政策", "退款")[0] > 0
    assert rank("如何办理", "办理", "如何")[0] == 0


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_manual_generation_revalidates(platform, monkeypatch) -> None:
    client, runtime, settings = platform
    url, data = await setup_library(platform)
    await client.put(url, json={"generation": 0, "enabled": True})
    pid = (await client.post(url + "/pages", json=data)).json()["id"]
    profile = uuid4()
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("""INSERT INTO gateway_profiles(id,tenant_id,name,spec,published_version)
            VALUES(:p,:t,'Wiki isolated fixture','{"operation":"chat"}',1)"""),
            {"p": profile, "t": settings.tenant_id},
        )
    profiles = await client.get(url + "/profiles")
    assert profiles.status_code == 200, profiles.text
    calls = []
    mode = "demo"

    async def invoke(tenant, profile_id, version, request, actor):
        assert tenant == settings.tenant_id and profile_id == profile and version == 1
        assert actor and not request.tools
        assert "Warranty lasts one year." in request.messages[-1].content
        calls.append(mode)
        if mode == "revoke":
            async with runtime.repository.engine.begin() as c:
                await c.execute(
                    text("UPDATE knowledge_chunks SET enabled=false WHERE id=:id"),
                    {"id": UUID(data["sources"][0]["chunk_id"])},
                )
        return {**answer((1, "one year")), "demo": mode == "demo"}

    monkeypatch.setattr(runtime.groups.business.knowledge_workspace.gateway, "invoke", invoke)
    body = {
        "profile_id": str(profile),
        "profile_version": 1,
        "pages": [{"id": pid, "version": 1}],
        "generation": 1,
    }
    path = url + "/synthesize"
    stale = await client.post(path, json={**body, "profile_version": 2})
    assert stale.status_code == 409, stale.text
    assert not calls
    demo = await client.post(path, json=body)
    assert demo.status_code == 422 and "wiki_demo_cannot_generate" in demo.text
    mode = "ok"
    saved = await client.post(path, json=body)
    assert saved.status_code == 201, saved.text
    page = url + "/pages/" + saved.json()["id"]
    assert (await client.get(page)).status_code == 404
    draft = (await client.get(page + "/draft")).json()
    assert draft["sources"] == data["sources"] and "one year" in draft["body"]
    mode = "revoke"
    assert (await client.post(path, json=body)).status_code == 404
    assert calls == ["demo", "ok", "revoke"]
    assert (await client.get(page + "/draft")).status_code == 404
    async with runtime.repository.engine.connect() as c:
        assert (
            await c.execute(
                text("SELECT count(*) FROM knowledge_wiki_pages WHERE kb_id=:kb"),
                {"kb": UUID(url.split("/")[-2])},
            )
        ).scalar() == 2
