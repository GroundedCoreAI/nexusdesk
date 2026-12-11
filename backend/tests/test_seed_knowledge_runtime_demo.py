"""Quickstart authorization fixtures are repeatable and preserve revocation."""

import json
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
async def test_quickstart_knowledge_runtime_seed_preserves_revoke(platform):
    base, runtime, settings = platform
    engine = runtime.repository.engine
    settings.quickstart_mode = True
    await seed_default_admin(engine, settings.tenant_id)
    await seed_sample_workspace(settings)
    admin = await _member(base, "runtime-demo-admin", "admin")
    scope = {"tenant": settings.tenant_id}

    first = await seed_knowledge_runtime_demo(runtime, settings)
    assert first["AGENT_KNOWLEDGE_RUNTIME_ENABLED"] == "true"
    async with engine.connect() as conn:
        kb = await conn.scalar(
            text("SELECT kb_id FROM knowledge_acl_enrollments WHERE tenant_id=:tenant"), scope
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
                "authorization_mode": "enforce",
                "knowledge_acl_mode": "enforce",
                "assistant_profile_mode": "enforce",
                "knowledge_runtime_enabled": True,
                "authorization_readiness_id": first["AGENT_AUTHORIZATION_READINESS_ID"],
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
            assert (
                await conn.scalar(
                    text("SELECT count(*) FROM knowledge_links WHERE kb_id=:kb"), {"kb": kb}
                )
                == 2
            )
            assert (
                await conn.scalar(
                    text("""SELECT count(*) FROM knowledge_acl_bindings
                WHERE tenant_id=:tenant AND target_kind='KB' AND subject_id='admin' AND action='SEARCH'
                    AND effect='ALLOW' AND status='ACTIVE'"""),
                    scope,
                )
                == 0
            )
    finally:
        async with engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM knowledge_acl_enrollments WHERE kb_id=:kb"), {"kb": kb}
            )
