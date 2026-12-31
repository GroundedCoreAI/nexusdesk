"""Regression tests for App Server eligibility while workers change."""

import json
from uuid import uuid4

import pytest
import test_platform_postgres as platform_tests
from sqlalchemy import text

from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_mixed_workers_block_app_server_promotion(monkeypatch):
    def trial_settings(**kwargs):
        tenant = kwargs["tenant_id"]
        from remote_fixture import qualified

        return qualified(
            **kwargs,
            environment="development",
            codex_allowed_versions=("0.177.0",),
            codex_trusted_tenants=(tenant,),
            codex_validation_tenants=(tenant,),
        )

    monkeypatch.setattr(platform_tests, "Settings", trial_settings)
    monkeypatch.setattr(trial_settings, "model_fields", Settings.model_fields, raising=False)
    async with platform_tests._platform_session() as (client, runtime, settings):
        path = "/api/v1/agents"

        async def available():
            result = await client.get(path + "/config-schema")
            assert result.status_code == 200
            return result.json()["codex"].get("app_server", False)

        assert not await available()
        tenant = settings.tenant_id
        engine = runtime.repository.engine

        async def report(version, verified):
            async with engine.begin() as conn:
                await conn.execute(
                    text("""INSERT INTO runtime_worker_probes
                    (worker_id,tenant_id,host,status,version,checked_at,beat_at,app_server_verified)
                    VALUES (:id,:tenant,'fixture','opensandbox_verified',:version,now(),now(),:verified)"""),
                    {"id": uuid4(), "tenant": tenant, "version": version, "verified": verified},
                )

        try:
            await report("0.177.0", True)
            assert await available()
            await report("0.169.0", False)
            assert not await available()
            agent, _ = await platform_tests.create_agent(client)
            aid = agent["id"]
            # Seed a historical release from before the older worker joined.
            async with engine.begin() as conn:
                ref = uuid4()
                await conn.execute(
                    text("""INSERT INTO execution_credentials
                    (id,credential_ref,tenant_id,name,credential_type,encrypted_secret,key_version,
                    version,status,allowed_engines,allowed_workspaces)
                    VALUES (:id,:ref,:tenant,'fixture','api_key','unused','1',1,'active',
                    '["codex"]',CAST(:workspaces AS jsonb))"""),
                    {
                        "id": uuid4(),
                        "ref": ref,
                        "tenant": tenant,
                        "workspaces": json.dumps([agent["workspace_id"]]),
                    },
                )
                await conn.execute(
                    text("""INSERT INTO agent_versions(agent_id,version,config,tool_snapshot)
                  SELECT agent_id,2,config || CAST(:patch AS jsonb),tool_snapshot FROM agent_versions
                  WHERE agent_id=:aid AND version=1"""),
                    {
                        "aid": aid,
                        "patch": json.dumps(
                            {
                                "engine": {
                                    "engine_id": "codex",
                                    "protocol_id": "app_server",
                                    "adapter_version": "v1",
                                },
                                "react": None,
                                "model_profile_id": None,
                                "model_profile_version": None,
                                "codex": {
                                    "protocol": "app_server",
                                    "version": "0.177.0",
                                    "credential_ref": str(ref),
                                },
                            }
                        ),
                    },
                )
            res = await client.post(f"{path}/{aid}/rollback", json={"version": 2})
            assert res.status_code == 409, res.text
            assert res.json()["detail"] == "codex_adapter_unavailable"
            assert (await client.get(f"{path}/{aid}")).json()["published_version"] == 1
            async with engine.begin() as conn:
                await conn.execute(
                    text("""UPDATE runtime_worker_probes SET beat_at=now()-interval '46 seconds'
                  WHERE tenant_id=:tenant AND NOT app_server_verified"""),
                    {"tenant": tenant},
                )
            assert await available()
            res = await client.post(f"{path}/{aid}/rollback", json={"version": 2})
            assert res.status_code == 200, res.text

            async def option():
                response = await client.get("/api/v1/ai-teams/options")
                assert response.status_code == 200, response.text
                return next(a for a in response.json()["agents"] if a["id"] == aid)

            ready = await option()
            assert ready["engine_label"] == "Codex App Server" and ready["executor_eligible"], ready
            await report("0.169.0", False)
            blocked = await option()
            assert (
                not blocked["executor_eligible"]
                and blocked["executor_block_reason"] == "no_verified_worker"
            )
        finally:
            async with engine.begin() as conn:
                await conn.execute(
                    text("DELETE FROM execution_credentials WHERE tenant_id=:tenant"),
                    {"tenant": tenant},
                )
                await conn.execute(
                    text("DELETE FROM runtime_worker_probes WHERE tenant_id=:tenant"),
                    {"tenant": tenant},
                )
