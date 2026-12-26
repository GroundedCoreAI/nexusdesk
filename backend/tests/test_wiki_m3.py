import asyncio
from uuid import UUID

import pytest
from sqlalchemy import text
from test_platform_postgres import platform as _platform_fixture
from test_wiki_m2 import setup_library

from agent_platform.business_capabilities.knowledge.wiki.worker import WikiWorker

platform = _platform_fixture
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]


async def start(platform, auto: bool = False) -> tuple:
    client, runtime, settings = platform
    url, data = await setup_library(platform)
    response = await client.put(url, json={"enabled": True, "generation": 0, "auto_update": auto})
    assert response.status_code == 200, response.text
    return client, WikiWorker(runtime.repository.engine), settings.tenant_id, url, data


async def test_build_and_protect(platform) -> None:
    client, worker, t, url, data = await start(platform)
    jobs = url + "/jobs"
    assert (await client.post(jobs, json={"generation": 1})).status_code == 409
    assert not await worker.run_next("different-tenant")
    results = await asyncio.gather(worker.run_next(t), worker.run_next(t))
    assert sum(results) == 1
    job = (await client.get(jobs)).json()[0]
    assert job["status"] == "completed", job
    assert job["drafted"] == 1 and job["processed"] == 1
    assert (await client.get(url + "/pages")).json() == []
    pages = (await client.get(url + "/drafts")).json()
    assert len(pages) == 1
    page = url + "/pages/" + pages[0]["id"]
    draft = (await client.get(page + "/draft")).json()
    assert draft["sources"] == data["sources"] and "Warranty" in draft["body"]
    assert (await client.post(jobs, json={"generation": 1})).status_code == 202
    await worker.run_next(t)
    assert (await client.get(jobs)).json()[0]["drafted"] == 0
    assert (
        await client.put(page + "/draft", json={**data, "expected_version": 1})
    ).status_code == 200
    assert (await client.post(jobs, json={"generation": 1, "mode": "full"})).status_code == 202
    await worker.run_next(t)
    assert (await client.get(jobs)).json()[0]["protected"] == 1
    assert (await client.get(page + "/draft")).json()["body"] == "One year"


async def test_auto_and_revoke(platform) -> None:
    client, worker, t, url, data = await start(platform, True)
    jobs = url + "/jobs"
    assert await worker.run_next(t)
    page = url + "/pages/" + (await client.get(url + "/drafts")).json()[0]["id"]
    assert (
        await client.post(page + "/publish", json={"expected_version": 1, "generation": 1})
    ).status_code == 200

    async def change(enabled: bool) -> None:
        async with worker.engine.begin() as c:
            await c.execute(
                text("UPDATE knowledge_chunks SET enabled=:enabled,content='Updated' WHERE id=:id"),
                {"enabled": enabled, "id": UUID(data["sources"][0]["chunk_id"])},
            )
            await c.execute(
                text("UPDATE knowledge_wiki_settings SET next_scan=now() WHERE kb_id=:kb"),
                {"kb": UUID(url.split("/")[-2])},
            )

    await change(True)
    assert (await client.get(page)).status_code == 404
    assert await worker.run_next(t)
    assert await worker.run_next(t)
    assert (await client.get(jobs)).json()[0]["drafted"] == 1
    assert (await client.get(page + "/draft")).json()["version"] == 2
    await change(False)
    assert await worker.run_next(t)
    assert await worker.run_next(t)
    assert (await client.get(url + "/drafts")).json() == []
    assert (await client.get(jobs)).json()[0]["total"] == 0


async def test_cancel_late_worker_and_retry(platform, monkeypatch) -> None:
    client, worker, t, url, _ = await start(platform)
    jobs = url + "/jobs"
    old = await worker._claim(t)
    assert (await client.post(jobs + "/" + str(old["id"]) + "/cancel")).status_code == 200
    await worker._build(old)
    assert (await client.get(url + "/drafts")).json() == []
    await client.post(jobs, json={"generation": 1})

    async def broken(*args):
        raise ValueError("fixture")

    with monkeypatch.context() as m:
        m.setattr(worker, "_compile", broken)
        for _ in range(3):
            assert await worker.run_next(t)
        job = (await client.get(jobs)).json()[0]
        assert job["attempts"] == 3 and job["status"] == "failed"
    await client.post(jobs, json={"generation": 1})
    assert await worker.run_next(t)
    assert (await client.get(jobs)).json()[0]["status"] == "completed"
    await client.post(jobs, json={"generation": 1})
    assert (await client.put(url, json={"enabled": False, "generation": 1})).status_code == 200
    assert not await worker.run_next(t)
    assert (await client.get(jobs)).json()[0]["status"] == "cancelled"


