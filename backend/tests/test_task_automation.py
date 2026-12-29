"""Plan calendars and the API → PostgreSQL → team admission boundary."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import create_async_engine
from test_authorization_phase_0 import _seed_workspace
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate, query

from agent_platform.applications.platform_runtime import automation_dispatcher as dispatcher
from agent_platform.applications.platform_runtime import task_automation as worker
from agent_platform.applications.platform_runtime import team_dispatch
from agent_platform.applications.platform_runtime.api.routes import router
from agent_platform.applications.platform_runtime.runtime_hooks import (
    BusinessRuntimePersistenceHooks,
)
from agent_platform.business_capabilities.conversation.execution import RunSubmission
from agent_platform.business_capabilities.conversation.service import ConversationService
from agent_platform.business_capabilities.task_automation.guardrails import check_resources
from agent_platform.business_capabilities.task_automation.invocations import state
from agent_platform.business_capabilities.task_automation.schemas import Plan, Schedule
from agent_platform.business_capabilities.task_automation.service import WORK_CHANNEL, next_delay
from agent_platform.core_platform.agent_runtime.notify import Listener
from agent_platform.core_platform.agent_runtime.repository import RunRepository
from agent_platform.core_platform.agent_runtime.schemas import CapacityError
from agent_platform.core_platform.agent_runtime.worker import execution_timeout
from agent_platform.core_platform.platform_services.identity.access import Principal, principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.extension_contracts import BusinessScope

migration_database = _migration_database


def test_civil_schedule():
    start = datetime(2026, 3, 8, 0, tzinfo=UTC)
    zone = "America/New_York"
    assert Schedule(kind="daily", timezone=zone, at="02:30").upcoming(start)[0] == datetime(
        2026, 3, 9, 6, 30, tzinfo=UTC
    )
    fold = Schedule(kind="weekly", weekdays=[7], timezone=zone, at="01:30")
    earliest = datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    assert fold.upcoming(datetime(2026, 11, 1, tzinfo=UTC))[0] == earliest
    assert fold.upcoming(earliest)[0].day == 8
    assert [d.month for d in Schedule(kind="monthly", day=31, at="10:00").upcoming(start)] == [
        3,
        5,
        7,
    ]
    assert Schedule(kind="once", on="2026-03-09", at="09:00", timezone="Asia/Shanghai").upcoming(
        start
    ) == [datetime(2026, 3, 9, 1, tzinfo=UTC)]
    assert Schedule(kind="manual").upcoming(start) == []


@pytest.mark.parametrize(
    "data",
    [
        {"kind": "weekly", "weekdays": [0], "at": "10:00"},
        {"kind": "daily", "at": "25:00"},
        {"kind": "once", "on": "2026-03-08", "at": "02:30", "timezone": "America/New_York"},
        {"kind": "manual", "at": "12:00"},
        {"kind": "accepted", "timezone": "Invalid/Zone"},
        {"kind": "monthly", "at": "08:00", "day": 32},
    ],
)
def test_invalid_schedule(data):
    with pytest.raises(ValidationError):
        Schedule(**data)


@pytest.mark.postgres
def test_plan_lifecycle(migration_database, monkeypatch):
    migrate(migration_database, "0126_automation_guardrails")
    asyncio.run(_exercise(migration_database, monkeypatch))
    migrate(migration_database, "0122_task_plans", "downgrade")
    migrate(migration_database, "0126_automation_guardrails")

    assert query(
        migration_database,
        """SELECT bool_and(mode='single' AND agent_id IS NULL
        AND assignments='[]'::jsonb AND session_policy='new_session') AS preserved FROM task_plans""",
    )[0]["preserved"]


def test_session_contract():
    agent = uuid4()
    base = {
        "name": "Brief",
        "instruction": "Research",
        "schedule": {"kind": "manual"},
        "agent_id": agent,
    }
    assert Plan.model_validate(base).session_policy == "new_session"
    for values in [
        {"session_policy": "unknown"},
        {"session_policy": "existing_session"},
        {"conversation_id": uuid4()},
        {"session_policy": "dedicated_session", "conversation_id": uuid4()},
        {"team_id": uuid4(), "agent_id": None, "session_policy": "dedicated_session"},
        {
            "team_id": uuid4(),
            "agent_id": None,
            "session_policy": "existing_session",
            "conversation_id": uuid4(),
        },
    ]:
        with pytest.raises(ValidationError):
            Plan.model_validate({**base, **values})


def test_target_contract():
    base = {"name": "Brief", "instruction": "Summarize", "schedule": {"kind": "manual"}}
    aid, team = uuid4(), uuid4()
    step = {"agent_id": aid, "instruction": "Research"}
    for invalid in [
        {},
        {"agent_id": aid, "team_id": team},
        {"agent_id": aid, "schedule": {"kind": "accepted"}},
        {"agent_id": aid, "timeout_minutes": 5},
        {"agent_id": aid, "mode": "parallel", "assignments": [step]},
        {"team_id": team, "mode": "serial"},
        {"team_id": team, "assignments": [step]},
        {"team_id": team, "mode": "parallel", "assignments": [step, step]},
    ]:
        with pytest.raises(ValidationError):
            Plan.model_validate({**base, **invalid})


@pytest.mark.postgres
def test_target_delivery(migration_database, monkeypatch):
    migrate(migration_database, "0126_automation_guardrails")
    asyncio.run(_exercise(migration_database, monkeypatch, targets=True))
    result = migrate(migration_database, "0122_task_plans", "downgrade", success=False)
    assert "Employee or collaborative plans require" in result.stderr


@pytest.mark.postgres
def test_session_delivery(migration_database, monkeypatch):
    migrate(migration_database, "0126_automation_guardrails")
    asyncio.run(_exercise(migration_database, monkeypatch, sessions=True))
    result = migrate(migration_database, "0123_automation_targets", "downgrade", success=False)
    assert "Bound session plans or history require" in result.stderr


def test_busy_contract():
    plan = {
        "name": "Check",
        "instruction": "Review",
        "schedule": {"kind": "manual"},
        "agent_id": uuid4(),
    }
    assert Plan.model_validate(plan).busy_policy is None
    for policy in ("queue", "skip", "coalesce", "parallel"):
        assert Plan.model_validate({**plan, "busy_policy": policy}).busy_policy == policy
    for invalid in [
        {"busy_policy": "other"},
        {"busy_policy": "parallel", "session_policy": "dedicated_session"},
        {
            "busy_policy": "parallel",
            "session_policy": "existing_session",
            "conversation_id": uuid4(),
        },
    ]:
        with pytest.raises(ValidationError):
            Plan.model_validate({**plan, **invalid})


@pytest.mark.postgres
def test_busy_delivery(migration_database, monkeypatch):
    migrate(migration_database, "0126_automation_guardrails")
    asyncio.run(_exercise(migration_database, monkeypatch, busy=True))
    result = migrate(migration_database, "0124_automation_sessions", "downgrade", success=False)
    assert "Busy policies or history require" in result.stderr


def test_guardrail_contract():
    plan = {
        "agent_id": uuid4(),
        "instruction": "check",
        "name": "Plan",
        "schedule": {"kind": "manual"},
    }
    for policy in (
        {"ends_at": "2030-01-01T01:00:00"},
        {"max_runs": 0},
        {"token_budget": False},
        {"cost_budget_cny": -1},
        {"approval_mode": "auto_approve"},
        {"run_timeout_seconds": 0},
    ):
        with pytest.raises(ValidationError):
            Plan(**plan, guardrails=policy)
    with pytest.raises(ValidationError):
        Plan(**plan, guardrails={"token_budget": 100}, busy_policy="parallel")
    assert execution_timeout({"automation_timeout_seconds": 90}, 30) == 30
    assert execution_timeout({"automation_timeout_seconds": 5}, 30) == 5
    for policy, config in [
        ({"allowed_tools": []}, {"tool_names": ["write"]}),
        ({"allowed_tools": []}, {"resource_mode": "global"}),
        ({"allowed_skill_ids": []}, {"skill_refs": [{"id": str(uuid4())}]}),
        ({"allowed_knowledge_base_ids": []}, {"knowledge_base_ids": [str(uuid4())]}),
    ]:
        with pytest.raises(DomainError):
            check_resources(policy, config)


@pytest.mark.postgres
def test_guardrail_delivery(migration_database, monkeypatch):
    migrate(migration_database, "0126_automation_guardrails")
    migrate(migration_database, "0125_automation_busy", "downgrade")
    migrate(migration_database, "0126_automation_guardrails")
    asyncio.run(_exercise(migration_database, monkeypatch, guards=True))
    result = migrate(migration_database, "0125_automation_busy", "downgrade", success=False)
    assert "Plan safeguards require" in result.stderr


async def _exercise(url, monkeypatch, *, targets=False, sessions=False, busy=False, guards=False):
    engine = create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://"))
    observer = Listener(url)
    team, agent, uid = uuid4(), uuid4(), uuid4()
    settings = SimpleNamespace(
        scheduler_batch_size=50,
        embedded_worker=True,
        scheduler_poll_seconds=30,
        task_automation_enabled=False,
        task_automation_events_enabled=True,
        task_automation_executors={str(agent): 1},
    )
    services = SimpleNamespace(agents=SimpleNamespace(engine=engine))
    app = FastAPI()
    app.include_router(router)
    app.state.runtime = SimpleNamespace(
        groups=SimpleNamespace(runtime=SimpleNamespace(settings=settings), business=services)
    )
    user = Principal(
        tenant="tenant",
        role="operator",
        actor="owner",
        auth_source="local",
        user_id=str(uid),
        resolved_permissions=frozenset({"team.task.read", "team.task.submit", "team.task.review"}),
    )
    scope = BusinessScope(
        tenant_id="tenant", business_id="customer-service", workspace_id="default"
    )
    app.dependency_overrides[principal] = lambda: user

    @app.middleware("http")
    async def bind(request, call_next):
        request.state.business_scope = scope
        return await call_next(request)

    @app.exception_handler(DomainError)
    async def domain(request, exc):
        return JSONResponse({"code": exc.code}, status_code=exc.status)

    async def ready(*args):
        return None

    async def enqueue(services, c, scope, actor, identity, person, message, **kwargs):
        assert identity.principal_id == str(uid)
        cid, rid = uuid4(), uuid4()
        await execute(
            c,
            """INSERT INTO runtime_conversations(id,tenant_id,external_id)
            VALUES (:cid,'tenant',:ext)""",
            cid=cid,
            ext=str(cid),
        )
        await execute(
            c,
            """INSERT INTO runtime_runs(id,conversation_id,tenant_id,input,config,
            status,queue_expires_at,authorization_owner_id,output)
            VALUES (:rid,:cid,'tenant','fixture','{}','completed',now(),:owner,'result')""",
            cid=cid,
            rid=rid,
            owner=str(uid),
        )
        return rid

    deliveries = []
    deliver = dispatcher.deliver_team

    async def capture(services, c, team, request):
        receipt = await deliver(services, c, team, request)
        deliveries.append((request, receipt))
        return receipt

    monkeypatch.setattr(dispatcher, "deliver_team", capture)
    monkeypatch.setattr(team_dispatch, "diagnose", ready)
    real_enqueue = team_dispatch.enqueue
    monkeypatch.setattr(team_dispatch, "enqueue", enqueue)
    try:
        async with engine.begin() as c:
            await _seed_workspace(c, **scope.model_dump())
            await execute(
                c,
                "INSERT INTO enterprise_users(id,tenant_id,name) VALUES(:uid,'tenant','Owner')",
                uid=uid,
            )
            await execute(
                c,
                "SELECT assign_builtin_role(:uid,'operator','customer-service','default')",
                uid=uid,
            )
            await execute(
                c,
                """INSERT INTO agents(id,tenant_id,name,draft,work_enabled,published_version)
                VALUES (:aid,'tenant','Test','{}',true,1)""",
                aid=agent,
            )
            await execute(
                c,
                """INSERT INTO agent_versions(agent_id,version,config)
                VALUES (:aid,1,'{"system_prompt":"Fixture","engine":{"engine_id":"codex",
                "protocol_id":"cli_exec","adapter_version":"v1"},"codex":{"version":"0.169.0"},
                "react": null}')""",
                aid=agent,
            )
            await execute(
                c,
                """INSERT INTO ai_teams(id,tenant_id,business_id,workspace_id,created_by,
                name,description,default_agent_id) VALUES (:team,'tenant','customer-service','default',
                'owner','Test','test',:aid)""",
                aid=agent,
                team=team,
            )
            await execute(
                c,
                """INSERT INTO ai_team_members(tenant_id,team_id,agent_id,role,
                responsibility,position) VALUES ('tenant',:team,:aid,'lead','brief',1)""",
                aid=agent,
                team=team,
            )

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            base = "/task-plans"
            assert (await client.get(base)).status_code == 404
            settings.task_automation_enabled = True
            body = {
                "team_id": str(team),
                "name": "Brief",
                "instruction": "Summarize",
                "schedule": {"kind": "daily", "at": "09:00"},
            }
            assert (
                len(
                    (await client.post(base + "/preview", json=body["schedule"])).json()["upcoming"]
                )
                == 3
            )

            async def activate(payload):
                res = await client.post(base, json=payload)
                assert res.status_code == 201, res.text
                path = base + "/" + res.json()["id"]
                res = await client.post(path + "/state", json={"revision": 1, "action": "enable"})
                assert res.status_code == 200, res.text
                return path, res.json()

            if targets or sessions or busy or guards:
                direct = {
                    "agent_id": str(agent),
                    "name": "Brief",
                    "instruction": "Summarize",
                    "schedule": {"kind": "manual"},
                }
                assert (await client.post(base, json=direct)).status_code == 403
                user = replace(
                    user,
                    resolved_permissions=user.permissions | {"runtime.run", "conversation.write"},
                )
                assert (
                    await client.post(base, json={**direct, "session_policy": "dedicated_session"})
                ).status_code == 403
                user = replace(user, resolved_permissions=user.permissions | {"conversation.read"})
                if guards:
                    assert (
                        await client.post(
                            base, json={**direct, "guardrails": {"approval_mode": "each_run"}}
                        )
                    ).status_code == 403
                    user = replace(
                        user,
                        resolved_permissions=user.permissions
                        | {"approval.process", "runtime.read"},
                    )
                    guarded_path, _ = await activate(
                        {**direct, "guardrails": {"approval_mode": "each_run"}}
                    )
                    occurrence = (
                        await client.post(
                            guarded_path + "/runs", json={"request_id": str(uuid4()), "revision": 2}
                        )
                    ).json()
                    assert (await client.get(base + "/approvals")).json()[0]["id"] == occurrence[
                        "id"
                    ]
                    owner = user
                    user = replace(user, user_id=str(uuid4()))
                    assert (await client.get(base + "/approvals")).json() == []
                    assert (
                        await client.post(
                            guarded_path + "/runs/" + occurrence["id"] + "/approval",
                            json={"revision": 2, "decision": "approve"},
                        )
                    ).status_code == 404
                    user = owner
                    assert (
                        await client.post(
                            guarded_path + "/state", json={"revision": 2, "action": "archive"}
                        )
                    ).status_code == 200
                if targets:
                    user = replace(user, resolved_permissions=user.permissions | {"runtime.read"})
                await _targets(
                    client,
                    activate,
                    engine,
                    settings,
                    services,
                    body,
                    monkeypatch,
                    real_enqueue,
                    sessions=sessions,
                    busy=busy,
                    guards=guards,
                )
                return
            denied = await client.post(base, json=body)
            disabled_path = base + "/" + denied.json()["id"] + "/state"
            settings.task_automation_executors = {}
            assert (
                await client.post(disabled_path, json={"revision": 1, "action": "enable"})
            ).status_code == 403
            settings.task_automation_executors = {str(agent): 1}
            settings.task_automation_events_enabled = False
            event_draft = await client.post(base, json={**body, "schedule": {"kind": "accepted"}})
            assert (
                await client.post(
                    base + "/" + event_draft.json()["id"] + "/state",
                    json={"revision": 1, "action": "enable"},
                )
            ).status_code == 403
            settings.task_automation_events_enabled = True
            path, plan = await activate(body)
            assert (await client.get(base + "/monitor")).status_code == 403
            assert (await client.get(base + "/approvals")).status_code == 403
            original = user
            user = replace(user, resolved_permissions=frozenset({"audit.read"}))
            snapshot = (await client.get(base + "/monitor")).json()
            assert (
                snapshot["enabled"] == 1
                and len(snapshot["executors"]) == 1
                and snapshot["embedded"]
            )
            assert snapshot["events"] and set(snapshot["events"][0]) == {
                "id",
                "action",
                "created_at",
            }
            assert "instruction" not in snapshot
            home_scope = scope
            scope = scope.model_copy(update={"workspace_id": "other"})
            isolated = (await client.get(base + "/monitor")).json()
            assert isolated["enabled"] == 0 and not isolated["events"] and not isolated["executors"]
            scope = home_scope
            settings.embedded_worker = False
            assert not (await client.get(base + "/monitor")).json()["embedded"]
            settings.embedded_worker = True
            user = original
            filtered = base + "?q=Rie&state=enabled&size=1"
            assert [p["id"] for p in (await client.get(filtered)).json()] == [plan["id"]]
            assert (await client.get(filtered + "&offset=1")).json() == []
            assert (await client.get(base + "?q=%25")).json() == []
            assert (await client.get(base + "?state=unknown")).status_code == 422
            assert {"interval_minutes", "cron"}.isdisjoint(plan["schedule"])
            cmd = {"revision": 2, "request_id": str(uuid4())}
            a, b = await asyncio.gather(*(client.post(path + "/runs", json=cmd) for _ in range(2)))
            assert a.status_code == b.status_code == 202 and a.json()["id"] == b.json()["id"]
            assert (await client.get(path)).json()["next_due_at"] == plan["next_due_at"]
            metrics = (await client.get(base + "/metrics")).json()
            assert metrics["pending"] == metrics["enabled"] == metrics["triggered_today"] == 1
            original = user
            user = Principal(
                tenant="tenant",
                role="operator",
                actor="owner",
                auth_source="local",
                user_id=str(uuid4()),
                resolved_permissions=original.permissions,
            )
            assert (await client.get(path + "/runs")).status_code == 404
            assert (await client.get(path + "/runs/" + a.json()["id"])).status_code == 404
            assert (await client.get(filtered)).json() == []
            assert (await client.get(base)).json() == []
            assert (await client.get(base + "/metrics")).json()["pending"] == 0
            user = original
            settings.task_automation_enabled = False
            await worker.poll(services, settings)
            settings.task_automation_enabled = True
            assert (await client.get(path + "/runs")).json()[0]["status"] == "pending"
            scope = scope.model_copy(update={"workspace_id": "other"})
            assert (await client.get(path)).status_code == 404
            scope = scope.model_copy(update={"workspace_id": "default"})
            # A locked team cannot monopolize the scheduler or lose its pending run.
            async with engine.begin() as lock:
                await execute(lock, "SELECT id FROM ai_teams WHERE id=:tid FOR UPDATE", tid=team)
                await asyncio.wait_for(worker.poll(services, settings), 3)
                assert (await client.get(path + "/runs")).json()[0]["status"] == "pending"
            await worker.poll(services, settings)
            history = (await client.get(path + "/runs")).json()
            assert len(history) == 1 and history[0]["status"] == "admitted", history
            assert history[0]["invocation_status"] == "completed" and "output" not in history[0]
            detail = (await client.get(path + "/runs/" + history[0]["id"])).json()
            assert detail["output"] == "result"
            async with engine.begin() as c:
                await execute(c, "UPDATE task_plans SET next_due_at=now()-interval '1 minute'")
            await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))
            history = (await client.get(path + "/runs")).json()
            assert len(history) == 2 and history[0]["source"] == "schedule"
            assert history[0]["status"] == "admitted", history

            event, _ = await activate({**body, "schedule": {"kind": "accepted"}})
            task = str(uuid4())
            team_path = "/ai-teams/" + str(team) + "/tasks"
            assert (
                await client.post(team_path, json={"id": task, "content": "manual"})
            ).status_code == 202
            hints = asyncio.Queue()
            await observer.on(WORK_CHANNEL, hints.put_nowait)
            for source in (task, history[0]["task_id"]):
                control = team_path + "/" + source + "/control"
                for action in ("approve", "accept"):
                    decision = {"id": str(uuid4()), "action": action}
                    res = await client.post(control, json=decision)
                    assert res.status_code == 200, res.text
                    if action == "approve" and source == task:
                        assert (await client.get(event + "/runs")).json() == []
                assert (await client.post(control, json=decision)).status_code == 200
            await worker.poll(services, settings)
            assert await asyncio.wait_for(hints.get(), 3) == ""
            async with engine.begin() as c:
                await execute(c, "SELECT pg_notify(:channel,'barrier')", channel=WORK_CHANNEL)
            assert await asyncio.wait_for(hints.get(), 3) == "barrier"
            await observer.off(WORK_CHANNEL, hints.put_nowait)
            events = (await client.get(event + "/runs")).json()
            assert len(events) == 1 and events[0]["status"] == "admitted", events
            async with engine.begin() as c:
                row = await one(
                    c, "SELECT content FROM ai_team_tasks WHERE id=:tid", tid=events[0]["task_id"]
                )
                assert row["content"].endswith("result")
            assert [request.source for request, _ in deliveries] == [
                "manual",
                "schedule",
                "accepted",
            ]
            assert len({receipt.conversation_id for _, receipt in deliveries}) == 3
            for (request, receipt), record in zip(
                deliveries, [history[1], history[0], events[0]], strict=True
            ):
                assert request.occurrence_id == receipt.task_id
                assert str(receipt.task_id) == record["task_id"]
                assert request.identity.principal_id == str(uid)
                assert request.scope == scope

            assert (
                await client.post(path + "/runs", json={**cmd, "request_id": str(uuid4())})
            ).status_code == 202
            assert (
                await client.post(path + "/state", json={"revision": 2, "action": "pause"})
            ).status_code == 200
            assert (await client.put(path, json={"revision": 2, "plan": body})).status_code == 409
            for revision, action in [(3, "enable"), (4, "pause")]:
                assert (
                    await client.post(
                        path + "/state", json={"revision": revision, "action": action}
                    )
                ).status_code == 200
            updated = await client.put(
                path, json={"revision": 5, "plan": {**body, "name": "Revised"}}
            )
            assert updated.json()["state"] == "draft" and updated.json()["revision"] == 6
            assert (
                await client.post(path + "/state", json={"revision": 6, "action": "archive"})
            ).status_code == 200
            assert (await client.get(path + "/runs")).json()[0]["status"] == "cancelled"

            # Roll back partial work on a transient admission failure and retry the same occurrence.
            path, _ = await activate(body)
            req = await client.post(path + "/runs", json=cmd)

            submit = team_dispatch.submit

            async def incomplete(*args, **kwargs):
                task = await submit(*args, **kwargs)
                return {**task, "conversation_id": None}

            monkeypatch.setattr(team_dispatch, "submit", incomplete)
            await worker.poll(services, settings)
            item = (await client.get(path + "/runs")).json()[0]
            assert item["status"] == "pending" and item["reason"] == "admission_error"
            async with engine.begin() as c:
                assert not await one(c, "SELECT 1 FROM ai_team_tasks WHERE id=:id", id=item["id"])
                assert (await one(c, "SELECT count(*) AS n FROM runtime_runs"))["n"] == 4
                await execute(
                    c, "UPDATE task_plan_runs SET retry_at=now() WHERE id=:id", id=item["id"]
                )
            monkeypatch.setattr(team_dispatch, "submit", submit)

            async def capacity_exhausted(*args, **kwargs):
                await enqueue(*args, **kwargs)
                raise CapacityError()

            monkeypatch.setattr(team_dispatch, "enqueue", capacity_exhausted)
            await worker.poll(services, settings)
            item = (await client.get(path + "/runs")).json()[0]
            assert item["status"] == "pending" and item["reason"] == "capacity"
            async with engine.begin() as c:
                assert (await one(c, "SELECT count(*) AS n FROM runtime_runs"))["n"] == 4
                await execute(
                    c, "UPDATE task_plan_runs SET retry_at=now() WHERE id=:id", id=item["id"]
                )
            monkeypatch.setattr(team_dispatch, "enqueue", enqueue)
            await worker.poll(services, settings)
            item = (await client.get(path + "/runs")).json()[0]
            assert item["task_id"] == req.json()["id"] and item["attempts"] == 3

            async with engine.begin() as c:
                await execute(
                    c,
                    """UPDATE runtime_runs SET status='running'
                    WHERE id=(SELECT run_id FROM ai_team_tasks WHERE id=:tid)""",
                    tid=item["task_id"],
                )
            await client.post(path + "/runs", json={**cmd, "request_id": str(uuid4())})
            await worker.poll(services, settings)
            assert (await client.get(path + "/runs")).json()[0]["reason"] == "overlap"

            path, _ = await activate(
                {**body, "schedule": {"kind": "once", "on": "2099-01-01", "at": "09:00"}}
            )
            async with engine.begin() as c:
                await execute(
                    c,
                    "UPDATE task_plans SET next_due_at=now()-interval '2 hours' WHERE schedule->>'kind'='once'",
                )
            await worker.poll(services, settings)
            assert (await client.get(path)).json()["state"] == "finished"
            assert (await client.get(path + "/runs")).json()[0]["reason"] == "expired"

            await _recurrence(client, engine, body, activate, services, settings)
            path, plan = await activate(body)
            async with engine.begin() as c:
                await execute(
                    c,
                    """INSERT INTO task_plan_runs
                    (id,plan_id,revision,source,dedupe_key,scheduled_at,status,task_id,decided_at)
                    SELECT gen_random_uuid(),:pid,2,'manual',n::text,now(),'admitted',gen_random_uuid(),now()
                    FROM generate_series(1,20) n""",
                    pid=plan["id"],
                )
            await client.post(path + "/runs", json=cmd)
            await worker.poll(services, settings)
            assert (await client.get(path + "/runs")).json()[0]["reason"] == "daily_limit"

            for reason in ("ai_team_executor_changed", "task_plan_permission_revoked"):
                path, _ = await activate(body)
                await client.post(path + "/runs", json=cmd)
                if reason == "ai_team_executor_changed":
                    async with engine.begin() as c:
                        await execute(c, "UPDATE ai_teams SET revision=revision+1")
                else:
                    async with engine.begin() as c:
                        await execute(
                            c, "UPDATE enterprise_users SET enabled=false WHERE id=:uid", uid=uid
                        )
                await worker.poll(services, settings)
                item = (await client.get(path + "/runs")).json()[0]
                assert item["status"] == "blocked" and item["reason"] == reason, item
                assert (await client.get(path)).json()["state"] == "paused"
    finally:
        await observer.close()
        await engine.dispose()


