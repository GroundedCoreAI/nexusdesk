import asyncio
from uuid import UUID

import pytest
from sqlalchemy import text
from test_platform_postgres import platform as _platform_fixture

platform = _platform_fixture
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]
ROOT = "/api/v1/knowledge-workspace/libraries/"


async def setup_library(platform) -> tuple[str, dict]:
    client, runtime, settings = platform
    kb = (await client.post("/api/v1/knowledge-bases", json={"name": "Wiki sandbox"})).json()["id"]
    path = ROOT + kb
    created = await client.post(
        f"/api/v1/knowledge-bases/{kb}/documents",
        json={"title": "Returns", "content": "Warranty lasts one year."},
    )
    assert created.status_code == 201, created.text
    publish = await client.post(path + "/publish")
    assert publish.status_code == 202, publish.text
    assert await runtime.groups.business.knowledge_workspace.run_next(settings.tenant_id)
    async with runtime.repository.engine.connect() as c:
        row = (
            await c.execute(
                text("""SELECT ch.id,l.document_id,l.published_version FROM knowledge_links l
            JOIN knowledge_chunks ch ON ch.document_id=l.document_id AND ch.version=l.published_version
            WHERE l.kb_id=:kb"""),
                {"kb": UUID(kb)},
            )
        ).one()
    ref = {
        "chunk_id": str(row.id),
        "document_id": str(row.document_id),
        "published_version": row.published_version,
    }
    return path + "/wiki", {
        "generation": 1,
        "expected_version": 0,
        "title": "Coverage",
        "body": "One year",
        "sources": [ref],
    }


async def test_wiki_lifecycle(platform) -> None:
    client, _, _ = platform
    url, data = await setup_library(platform)
    assert (await client.get(url)).json() == {
        "enabled": False,
        "auto_update": False,
        "generation": 0,
    }
    assert (await client.post(url + "/pages", json=data)).status_code == 404
    enable = {"enabled": True, "generation": 0, "auto_update": True}
    response = await client.put(url, json=enable)
    assert response.status_code == 200, response.text
    assert (await client.put(url, json=enable)).status_code == 409
    assert (await client.post(url + "/pages", json={**data, "sources": []})).status_code == 422
    created = await client.post(url + "/pages", json=data)
    assert created.status_code == 201, created.text
    page = url + "/pages/" + created.json()["id"]
    assert (await client.get(url + "/pages")).json() == []
    assert (await client.post(url + "/search", json={"query": "One year"})).json()["items"] == []
    assert len((await client.get(url + "/drafts")).json()) == 1
    assert (await client.get(page)).status_code == 404
    assert (await client.get(page + "/draft")).json()["sources"] == data["sources"]
    approval = {"generation": 1, "expected_version": 1}
    assert (await client.post(url + "/search", json={"query": "One year"})).json()["items"] == []
    approved = await client.post(page + "/publish", json=approval)
    assert approved.status_code == 200, approved.text
    assert (await client.post(url + "/search", json={"query": "One year"})).json()["items"][0][
        "version"
    ] == 1
    assert "Warranty" in (await client.get(page)).json()["previews"][0]["content"]
    assert (await client.get(page)).json()["body"] == "One year"
    edit = {**data, "body": "12 months", "expected_version": 1}
    responses = await asyncio.gather(*(client.put(page + "/draft", json=edit) for _ in range(2)))
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert (await client.get(page)).json()["body"] == "One year"
    assert (await client.post(page + "/publish", json=approval)).status_code == 409
    assert (
        await client.post(page + "/publish", json={**approval, "expected_version": 2})
    ).status_code == 200
    assert (await client.get(page)).json()["body"] == "12 months"
    assert (await client.get(page + "/versions/1")).json()["body"] == "One year"
    assert (await client.put(url, json={"generation": 1, "enabled": False})).status_code == 200
    assert (await client.get(page)).status_code == 404
    assert (await client.put(url, json={"generation": 2, "enabled": True})).status_code == 200
    assert (await client.get(page)).json()["version"] == 2
    assert (
        await client.put(page + "/draft", json={**edit, "expected_version": 2})
    ).status_code == 409


async def test_wiki_scope_and_revoke(platform) -> None:
    client, runtime, _ = platform
    url, data = await setup_library(platform)
    other, _ = await setup_library(platform)
    for path in (url, other):
        assert (await client.put(path, json={"generation": 0, "enabled": True})).status_code == 200
    assert (await client.post(other + "/pages", json=data)).status_code == 404
    ref = data["sources"][0]
    bad = {**data, "sources": [{**ref, "published_version": ref["published_version"] + 1}]}
    assert (await client.post(url + "/pages", json=bad)).status_code == 404
    response = await client.post(url + "/pages", json=data)
    pid = response.json()["id"]
    page = url + "/pages/" + pid
    approve = {"generation": 1, "expected_version": 1}
    assert (await client.post(page + "/publish", json=approve)).status_code == 200
    assert (await client.get(other + "/pages/" + pid)).status_code == 404
    assert len((await client.get(url + "/pages")).json()) == 1
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("UPDATE knowledge_chunks SET enabled=false WHERE id=:id"),
            {"id": UUID(ref["chunk_id"])},
        )
    for suffix in ("", "/draft", "/versions/1"):
        assert (await client.get(page + suffix)).status_code == 404
    assert (await client.get(url + "/pages")).json() == []
    assert (await client.post(url + "/search", json={"query": "One year"})).json()["items"] == []
    assert (await client.post(page + "/publish", json=approve)).status_code == 404


async def test_enrollment_hides_previous_page(platform) -> None:
    client, runtime, settings = platform
    url, data = await setup_library(platform)
    kb = UUID(url.split("/")[-2])
    assert (await client.put(url, json={"enabled": True, "generation": 0})).status_code == 200
    created = await client.post(url + "/pages", json=data)
    page = url + "/pages/" + created.json()["id"]
    assert (
        await client.post(page + "/publish", json={"generation": 1, "expected_version": 1})
    ).status_code == 200
    assert (await client.get(page + "/versions")).json()[0]["version"] == 1
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("""INSERT INTO knowledge_acl_revisions
              (tenant_id,business_id,workspace_id) VALUES (:tenant,'customer-service','default')
              ON CONFLICT DO NOTHING"""),
            {"tenant": settings.tenant_id},
        )
        await c.execute(
            text("""INSERT INTO knowledge_acl_enrollments
            (kb_id,tenant_id,business_id,workspace_id,disposition_id)
            VALUES (:kb,:tenant,'customer-service','default',gen_random_uuid())"""),
            {"kb": kb, "tenant": settings.tenant_id},
        )
    for suffix in ("", "/draft", "/versions", "/versions/1"):
        result = await client.get(page + suffix)
        assert result.status_code == 404, result.text
    assert (await client.get(url + "/pages")).json() == []
    assert (await client.post(url + "/search", json={"query": "One year"})).json()["items"] == []
    assert (await client.get(url + "/drafts")).json() == []
