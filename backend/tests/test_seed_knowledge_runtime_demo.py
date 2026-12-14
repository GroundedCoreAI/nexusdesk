"""Quickstart authorization fixtures are repeatable and preserve revocation."""

import json
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pytest
from sqlalchemy import text
from test_authorization_phase_3_profiles import _member
from test_platform_postgres import platform as _platform

from agent_platform.applications.customer_service.main import create_app
from agent_platform.applications.seed import seed_sample_workspace
from agent_platform.applications.seed_knowledge_runtime_demo import (
    AGENT,
    seed_knowledge_runtime_demo,
)
from agent_platform.core_platform.platform_services.identity.local_admin import seed_default_admin

platform = _platform


@pytest.mark.postgres
@pytest.mark.asyncio
@pytest.mark.parametrize("upgrade", [False, True], ids=["fresh", "existing-keyword-demo"])
async def test_quickstart_knowledge_runtime_seed_preserves_revoke(platform, monkeypatch, upgrade):
    base, runtime, settings = platform
    engine = runtime.repository.engine
    settings.quickstart_mode = True
    settings.seed_workspace_demo = True
    await seed_default_admin(engine, settings.tenant_id)
    await seed_sample_workspace(settings)
    admin = await _member(base, "runtime-demo-admin", "admin")
    viewer = await _member(base, "runtime-demo-viewer", "viewer")
    scope = {"tenant": settings.tenant_id}

    with monkeypatch.context() as patch:
        if upgrade:
            patch.setattr(
                runtime.groups.business.retrieval.vector.backend,
                "available",
                AsyncMock(return_value=False),
            )
        first = await seed_knowledge_runtime_demo(runtime, settings)
    # The pilot environment states only facts that still exist: the assistant
    # and directory scopes. Enforcement keys are gone.
    assert "AGENT_KNOWLEDGE_RUNTIME_ENABLED" not in first
    assert "AGENT_AUTHORIZATION_READINESS_ID" not in first
    assert json.loads(first["AGENT_KNOWLEDGE_DIRECTORY_SCOPE"])["tenant"] == settings.tenant_id
    assert first["AGENT_SKILL_QUERY_CONTRACT_SCOPE"] == first["AGENT_ASSISTANT_PROFILE_SCOPE"]
    async with engine.connect() as conn:
        kb = await conn.scalar(
            text("""SELECT e.kb_id FROM knowledge_acl_enrollments e
                 JOIN knowledge_bases k ON k.id=e.kb_id
                 WHERE e.tenant_id=:tenant AND CAST(k.spec AS jsonb)->>'seed'='quickstart-protected-knowledge-v1'"""),
            scope,
        )
        assert isinstance(kb, UUID)
        acl = await conn.scalar(
            text(
                """SELECT id FROM knowledge_acl_bindings WHERE tenant_id=:tenant
               AND target_id=:kb AND target_kind='KB' AND action='SEARCH' AND effect='ALLOW'
               AND subject_id='admin'"""
            ),
            scope | {"kb": kb},
        )
        assert isinstance(acl, UUID)
    try:
        configured = type(settings).model_validate(
            {
                **settings.model_dump(),
                "embedded_channel_worker": False,
                "assistant_profile_scope": json.loads(first["AGENT_ASSISTANT_PROFILE_SCOPE"]),
                "knowledge_directory_scope": json.loads(first["AGENT_KNOWLEDGE_DIRECTORY_SCOPE"]),
            }
        )
        app = create_app(configured)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            profiles = await client.get("/api/v1/assistant-profiles", headers=admin)
            assert profiles.status_code == 200, profiles.text
            agent = next(item for item in profiles.json()["items"] if item["name"] == AGENT)
            conversation = await client.post(
                "/api/v1/conversations",
                headers=admin,
                json={
                    "external_id": "quickstart-seed-smoke",
                    "agent_id": agent["agent_id"],
                    "source": "business",
                    "channel": "workspace",
                },
            )
            assert conversation.status_code in {200, 201}, conversation.text
            conversation_id = conversation.json()["id"]

            async def search_demo() -> str:
                accepted = await client.post(
                    f"/api/v1/conversations/{conversation_id}/messages",
                    headers=admin,
                    json={"content": "Demo policy"},
                )
                assert accepted.status_code == 202, accepted.text
                worker = app.state.runtime.worker
                repository = app.state.runtime.repository
                row = await repository.claim(worker.owner, 30, configured.tenant_id)
                assert str(row["id"]) == accepted.json()["run"]["id"]
                await worker._execute(row)
                result = await client.get(f"/api/v1/runs/{row['id']}", headers=admin)
                assert result.json()["status"] == "completed", result.text
                return result.json()["output"]

            answer = await search_demo()
            assert "14 days" in answer and "RED-SAMPLE-5000" not in answer
            revoked = await client.delete(
                f"/api/v1/knowledge-workspace/acl/bindings/{acl}",
                headers=admin,
            )
            assert revoked.status_code == 204, revoked.text
            assert "14 days" not in await search_demo()

            assert await seed_knowledge_runtime_demo(runtime, settings) == first
            async with engine.connect() as conn:
                vector_kb = await conn.scalar(
                    text("""SELECT e.kb_id FROM knowledge_acl_enrollments e
                        JOIN knowledge_bases k ON k.id=e.kb_id
                        JOIN knowledge_vector_indexes i ON i.kb_id=e.kb_id AND i.backend='pgvector'
                        WHERE e.tenant_id=:tenant
                            AND CAST(k.spec AS jsonb)->>'seed'='quickstart-protected-knowledge-vector-v1'"""),
                    scope,
                )
            assert isinstance(vector_kb, UUID)
            for mode in ("vector", "hybrid"):
                retrieved = await client.post(
                    "/api/v1/knowledge-workspace/search",
                    headers=admin,
                    json={
                        "query": "Demo vector policy VECTOR-RESTRICTED",
                        "kb_ids": [str(vector_kb)],
                        "mode": mode,
                        "top_k": 1,
                    },
                )
                assert retrieved.status_code == 200, retrieved.text
                hits = retrieved.json()["items"]
                assert len(hits) == 1
                assert "15 days" in hits[0]["excerpt"]
                assert "VECTOR-RESTRICTED" not in retrieved.text
                assert "vector" in hits[0]["channels"] and hits[0]["rerank_score"] is not None
                ungranted = await client.post(
                    "/api/v1/knowledge-workspace/search",
                    headers=viewer,
                    json={"query": "Demo vector policy", "kb_ids": [str(vector_kb)], "mode": mode},
                )
                assert ungranted.status_code == 200 and ungranted.json()["items"] == []

        assert await seed_knowledge_runtime_demo(runtime, settings) == first
        async with engine.connect() as conn:
            assert (
                await conn.scalar(
                    text("SELECT count(*) FROM knowledge_links WHERE kb_id=:kb"), {"kb": kb}
                )
                == 2
            )
            assert (
                await conn.scalar(
                    text("""SELECT count(*) FROM knowledge_acl_bindings
                WHERE tenant_id=:tenant AND target_id=:kb AND target_kind='KB' AND subject_id='admin' AND action='SEARCH'
                    AND effect='ALLOW' AND status='ACTIVE'"""),
                    scope | {"kb": kb},
                )
                == 0
            )
    finally:
        async with engine.begin() as conn:
            # Workspace teams reference agents removed by the shared platform fixture.
            await conn.execute(text("DELETE FROM ai_teams WHERE tenant_id=:tenant"), scope)
            await conn.execute(
                text("DELETE FROM workspace_demo_installations WHERE tenant_id=:tenant"), scope
            )
            await conn.execute(
                text("DELETE FROM knowledge_vector_indexes WHERE tenant_id=:tenant"), scope
            )
            await conn.execute(
                text("DELETE FROM knowledge_chunk_vectors WHERE tenant_id=:tenant"), scope
            )
            await conn.execute(
                text("DELETE FROM knowledge_acl_enrollments WHERE tenant_id=:tenant"), scope
            )
