import json
import os
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.applications import workspace_demo as demo
from agent_platform.applications.workspace_bootstrap import initialize
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope


def test_plan():
    people, groups, cases = demo.load()
    assert (len(people), len(groups), len(cases)) == (12, 5, 8)
    assert {c["task"]["mode"] for c in cases.values()} == {"single", "serial", "parallel"}


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_workspace_demo():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires migrated PostgreSQL")
    tenant = "demo-" + str(uuid4())
    scope = BusinessScope(tenant_id=tenant, business_id="customer-service", workspace_id="default")
    version = "0.169.0"
    settings = Settings(
        _env_file=None,
        tenant_id=tenant,
        codex_allowed_versions=(version,),
        codex_trusted_tenants=(tenant,),
    )
    engine = create_async_engine(url)
    ref = uuid4()
    config = {"version": version, "credential_ref": str(ref)}
    try:
        async with engine.connect() as c:
            await demo.TenantScopeService(demo.Transaction(c)).ensure_registered(
                tenant, [{"id": "customer-service", "name": "Demo", "route_prefix": "/api/v1"}]
            )
            await demo.execute(
                c,
                """INSERT INTO execution_credentials
              (id,credential_ref,tenant_id,name,credential_type,encrypted_secret,key_version,
               version,status,allowed_engines,allowed_workspaces)
              VALUES (:id,:ref,:tenant,'fixture','api_key','unused','v1',1,'active',
              '["codex"]','["default"]')""",
                id=uuid4(),
                ref=ref,
                tenant=tenant,
            )

            async def install(**kwargs):
                async with c.begin_nested():
                    return await demo.install(c, settings, scope, **kwargs)

            with pytest.raises(DomainError, match="codex_credential_invalid"):
                await install(codex={**config, "credential_ref": str(uuid4())})
            first = await install(codex=config)
            assert (first["new_employees"], first["new_teams"]) == (12, 5)
            template = await demo.one(
                c, "SELECT id FROM agents WHERE tenant_id=:t LIMIT 1", t=tenant
            )
            repeat = await install(template=template["id"])
            assert (repeat["new_employees"], repeat["new_teams"]) == (0, 0)
            async with c.begin_nested() as change:
                await demo.execute(c, "UPDATE ai_teams SET revision=2 WHERE tenant_id=:t", t=tenant)
                with pytest.raises(demo.Conflict, match="Team conflict"):
                    await install(cleanup=True)
                await change.rollback()
            async with c.begin_nested() as change:
                await demo.execute(
                    c, "UPDATE agent_profiles SET job_title='edited' WHERE tenant_id=:t", t=tenant
                )
                with pytest.raises(demo.Conflict, match="Employee conflict"):
                    await install(codex=config)
                await change.rollback()
            async with c.begin_nested() as change:
                await demo.execute(
                    c,
                    """INSERT INTO ai_team_tasks(team_id,id,created_by,content,agent_name)
                    SELECT id,:id,'tester','demo','example' FROM ai_teams
                    WHERE tenant_id=:t AND identifier='wscli-procurement'""",
                    id=uuid4(),
                    t=tenant,
                )
                with pytest.raises(demo.Conflict, match="task history"):
                    await install(cleanup=True)
                assert (
                    len(await demo.many(c, "SELECT id FROM ai_teams WHERE tenant_id=:t", t=tenant))
                    == 5
                )
                await change.rollback()
            async with c.begin_nested() as change:
                await demo.execute(
                    c,
                    """INSERT INTO runtime_conversations(id,tenant_id,agent_id,external_id)
                    VALUES (:id,:t,:aid,'demo')""",
                    id=uuid4(),
                    t=tenant,
                    aid=template["id"],
                )
                with pytest.raises(demo.Conflict, match="conversations"):
                    await install(cleanup=True)
                assert (
                    len(await demo.many(c, "SELECT id FROM ai_teams WHERE tenant_id=:t", t=tenant))
                    == 5
                )
                await change.rollback()
            result = await install(cleanup=True)
            assert (result["employees"], result["teams"]) == (12, 5)
            assert (await install(cleanup=True))["employees"] == 0
            assert not await demo.one(c, "SELECT id FROM agents WHERE tenant_id=:t", t=tenant)
            assert not await demo.one(c, "SELECT id FROM ai_teams WHERE tenant_id=:t", t=tenant)
            await demo.execute(
                c,
                """INSERT INTO agents(id,tenant_id,name,draft,business_id,workspace_id)
                VALUES (:id,:tenant,:name,'{}','customer-service','default')""",
                id=uuid4(),
                tenant=tenant,
                name=list(demo.load()[0].values())[-1]["name"],
            )
            with pytest.raises(demo.Conflict, match="Employee conflict"):
                await install(codex=config)
            assert not await demo.one(
                c,
                "SELECT id FROM agents WHERE tenant_id=:t AND created_by=:actor",
                t=tenant,
                actor=demo.ACTOR,
            )
            await c.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_run_case():
    people, groups, cases = demo.load()
    group = groups[cases["C03"]["team_id"]]
    ids = {key: uuid4() for key in people}
    team = demo.mapped_team(group, ids).model_dump(mode="json")
    ready = {"executor_eligible": True, "engine_label": "Codex CLI", "executor_block_reason": None}
    team.update(id=str(uuid4()), revision=1, created_by=demo.ACTOR, **ready)
    for m, original in zip(team["members"], group["members"], strict=True):
        m.update(name=people[original["agent_id"]]["name"], **ready)
    sent = []

    def handler(request):
        if request.method == "POST":
            sent.append(json.loads(request.content))
            return httpx.Response(202, json={"status": "queued"})
        return httpx.Response(200, json=[team] if request.url.path == "/ai-teams" else team)

    async with httpx.AsyncClient(
        base_url="https://example.test", transport=httpx.MockTransport(handler)
    ) as client:
        await demo.dispatch(client, "C03", "first", False)
        assert sent == []
        for batch in ["first", "first", "second"]:
            await demo.dispatch(client, "C03", batch, True)
        assert sent[0] == sent[1] and sent[2]["id"] != sent[0]["id"]
        assert sent[0]["assignments"][0]["agent_id"] == team["members"][1]["agent_id"]
        team.update(executor_eligible=False, executor_block_reason="no_verified_worker")
        with pytest.raises(demo.Conflict, match="no_verified_worker"):
            await demo.dispatch(client, "C03", "third", True)
        assert len(sent) == 3