async def _recurrence(client, engine, body, activate, services, settings):
    base = "/task-plans"
    before = (await client.get(base)).json()
    for invalid in (
        {"kind": "interval", "interval_minutes": 0},
        {"kind": "cron", "cron": "0 0 31 2 *"},
    ):
        assert (await client.post(base + "/preview", json=invalid)).status_code == 422
        assert (await client.post(base, json={**body, "schedule": invalid})).status_code == 422
    assert (await client.get(base)).json() == before
    for schedule in (
        {"kind": "interval", "interval_minutes": 10},
        {"kind": "cron", "cron": "0 9 * * MON-FRI", "timezone": "Asia/Shanghai"},
    ):
        preview = (await client.post(base + "/preview", json=schedule)).json()["upcoming"]
        assert len(preview) == 3
        path, plan = await activate({**body, "schedule": schedule})
        first = datetime.fromisoformat(plan["next_due_at"])
        if schedule["kind"] == "interval":
            assert first - datetime.fromisoformat(plan["updated_at"]) >= timedelta(minutes=10)
        else:
            assert first.hour == 1 and first.weekday() < 5
        async with engine.begin() as c:
            row = await one(
                c,
                """UPDATE task_plans SET next_due_at=now()-interval '21 minutes'
                        WHERE id=:id RETURNING next_due_at""",
                id=plan["id"],
            )
        await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))
        runs = (await client.get(path + "/runs")).json()
        assert len(runs) == 1 and runs[0]["status"] == "admitted"
        assert datetime.fromisoformat(runs[0]["scheduled_at"]) == row["next_due_at"]
        cursor = datetime.fromisoformat((await client.get(path)).json()["next_due_at"])
        if schedule["kind"] == "interval":
            assert cursor == row["next_due_at"] + timedelta(minutes=30)
        else:
            assert cursor.hour == 1 and cursor.minute == 0 and cursor.weekday() < 5
        assert (
            await client.post(path + "/runs", json={"revision": 2, "request_id": str(uuid4())})
        ).status_code == 202
        assert datetime.fromisoformat((await client.get(path)).json()["next_due_at"]) == cursor
        paused = (
            await client.post(path + "/state", json={"revision": 2, "action": "pause"})
        ).json()
        assert paused["next_due_at"] is None
        resumed = (
            await client.post(path + "/state", json={"revision": 3, "action": "enable"})
        ).json()
        assert resumed["next_due_at"]
        if schedule["kind"] == "interval":
            assert datetime.fromisoformat(resumed["next_due_at"]) > cursor
        assert (
            await client.post(path + "/state", json={"revision": 4, "action": "archive"})
        ).status_code == 200


