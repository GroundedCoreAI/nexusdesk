import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from test_authorization_phase_3_profiles import _member
from test_execution_migration import migration_database as _migration_database
from test_platform_postgres import execute_next
from test_ticket_migrations import migrate

from agent_platform.applications.customer_service.main import create_app
from agent_platform.applications.quickstart_assistants import provision_assistants
from agent_platform.business_capabilities.agent_config.service import AgentService
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

migration_database = _migration_database


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_quickstart_assistants(migration_database: str) -> None:
    await asyncio.to_thread(migrate, migration_database, "head")
    token = str(uuid4())
    settings = Settings(
        _env_file=None,
        api_token=token,
        database_url=migration_database.replace("postgresql://", "postgresql+asyncpg://"),
        quickstart_mode=True,
        embedded_worker=False,
    )
    failed = create_app(settings)
    with (
        patch.object(
            AgentService, "publish", AsyncMock(side_effect=RuntimeError("publish failed"))
        ),
        pytest.raises(RuntimeError, match="publish failed"),
    ):
        async with failed.router.lifespan_context(failed):
            pytest.fail("failed publication should abort initialization")
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        runtime = app.state.runtime
        await asyncio.gather(
            *(
                provision_assistants(runtime, settings.model_copy(update={"seed_locale": locale}))
                for locale in ("en", "zh-TW")
            )
        )
        async with runtime.repository.engine.connect() as conn:
            rows = (
                (
                    await conn.execute(
                        text("""SELECT v.config FROM agents a JOIN agent_versions v ON v.agent_id=a.id
                AND a.published_version=v.version WHERE a.tenant_id='local' AND a.workspace_id='default'""")
                    )
                )
                .scalars()
                .all()
            )
            assert len(rows) == 2
            assert {x["tool_names"][0] for x in rows} == {"ticket_lookup", "knowledge_search"}
            assert await conn.scalar(text("SELECT count(*) FROM knowledge_acl_enrollments")) == 1
            assert await conn.scalar(text("SELECT count(*) FROM gateway_profile_versions")) == 1
            assert await conn.scalar(text("SELECT count(*) FROM knowledge_acl_bindings")) == 0
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": "Bearer " + token},
        ) as client:
            admin = await _member(client, "seed-admin", "admin")
            operator = await _member(client, "seed-operator", "operator")
            viewer = await _member(client, "seed-viewer", "viewer")
            path = "/api/v1/assistant-profiles"
            assert (await client.get(path, headers=viewer)).status_code == 404
            items = (await client.get(path, headers=operator)).json()["items"]
            assert len(items) == 2
            kb = next(x["knowledge_base_ids"][0] for x in rows if x["knowledge_base_ids"])
            rule = await client.post(
                "/api/v1/knowledge-workspace/acl/bindings",
                headers=admin | {"Idempotency-Key": str(uuid4())},
                json={
                    "target_kind": "KB",
                    "target_id": kb,
                    "subject_type": "ROLE",
                    "subject_id": "operator",
                    "action": "SEARCH",
                    "effect": "ALLOW",
                },
            )
            assert rule.status_code == 201, rule.text
            grant = await client.post(
                "/api/v1/authorization/grants",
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
            for item in items:
                knowledge = "退货" in item["name"]
                request = {
                    "conversation_id": str(uuid4()),
                    "message": "春季退货" if knowledge else "查询工单 " + str(uuid4()),
                    "profile": {"agent_id": item["agent_id"], "version": 1},
                }
                run = await client.post("/api/v1/runs", headers=operator, json=request)
                assert run.status_code == 202, run.text
                result = await execute_next(runtime, settings)
                assert result["status"] == "completed", result["error_code"]
                if knowledge:
                    assert "QS-14" in result["output"], result["output"]
                    revoke = await client.delete(
                        "/api/v1/knowledge-workspace/acl/bindings/" + rule.json()["id"],
                        headers=admin,
                    )
                    assert revoke.status_code == 204
                    await provision_assistants(runtime, settings)
                    retry = await client.post("/api/v1/runs", headers=operator, json=request)
                    assert retry.status_code == 202, retry.text
                    later = await execute_next(runtime, settings)
                    assert later["status"] == "completed", later["error_code"]
                    assert "QS-14" not in later["output"]