async def test_takeover_long_chunk_and_cancelled_scan(platform) -> None:
    client, worker, t, url, data = await start(platform, True)
    jobs = url + "/jobs"
    first = (await client.get(jobs)).json()[0]
    assert (await client.post(jobs + "/" + first["id"] + "/cancel")).status_code == 200
    assert not await worker.run_next(t)
    assert (await client.get(jobs)).json()[0]["status"] == "cancelled"
    full = "保修说明\n" + "长" * 3900 + "最后一段"
    async with worker.engine.begin() as c:
        await c.execute(
            text("UPDATE knowledge_chunks SET content=:body WHERE id=:id"),
            {"body": full, "id": UUID(data["sources"][0]["chunk_id"])},
        )
    assert (await client.post(jobs, json={"generation": 1})).status_code == 202
    old = await worker._claim(t)
    async with worker.engine.begin() as c:
        await c.execute(
            text(
                "UPDATE knowledge_wiki_jobs SET lease_until=now()-interval '1 second' WHERE id=:id"
            ),
            {"id": old["id"]},
        )
    new = await worker._claim(t)
    assert new["owner"] != old["owner"] and old["id"] == new["id"]
    await worker._build(old)
    assert (await client.get(url + "/drafts")).json() == []
    await worker._build(new)
    job = (await client.get(jobs)).json()[0]
    assert job["status"] == "completed" and job["attempts"] == 2
    drafts = (await client.get(url + "/drafts")).json()
    page = (await client.get(url + "/pages/" + drafts[0]["id"] + "/draft")).json()
    assert full in page["body"]


async def test_source_revoked_in_flight(platform, monkeypatch) -> None:
    client, worker, t, url, data = await start(platform)
    compile_part = worker._compile

    async def revoke(scope, part):
        await compile_part(scope, part)
        async with worker.engine.begin() as c:
            await c.execute(
                text("UPDATE knowledge_chunks SET enabled=false WHERE id=:id"),
                {"id": UUID(data["sources"][0]["chunk_id"])},
            )

    monkeypatch.setattr(worker, "_compile", revoke)
    assert await worker.run_next(t)
    assert (await client.get(url + "/jobs")).json()[0]["status"] == "queued"
    assert await worker.run_next(t)
    assert (await client.get(url + "/jobs")).json()[0]["drafted"] == 0
    async with worker.engine.connect() as c:
        assert (
            await c.execute(
                text("SELECT count(*) FROM knowledge_wiki_pages WHERE kb_id=:kb"),
                {"kb": UUID(url.split("/")[-2])},
            )
        ).scalar() == 0


async def test_worker_loop_two_sources(platform) -> None:
    from agent_platform.business_capabilities.knowledge.bootstrap import build_knowledge_worker

    client, runtime, settings = platform
    url, data = await setup_library(platform)
    base = url.removesuffix("/wiki")
    kb = base.split("/")[-1]
    second = await client.post(
        f"/api/v1/knowledge-bases/{kb}/documents",
        json={"title": "Delivery", "content": "Shipping times"},
    )
    assert second.status_code == 201, second.text
    assert (await client.post(base + "/publish")).status_code == 202
    assert (
        await client.put(url, json={"enabled": True, "generation": 0, "auto_update": True})
    ).status_code == 200

    async def drain(count: int) -> dict:
        loop = build_knowledge_worker(runtime.groups.business, settings)
        task = asyncio.create_task(loop.serve())
        try:
            async with asyncio.timeout(15):
                while True:
                    jobs = (await client.get(url + "/jobs")).json()
                    if len(jobs) >= count and jobs[0]["status"] == "completed":
                        return jobs[0]
                    await asyncio.sleep(0.1)
        finally:
            loop.stop()
            await task

    assert (await drain(1))["drafted"] == 2
    chunk = data["sources"][0]["chunk_id"]
    edit = await client.patch(base + "/chunks/" + chunk, json={"content": "Warranty updated"})
    assert edit.status_code == 200, edit.text
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("UPDATE knowledge_wiki_settings SET next_scan=now() WHERE kb_id=:kb"),
            {"kb": UUID(kb)},
        )
    assert not await WikiWorker(runtime.repository.engine).run_next(settings.tenant_id)
    assert len((await client.get(url + "/jobs")).json()) == 1
    assert (await client.post(base + "/publish")).status_code == 202
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("UPDATE knowledge_wiki_settings SET next_scan=now() WHERE kb_id=:kb"),
            {"kb": UUID(kb)},
        )
    job = await drain(2)
    assert job["drafted"] == 1 and job["processed"] == 2
    pages = (await client.get(url + "/drafts")).json()
    assert sorted(p["version"] for p in pages) == [1, 2]