async def _targets(
    client,
    activate,
    engine,
    settings,
    services,
    body,
    monkeypatch,
    real_enqueue,
    *,
    sessions,
    busy,
    guards,
):
    employee = uuid4()
    members = [uuid4(), uuid4()]
    team = body["team_id"]
    async with engine.begin() as c:
        for aid in [employee, *members]:
            await execute(
                c,
                """INSERT INTO agents(id,tenant_id,name,draft,work_enabled,published_version)
                VALUES (:aid,'tenant',:name,'{}',true,1)""",
                aid=aid,
                name=str(aid),
            )
            await execute(
                c,
                """INSERT INTO agent_versions(agent_id,version,config)
                SELECT :aid,1,CASE WHEN :direct THEN '{"system_prompt":"Brief"}'::jsonb ELSE config END
                FROM agent_versions WHERE agent_id=(SELECT default_agent_id FROM ai_teams WHERE id=:team)""",
                team=team,
                aid=aid,
                direct=aid == employee,
            )
        for position, aid in enumerate(members, 2):
            await execute(
                c,
                """INSERT INTO ai_team_members(tenant_id,team_id,agent_id,role,responsibility,position)
                VALUES ('tenant',:team,:aid,'analyst','research',:position)""",
                team=team,
                aid=aid,
                position=position,
            )
    settings.task_automation_executors[str(employee)] = 1
    direct = {
        "agent_id": str(employee),
        "name": "Brief",
        "instruction": "Summarize",
        "schedule": {"kind": "manual"},
    }
    path, plan = await activate(direct)
    assert plan["team_id"] is None and plan["agent_id"] == str(employee)
    assert (await client.put(path, json={"revision": 2, "plan": body})).status_code == 409

    async def snapshot(tenant, aid, c, **kwargs):
        assert (
            aid == employee and kwargs["resource_identity"].required_action == "conversation.write"
        )
        return {"id": str(aid), "version": 1, "config": {"system_prompt": "Brief"}}

    settings.queue_capacity = settings.tenant_capacity = 100
    settings.queue_timeout_seconds = 120
    services.agents.snapshot = snapshot
    services.conversations = ConversationService(engine)
    services.submission = RunSubmission(
        RunRepository(engine, BusinessRuntimePersistenceHooks()), settings, {}
    )

    async def trigger(path, revision=2):
        cmd = {"request_id": str(uuid4()), "revision": revision}
        for _ in range(2):
            assert (await client.post(path + "/runs", json=cmd)).status_code == 202
        await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))
        return (await client.get(path + "/runs")).json()[0]

    with monkeypatch.context() as live:
        live.setattr(team_dispatch, "enqueue", real_enqueue)
        item = await trigger(path)
        assert item["status"] == "admitted" and item["task_id"] is None, item
        assert item["execution_status"] == "queued" and item["run_id"] == item["direct_run_id"]
        async with engine.begin() as c:
            row = await one(
                c,
                """SELECT c.channel,r.config->'lineage'->>'entry_point' AS entry
                FROM runtime_runs r JOIN runtime_conversations c ON c.id=r.conversation_id
                WHERE r.id=:rid AND c.id=:cid AND c.agent_id=:aid""",
                rid=item["run_id"],
                cid=item["conversation_id"],
                aid=employee,
            )
            assert row == {"channel": "workspace", "entry": "workspace_employee"}
            assert not await one(c, "SELECT 1 FROM ai_team_tasks")
        assert (await trigger(path))["reason"] == "overlap"
        assert len((await client.get(path + "/runs")).json()) == 2
        scheduled, timed = await activate(
            {**direct, "schedule": {"kind": "interval", "interval_minutes": 30}}
        )
        async with engine.begin() as c:
            await execute(
                c,
                "UPDATE task_plans SET next_due_at=now()-interval '1 minute' WHERE id=:id",
                id=timed["id"],
            )
        await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))
        scheduled_runs = (await client.get(scheduled + "/runs")).json()
        assert len(scheduled_runs) == 1
        assert (
            scheduled_runs[0]["source"] == "schedule"
            and scheduled_runs[0]["execution_status"] == "queued"
        )
        assert scheduled_runs[0]["conversation_id"] != item["conversation_id"]
        assert item["invocation_status"] == "queued" and "output" not in item
        assert (await client.get(scheduled + "/runs/" + item["id"])).status_code == 404
        if guards:
            await _guardrails(client, activate, engine, settings, services, direct, trigger)
            return
        if busy:
            await _busy_policies(
                client, activate, engine, settings, services, direct, item, trigger
            )
            return
        if sessions:
            await _sessions(
                client, activate, engine, settings, services, direct, item, trigger, monkeypatch
            )
            return
        await _invocation_controls(client, engine, path, item)
        settings.task_automation_executors.pop(str(employee))
        assert (await trigger(path))["reason"] == "task_plan_executor_denied"

    steps = [{"agent_id": str(aid), "instruction": "Research"} for aid in members]
    collaborative = {**body, "schedule": {"kind": "manual"}, "assignments": steps, "mode": "serial"}
    foreign = {
        **collaborative,
        "assignments": [{"agent_id": str(employee), "instruction": "Research"}],
    }
    assert (await client.post("/task-plans", json=foreign)).status_code == 409
    draft = (await client.post("/task-plans", json=collaborative)).json()
    assert (
        await client.post(
            "/task-plans/" + draft["id"] + "/state", json={"revision": 1, "action": "enable"}
        )
    ).status_code == 403
    settings.task_automation_executors.update({str(aid): 1 for aid in members})
    changed_path, _ = await activate(collaborative)
    async with engine.begin() as c:
        await execute(
            c,
            """INSERT INTO agent_versions(agent_id,version,config)
            SELECT agent_id,2,config FROM agent_versions WHERE agent_id=:aid""",
            aid=members[0],
        )
        await execute(c, "UPDATE agents SET published_version=2 WHERE id=:aid", aid=members[0])
    settings.task_automation_executors[str(members[0])] = 2
    assert (await trigger(changed_path))["reason"] == "ai_team_executor_changed"
    for mode in ("serial", "parallel"):
        path, plan = await activate({**collaborative, "mode": mode})
        item = await trigger(path)
        assert item["task_id"] == item["id"] and item["run_id"] is None, item
        assert item["invocation_status"] == "running" and item["steps_total"] == 3
        assert item["steps_completed"] == (1 if mode == "serial" else 2)
        key = {"team_id": team, "id": item["id"], "created_by": "owner"}
        async with engine.begin() as c:
            task = await one(c, "SELECT plan FROM ai_team_tasks WHERE id=:id", id=item["id"])
            assert sum(bool(step.get("run_id")) for step in task["plan"]["steps"]) == (
                1 if mode == "serial" else 2
            )
        if mode == "serial":
            await team_dispatch.advance(services, key)
        await team_dispatch.advance(services, key)
        final = (await client.get(path + "/runs")).json()[0]
        assert final["execution_status"] == "completed" and final["conversation_id"], final
        detail = (await client.get(path + "/runs/" + item["id"])).json()
        assert detail["invocation_status"] == "completed" and detail["output"] == "result"
        assert detail["steps_completed"] == 3 and all(
            "output" not in step for step in detail["steps"]
        )
    item = await trigger(path)
    settings.task_automation_executors.pop(str(members[0]))
    await team_dispatch.advance(
        services, {"team_id": team, "id": item["id"], "created_by": "owner"}
    )
    async with engine.begin() as c:
        task = await one(c, "SELECT plan FROM ai_team_tasks WHERE id=:id", id=item["id"])
        assert task["plan"]["failure"] == "task_plan_executor_denied"
    failed = (await client.get(path + "/runs/" + item["id"])).json()
    assert (
        failed["invocation_status"] == "failed"
        and failed["error_code"] == "task_plan_executor_denied"
    )
    assert (await trigger(path))["reason"] == "task_plan_executor_denied"


