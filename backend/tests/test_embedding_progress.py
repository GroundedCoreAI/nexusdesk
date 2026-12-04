import pytest
from test_platform_postgres import platform as _platform_fixture

from agent_platform.business_capabilities.knowledge.vector_backends import MilvusBackend
from agent_platform.core_platform.platform_services.persistence.store import DomainError

platform = _platform_fixture
ROOT = "/api/v1/knowledge-workspace"


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_document_embedding_counts_follow_successful_batches(platform):
    from test_model_gateway import setup

    client, services, settings = platform
    _, _, profile = await setup(client, "embed")
    response = await client.post(
        "/api/v1/knowledge-bases",
        json={
            "name": "progress",
            "mode": "vector",
            "embedding": {"id": profile["id"], "version": 1},
        },
    )
    assert response.status_code == 201, response.text
    kid = response.json()["id"]
    upload = await client.post(
        ROOT + f"/uploads?filename=progress.md&kb={kid}", content=("知识内容。" * 5000).encode()
    )
    did = upload.json()["id"]
    w = services.groups.business.knowledge_workspace
    await w.run_next(settings.tenant_id)

    async def document():
        return (await client.get(ROOT + f"/libraries/{kid}")).json()["documents"][0]

    assert (await document())["embedded_chunk_count"] == 0
    # The batch counter is a Milvus-side contract: one REST upsert per 16 chunks.
    # The wired index may be backed by pgvector, so swap in a Milvus backend and
    # stub its transport. The dummy URL satisfies the backend's "configured?" guard.
    index = services.groups.business.vector_index
    original_backend = index.backend
    backend = MilvusBackend(
        index.client,
        index.settings.model_copy(update={"milvus_url": "http://milvus.invalid"}),
    )
    original_request = backend.request
    batches = 0
    fail = False

    async def milvus(path, body):
        nonlocal batches
        if path == "entities/upsert":
            current = await document()
            assert current["embedded_chunk_count"] == min(batches * 16, current["chunk_count"])
            assert current["embedding_count_source"] == "building"
            if fail and batches == 1:
                raise DomainError("test_upsert_failed", 502)
            batches += 1
        return {}

    backend.request = milvus
    index.backend = backend
    try:
        await w.run_next(settings.tenant_id)
        assert (await document())["embedding_count_source"] == "draft"
        response = await client.post(ROOT + f"/libraries/{kid}/publish")
        assert response.status_code == 202, response.text
        await w.run_next(settings.tenant_id)
        doc = await document()
        assert doc["embedded_chunk_count"] == doc["chunk_count"] > 16
        assert doc["embedding_count_source"] == "published"
        # A new draft must not inherit vectors from the old published version.
        saved = await client.put(
            ROOT + f"/documents/{did}/draft", json={"revision": 1, "policy": {"size": 700}}
        )
        assert saved.status_code == 200
        await client.post(ROOT + f"/libraries/{kid}/documents", json={"document_id": did})
        assert (await document())["embedded_chunk_count"] == 0
        batches, fail = 0, True
        await w.run_next(settings.tenant_id)
        tasks = (await client.get(ROOT + "/tasks")).json()
        assert any(task["error_code"] == "test_upsert_failed" for task in tasks), tasks
        doc = await document()
        assert doc["embedded_chunk_count"] == 0
        assert doc["published_version"] == 1
    finally:
        index.backend = original_backend
        backend.request = original_request