def test_startup_policy(monkeypatch):
    monkeypatch.delenv("AGENT_SEED_WORKSPACE_DEMO", raising=False)
    defaults = Settings(_env_file=None, environment="development", quickstart_mode=False)
    assert defaults.workspace_demo_enabled
    production = defaults.model_copy(update={"environment": "production"})
    assert not production.workspace_demo_enabled
    assert production.model_copy(update={"quickstart_mode": True}).workspace_demo_enabled
    assert production.model_copy(update={"environment": "demo"}).workspace_demo_enabled
    monkeypatch.setenv("AGENT_SEED_WORKSPACE_DEMO", "false")
    assert not Settings(_env_file=None, environment="development").workspace_demo_enabled


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_first_boot():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires migrated PostgreSQL")
    engine = create_async_engine(url)
    tenant = "boot-" + str(uuid4())
    scope = BusinessScope(tenant_id=tenant, business_id="customer-service", workspace_id="default")
    settings = Settings(
        _env_file=None,
        tenant_id=tenant,
        seed_workspace_demo=True,
        codex_allowed_versions=("0.169.0",),
        codex_trusted_tenants=(tenant,),
        codex_credential_ref=None,
    )
    ref = uuid4()
    configured = settings.model_copy(update={"codex_credential_ref": ref})
    try:
        async with engine.connect() as c:
            await demo.TenantScopeService(demo.Transaction(c)).ensure_registered(
                tenant, [{"id": "customer-service", "name": "Demo", "route_prefix": "/"}]
            )
            assert (
                await initialize(c, settings.model_copy(update={"seed_workspace_demo": False}))
                == "disabled"
            )
            async with c.begin_nested() as change:
                await demo.execute(
                    c,
                    """INSERT INTO agents(id,tenant_id,name,draft)
                    VALUES (:id,:t,'existing','{}')""",
                    id=uuid4(),
                    t=tenant,
                )
                assert await initialize(c, settings) == "skipped"
                await demo.execute(c, "DELETE FROM agents WHERE tenant_id=:t", t=tenant)
                assert await initialize(c, settings) == "skipped"
                await change.rollback()
            async with c.begin_nested() as change:
                assert await initialize(c, configured) == "drafts"
                await change.rollback()
            await demo.execute(
                c,
                """INSERT INTO execution_credentials
                (id,credential_ref,tenant_id,name,credential_type,encrypted_secret,key_version,
                 version,status,allowed_engines,allowed_workspaces)
                VALUES (:id,:ref,:t,'fixture','api_key','unused','v1',1,'active',
                '["codex"]','["default"]')""",
                id=uuid4(),
                ref=ref,
                t=tenant,
            )
            async with c.begin_nested() as change:
                assert await initialize(c, configured) == "published"
                await change.rollback()
            assert await initialize(c, settings) == "drafts"
            assert await initialize(c, settings) == "drafts"
            groups = await demo.teams.list_teams(c, scope)
            assert len(groups) == 5
            detail = await demo.teams.team_detail(c, scope, groups[0]["id"])
            assert not detail["executor_eligible"]
            examples = []
            for g in groups:
                team = await demo.teams.team_detail(c, scope, g["id"])
                for item in demo.examples(team):
                    examples.append(item["case_id"])
                    assert all(
                        a["agent_id"] in {m["agent_id"] for m in team["members"]}
                        for a in item["assignments"]
                    )
            assert sorted(examples) == sorted(demo.load()[2])
            rows = await demo.many(
                c, "SELECT id,published_version FROM agents WHERE tenant_id=:t", t=tenant
            )
            assert len(rows) == 12 and all(row["published_version"] is None for row in rows)
            async with c.begin_nested() as change:
                await demo.install(c, settings, scope, cleanup=True)
                assert await initialize(c, configured) == "skipped"
                assert not await demo.one(c, "SELECT id FROM agents WHERE tenant_id=:t", t=tenant)
                await change.rollback()
            assert await initialize(c, configured) == "published"
            assert await initialize(c, configured) == "published"
            assert (await demo.teams.team_detail(c, scope, groups[0]["id"]))["executor_eligible"]
            assert (
                len(
                    await demo.many(
                        c,
                        "SELECT id FROM agents WHERE tenant_id=:t AND published_version=1",
                        t=tenant,
                    )
                )
                == 12
            )
            await demo.install(c, settings, scope, cleanup=True)
            await initialize(c, settings)
            assert not await demo.one(c, "SELECT id FROM agents WHERE tenant_id=:t", t=tenant)
            await c.rollback()
    finally:
        await engine.dispose()