async def _sessions(
    client, activate, engine, settings, services, direct, first, trigger, monkeypatch
):
    async def finish(rid):
        async with engine.begin() as c:
            await execute(
                c,
                "UPDATE runtime_runs SET status='completed',finished_at=now() WHERE id=:id",
                id=rid,
            )

    async def retry(path, item):
        async with engine.begin() as c:
            await execute(c, "UPDATE task_plan_runs SET retry_at=now() WHERE id=:id", id=item["id"])
        await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))
        result = (await client.get(path + "/runs")).json()[0]
        assert result["id"] == item["id"] and result["status"] == "admitted", result
        return result

    cid = first["conversation_id"]
    bound = {**direct, "session_policy": "existing_session", "conversation_id": cid}
    async with engine.begin() as c:
        lead = await one(c, "SELECT default_agent_id FROM ai_teams LIMIT 1")
    for invalid in [{"conversation_id": str(uuid4())}, {"agent_id": str(lead["default_agent_id"])}]:
        assert (await client.post("/task-plans", json={**bound, **invalid})).status_code == 404
    async with engine.begin() as c:
        row = await one(
            c, "SELECT authorization_owner_id FROM runtime_conversations WHERE id=:id", id=cid
        )
        await execute(
            c,
            "UPDATE runtime_conversations SET authorization_owner_id='other' WHERE id=:id",
            id=cid,
        )
    assert (await client.post("/task-plans", json=bound)).status_code == 404
    async with engine.begin() as c:
        await execute(
            c,
            "UPDATE runtime_conversations SET authorization_owner_id=:owner WHERE id=:id",
            id=cid,
            owner=row["authorization_owner_id"],
        )

    path, _ = await activate(bound)
    busy = await trigger(path)
    assert busy["status"] == "pending" and busy["reason"] == "session_busy", busy
    await finish(first["run_id"])
    async with engine.begin() as c:
        await execute(
            c,
            """UPDATE runtime_conversations SET history='[{"role":"user","content":"Earlier turn"}]'
                           WHERE id=:id""",
            id=cid,
        )
    resumed = await retry(path, busy)
    async with engine.connect() as c:
        previous = await one(
            c,
            """SELECT history->0->>'content' AS original
                              FROM runtime_conversations WHERE id=:id""",
            id=cid,
        )
        assert previous["original"] == "Earlier turn"
    assert resumed["conversation_id"] == cid and resumed["run_id"] != first["run_id"]
    assert resumed["session_policy"] == "existing_session"
    await finish(resumed["run_id"])
    async with engine.begin() as c:
        await execute(
            c, "UPDATE runtime_runs SET output='restricted' WHERE id=:id", id=resumed["run_id"]
        )
    assert (await client.get(path + "/runs/" + resumed["id"])).json()["output"] is None
    async with engine.begin() as c:
        await execute(c, "UPDATE runtime_conversations SET mode='closed' WHERE id=:id", id=cid)
    blocked = await trigger(path)
    assert (
        blocked["status"] == "blocked" and blocked["reason"] == "task_plan_session_unavailable"
    ), blocked
    assert (await client.get(path)).json()["state"] == "paused"

    dedicated = {**direct, "session_policy": "dedicated_session"}
    path, plan = await activate(dedicated)
    assert plan["conversation_id"] is None
    deliver = dispatcher.deliver_employee

    async def interrupt(*args, **kwargs):
        await deliver(*args, **kwargs)
        raise CapacityError()

    async def counts():
        async with engine.connect() as c:
            return await one(
                c,
                """SELECT (SELECT count(*) FROM runtime_conversations) AS conversations,
                (SELECT count(*) FROM runtime_runs) AS runs""",
            )

    before = await counts()
    with monkeypatch.context() as failure:
        failure.setattr(dispatcher, "deliver_employee", interrupt)
        pending = await trigger(path)
    assert pending["reason"] == "capacity" and await counts() == before
    assert (await client.get(path)).json()["conversation_id"] is None
    delivered = await retry(path, pending)
    reserved = delivered["conversation_id"]
    assert (
        reserved
        and reserved != cid
        and (await client.get(path)).json()["conversation_id"] == reserved
    )
    assert (
        await client.post("/task-plans", json={**bound, "conversation_id": reserved})
    ).status_code == 404
    await finish(delivered["run_id"])
    edited = await client.put(path, json={"revision": 2, "plan": {**dedicated, "name": "Revised"}})
    assert edited.json()["conversation_id"] == reserved
    assert (
        await client.post(path + "/state", json={"revision": 3, "action": "enable"})
    ).status_code == 200
    second = await trigger(path, 4)
    assert second["conversation_id"] == reserved and second["run_id"] != delivered["run_id"], second
    await finish(second["run_id"])
    assert (await counts())["conversations"] == before["conversations"] + 1
    reset = await client.put(path, json={"revision": 4, "plan": direct})
    assert reset.json()["conversation_id"] is None
    history = (await client.get(path + "/runs")).json()
    assert len(history) == 2 and all(
        item["session_policy"] == "dedicated_session" for item in history
    )


async def _busy_policies(client, activate, engine, settings, services, direct, first, trigger):
    async def enqueue(path, cmd=None):
        result = await client.post(
            path + "/runs", json=cmd or {"request_id": str(uuid4()), "revision": 2}
        )
        assert result.status_code == 202, result.text
        return result.json()

    async def scan():
        await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))

    async def history(path):
        return {row["id"]: row for row in (await client.get(path + "/runs")).json()}

    async def release(run_id, head):
        async with engine.begin() as c:
            await execute(
                c,
                "UPDATE runtime_runs SET status='completed',finished_at=now() WHERE id=:id",
                id=run_id,
            )
            await execute(c, "UPDATE task_plan_runs SET retry_at=now() WHERE id=:id", id=head)
        await scan()

    bound = {
        **direct,
        "session_policy": "existing_session",
        "conversation_id": first["conversation_id"],
    }
    skip, _ = await activate({**bound, "busy_policy": "skip"})
    skipped = await trigger(skip)
    assert skipped["status"] == "skipped" and skipped["reason"] == "session_busy"
    queue, _ = await activate({**bound, "busy_policy": "queue"})
    a, b = await enqueue(queue), await enqueue(queue)
    await scan()
    rows = await history(queue)
    assert rows[a["id"]]["reason"] == "waiting_session" and rows[b["id"]]["reason"] is None
    assert rows[a["id"]]["attempts"] == 0
    assert all(row["invocation_status"] == "waiting" for row in rows.values())
    async with engine.begin() as c:
        assert 1 < await next_delay(c, 30) <= 15
        # Both items arrived on time but have waited behind a long turn.
        await execute(
            c,
            """UPDATE task_plan_runs SET created_at=created_at-interval '1 hour',
            scheduled_at=scheduled_at-interval '1 hour' WHERE plan_id=:pid""",
            pid=a["plan_id"],
        )
    metrics = (await client.get("/task-plans/metrics")).json()
    assert metrics["waiting"] == 2 and metrics["oldest_ready_at"] is None, metrics
    await release(first["run_id"], a["id"])
    rows = await history(queue)
    assert rows[a["id"]]["status"] == "admitted" and rows[b["id"]]["reason"] == "waiting_overlap", (
        rows
    )
    await release(rows[a["id"]]["run_id"], b["id"])
    rows = await history(queue)
    assert (
        rows[b["id"]]["status"] == "admitted"
        and rows[b["id"]]["conversation_id"] == first["conversation_id"]
    )
    await enqueue(queue)
    await enqueue(queue)
    await scan()
    assert (
        await client.post(queue + "/state", json={"revision": 2, "action": "pause"})
    ).status_code == 200
    assert sum(r["status"] == "cancelled" for r in (await history(queue)).values()) == 2

    merge, _ = await activate({**direct, "busy_policy": "coalesce"})
    running = await trigger(merge)
    cmd = {"revision": 2, "request_id": str(uuid4())}
    old = await enqueue(merge, cmd)
    await scan()
    latest = await enqueue(merge)
    replay = await enqueue(merge, cmd)
    assert replay["id"] == old["id"] and replay["coalesced_into_id"] == latest["id"]
    assert replay["status"] == "skipped" and replay["reason"] == "coalesced"
    await scan()
    rows = await history(merge)
    assert len(rows) == 3 and rows[latest["id"]]["reason"] == "waiting_overlap"
    await release(running["run_id"], latest["id"])
    rows = await history(merge)
    assert rows[latest["id"]]["status"] == "admitted"
    assert (await client.get("/task-plans/metrics")).json()["coalesced_today"] == 1

    parallel, _ = await activate({**direct, "busy_policy": "parallel"})
    await enqueue(parallel)
    await enqueue(parallel)
    await scan()
    rows = await history(parallel)
    assert len(rows) == 2 and all(r["execution_status"] == "queued" for r in rows.values())
    assert len({r["conversation_id"] for r in rows.values()}) == 2
    assert all(r["busy_policy"] == "parallel" for r in rows.values())

    # A one-off clock slot merged into a later manual request still finishes the plan.
    once, plan = await activate(
        {
            **direct,
            "busy_policy": "coalesce",
            "schedule": {"kind": "once", "on": "2099-01-01", "at": "09:00"},
        }
    )
    active = await trigger(once)
    async with engine.begin() as c:
        await execute(
            c,
            "UPDATE task_plans SET next_due_at=now()-interval '1 minute' WHERE id=:id",
            id=plan["id"],
        )
    await scan()
    latest = await enqueue(once)
    await release(active["run_id"], latest["id"])
    rows = await history(once)
    slot = next(r for r in rows.values() if r["source"] == "schedule")
    assert slot["coalesced_into_id"] == latest["id"]
    assert rows[latest["id"]]["status"] == "admitted"
    assert (await client.get(once)).json()["state"] == "finished"

    # A full replacement resets the default without rewriting prior decisions.
    updated = await client.put(parallel, json={"revision": 2, "plan": direct})
    assert updated.json()["busy_policy"] is None
    assert all(r["busy_policy"] == "parallel" for r in (await history(parallel)).values())


def test_invocation_precedence():
    row = {
        "status": "admitted",
        "stop_reason": None,
        "team_failure": None,
        "team_pending": False,
        "delivered": False,
    }
    assert state(row, [], None)[0] == "unavailable"
    assert (
        state(
            {"status": "pending", "reason": "capacity", "behind_head": False, "attempts": 1},
            [],
            None,
        )[0]
        == "retrying"
    )
    for status, code, cancel, expected in [
        ("failed", "queue_timeout", False, "timed_out"),
        ("failed", "run_timeout", False, "timed_out"),
        ("failed", "cancellation_unconfirmed", True, "failed"),
        ("running", None, True, "cancelling"),
        ("cancelled", None, True, "cancelled"),
    ]:
        run = {"status": status, "error_code": code, "cancel_requested": cancel}
        assert state(row, [run], run)[0] == expected
    assert state({**row, "stop_reason": "timeout"}, [], None)[0] == "timed_out"
    timed_out = {"status": "failed", "error_code": "run_timeout"}
    assert state({**row, "team_failure": "ai_team_step_failed"}, [timed_out], None) == (
        "timed_out",
        "run_timeout",
    )


async def _invocation_controls(client, engine, path, item):
    url = path + "/runs/" + item["id"]
    rid, turn = item["run_id"], uuid4()
    async with engine.begin() as c:
        await execute(
            c,
            """UPDATE runtime_runs SET status='running',owner=gen_random_uuid(),
              started_at=now(),lease_epoch=3,lease_until=now()+interval '5 minutes' WHERE id=:rid""",
            rid=rid,
        )
        await execute(
            c,
            """INSERT INTO runtime_controls(id,run_id,epoch,turn,kind,state,expires_at)
            VALUES (:turn,:rid,3,:turn,'channel','open',now()+interval '5 minutes'),
            (gen_random_uuid(),:rid,3,:turn,'command','pending',now()+interval '5 minutes'),
            (gen_random_uuid(),:rid,3,:turn,'input','pending',now()+interval '5 minutes')""",
            rid=rid,
            turn=turn,
        )
    assert (await client.get(url)).json()["invocation_status"] == "waiting_approval"
    async with engine.begin() as c:
        await execute(
            c,
            "UPDATE runtime_controls SET expires_at=now() WHERE run_id=:rid AND kind='command'",
            rid=rid,
        )
    assert (await client.get(url)).json()["invocation_status"] == "waiting_input"
    async with engine.begin() as c:
        await execute(c, "UPDATE runtime_runs SET lease_epoch=4 WHERE id=:rid", rid=rid)
    assert (await client.get(url)).json()["invocation_status"] == "running"
    async with engine.begin() as c:
        await execute(
            c,
            """UPDATE runtime_runs SET status='completed',finished_at=now(),output='summary'
            WHERE id=:rid""",
            rid=rid,
        )
    final = (await client.get(url)).json()
    assert final["invocation_status"] == "completed" and final["output"] == "summary"
    assert final["started_at"] and final["finished_at"] and "config" not in final
    async with engine.begin() as c:
        await execute(
            c,
            "UPDATE runtime_runs SET authorization_owner_id=:other WHERE id=:rid",
            other=str(uuid4()),
            rid=rid,
        )
    missing = (await client.get(url)).json()
    assert missing["invocation_status"] == "unavailable"
    assert missing["run_id"] is None and missing["output"] is None


async def _guardrails(client, activate, engine, settings, services, direct, trigger):
    async def create(**policy):
        return await activate({**direct, "guardrails": policy})

    async def scan():
        await asyncio.gather(worker.poll(services, settings), worker.poll(services, settings))

    async def check_now(pid):
        async with engine.begin() as c:
            await execute(c, "UPDATE task_plans SET guard_check_at=now() WHERE id=:pid", pid=pid)
        await scan()

    path, plan = await create(
        approval_mode="each_run", max_runs=1, run_timeout_seconds=7, allowed_tools=[]
    )
    item = await trigger(path)
    assert item["invocation_status"] == "waiting_approval" and not item["run_id"], item
    inbox = (await client.get("/task-plans/approvals")).json()
    assert [r["id"] for r in inbox] == [item["id"]]
    assert (await client.get("/task-plans/metrics")).json()["awaiting_approval"] == 1
    url = path + "/runs/" + item["id"] + "/approval"
    assert (await client.post(url, json={"decision": "reject", "revision": 2})).status_code == 200
    await scan()
    assert (await client.get(path + "/runs")).json()[0]["reason"] == "approval_rejected"
    item = await trigger(path)
    async with engine.begin() as c:
        await execute(
            c,
            "UPDATE task_plan_runs SET approval_deadline=now(),retry_at=now() WHERE id=:id",
            id=item["id"],
        )
    await scan()
    assert (await client.get(path + "/runs")).json()[0]["approval_state"] == "expired"
    item = await trigger(path)
    url = path + "/runs/" + item["id"] + "/approval"
    reviews = await asyncio.gather(
        *(client.post(url, json={"decision": "approve", "revision": 2}) for _ in range(2))
    )
    assert sorted(r.status_code for r in reviews) == [200, 409]
    assert (await client.get("/task-plans/approvals")).json() == []
    await scan()
    result = (await client.get(path + "/runs")).json()[0]
    assert result["status"] == "admitted", result
    finished = (await client.get(path)).json()
    assert finished["state"] == "finished" and finished["stop_reason"] == "max_runs"
    async with engine.begin() as c:
        assert (await one(c, "SELECT config FROM runtime_runs WHERE id=:id", id=result["run_id"]))[
            "config"
        ]["automation_timeout_seconds"] == 7
        assert (
            await one(
                c,
                "SELECT count(*) AS n FROM audit_records WHERE action='task_plan.approved' AND resource=:id",
                id=item["id"],
            )
        )["n"] == 1

    guarded = await client.post(
        "/task-plans", json={**direct, "guardrails": {"approval_mode": "each_run"}}
    )
    draft = "/task-plans/" + guarded.json()["id"]
    assert (await client.put(draft, json={"revision": 1, "plan": direct})).status_code == 409
    assert (await client.get(draft)).json()["guardrails"]["approval_mode"] == "each_run"

    path, plan = await create(ends_at="2099-01-01T00:00:00Z")
    async with engine.begin() as c:
        await execute(
            c,
            """UPDATE task_plans SET guardrails=jsonb_set(guardrails,'{ends_at}',to_jsonb(now()-interval '1 minute')) WHERE id=:pid""",
            pid=plan["id"],
        )
    await check_now(plan["id"])
    assert (await client.get(path)).json()["stop_reason"] == "end_reached"

    for policy, reason in [
        ({"max_consecutive_failures": 1}, "failure_limit"),
        ({"token_budget": 10}, "token_budget"),
        ({"token_budget": 10}, "usage_unknown"),
        ({"cost_budget_cny": "1.25"}, "cost_unknown"),
        ({"cost_budget_cny": "1.25"}, "cost_budget"),
    ]:
        path, plan = await create(**policy)
        item = await trigger(path)
        assert item["status"] == "admitted", item
        async with engine.begin() as c:
            await execute(
                c,
                "UPDATE runtime_runs SET status='failed',finished_at=now() WHERE id=:id",
                id=item["run_id"],
            )
            if reason == "cost_budget":
                call, attempt, model = uuid4(), uuid4(), uuid4()
                await execute(
                    c,
                    """INSERT INTO gateway_calls(id,tenant_id,profile_id,profile_version,operation,run_id,status)
                    VALUES(:call,'tenant',gen_random_uuid(),1,'chat',:rid,'completed')""",
                    call=call,
                    rid=item["run_id"],
                )
                await execute(
                    c,
                    """INSERT INTO gateway_attempts(id,call_id,model_id,model_name,connection_id,status)
                    VALUES(:attempt,:call,:model,'demo',gen_random_uuid(),'completed')""",
                    attempt=attempt,
                    call=call,
                    model=model,
                )
                await execute(
                    c,
                    """INSERT INTO gateway_costs(attempt_id,tenant_id,model_id,call_id,amount,pricing,usage)
                    VALUES(:attempt,'tenant',:model,:call,1.50,'{}','{}')""",
                    attempt=attempt,
                    call=call,
                    model=model,
                )
            if reason == "token_budget":
                await execute(
                    c,
                    """INSERT INTO runtime_usage_ledger(id,run_id,tenant_id,lease_epoch,source,source_event_id,usage)
                    VALUES(gen_random_uuid(),:rid,'tenant',1,'test','t',CAST(:usage AS jsonb))""",
                    rid=item["run_id"],
                    usage='{"total_tokens":12}',
                )
        if reason == "token_budget":
            assert (await client.get(path + "/usage")).json()["tokens"] == 12
        await check_now(plan["id"])
        paused = (await client.get(path)).json()
        assert paused["state"] == "paused" and paused["stop_reason"] == reason, paused
