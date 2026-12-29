"""Check deployment ownership, graceful shutdown and scheduler progress."""

import asyncio
import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import create_async_engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.applications.platform_runtime.runtime_composition import _runtime_fingerprint
from agent_platform.applications.platform_runtime.scheduler import embedded_scheduler_worker
from agent_platform.business_capabilities.task_automation import service
from agent_platform.business_capabilities.task_automation.schemas import RunNow
from agent_platform.core_platform.platform_services.monitoring.collectors import worker_heartbeat
from agent_platform.core_platform.platform_services.monitoring.rules import judge_worker_heartbeat
from agent_platform.core_platform.platform_services.persistence.store import execute, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

migration_database = _migration_database
MODULE = "agent_platform.applications.worker.scheduler"


@pytest.mark.parametrize("embedded", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_ownership(embedded, enabled):
    cfg = Settings(_env_file=None, embedded_worker=embedded, task_automation_enabled=enabled)
    worker = embedded_scheduler_worker(
        None, cfg, SimpleNamespace(on=AsyncMock(), off=AsyncMock(), conn=None)
    )
    assert (worker is not None) == (embedded and enabled)
    assert ("scheduler" in cfg.expected_worker_roles) == enabled


@pytest.mark.parametrize(
    "key,value",
    [
        ("scheduler_batch_size", 0),
        ("scheduler_batch_size", 501),
        ("scheduler_poll_seconds", 0),
        ("scheduler_poll_seconds", 61),
    ],
)
def test_bounds(key, value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{key: value})


def test_stable_fingerprint():
    cfg = Settings(_env_file=None)
    other = cfg.model_copy(
        update={
            "task_automation_enabled": True,
            "task_automation_events_enabled": True,
            "task_automation_executors": {"fixture": 2},
            "scheduler_batch_size": 4,
            "scheduler_poll_seconds": 11,
            "embedded_worker": False,
        }
    )
    assert _runtime_fingerprint(cfg, []) == _runtime_fingerprint(other, [])


@pytest.mark.asyncio
async def test_stop_interrupts_idle(monkeypatch):
    cfg = Settings(
        _env_file=None,
        embedded_worker=True,
        task_automation_enabled=True,
        scheduler_poll_seconds=60,
    )
    worker = embedded_scheduler_worker(
        None, cfg, SimpleNamespace(on=AsyncMock(), off=AsyncMock(), conn=None)
    )
    called = asyncio.Event()

    async def scan():
        called.set()
        return 60

    monkeypatch.setattr(worker, "scan", scan)
    running = asyncio.create_task(worker.serve())
    await asyncio.wait_for(called.wait(), 2)
    worker.stop()
    await asyncio.wait_for(running, 2)


async def _process(env, marker, after_start=None):
    proc = await asyncio.create_subprocess_exec(sys.executable, "-m", MODULE, env=env)
    try:
        async with asyncio.timeout(35):
            while not marker.exists():
                assert proc.returncode is None
                await asyncio.sleep(0.1)
        check = await asyncio.create_subprocess_exec(
            sys.executable, "-m", MODULE, "--healthcheck", env=env
        )
        assert await check.wait() == 0
        if after_start:
            await after_start()
    finally:
        if proc.returncode is None:
            proc.terminate()
        await asyncio.wait_for(proc.wait(), 15)
    assert proc.returncode == 0 and not marker.exists()


@pytest.mark.postgres
def test_topologies(migration_database, tmp_path):
    migrate(migration_database, "head")
    asyncio.run(_topologies(migration_database, tmp_path))


async def _seed_due(engine):
    team, aid, pid = uuid4(), uuid4(), uuid4()
    async with engine.begin() as c:
        await execute(
            c,
            """INSERT INTO agents(id,tenant_id,name,draft)
            VALUES (:aid,'local','Scheduler fixture','{}')""",
            aid=aid,
        )
        await execute(
            c,
            """INSERT INTO ai_teams(id,tenant_id,business_id,workspace_id,created_by,
            name,description,default_agent_id) VALUES (:team,'local','customer-service',
            'default','owner','Fixture','Scheduled',:aid)""",
            team=team,
            aid=aid,
        )
        await execute(
            c,
            """INSERT INTO ai_team_members(tenant_id,team_id,agent_id,role,
            responsibility,position) VALUES ('local',:team,:aid,'lead','brief',1)""",
            team=team,
            aid=aid,
        )
        # This owner deliberately has no membership. A real standalone admission must
        # consult the database even when the API process has already stopped.
        await execute(
            c,
            """INSERT INTO task_plans(id,tenant_id,business_id,workspace_id,
            owner_id,actor,team_id,team_revision,executor_id,executor_version,name,instruction,
            timeout_minutes,schedule,next_due_at,state)
            VALUES (:pid,'local','customer-service','default',gen_random_uuid(),'owner',:team,
            1,:aid,1,'Fixture','Prepare brief',5,'{"kind":"daily","at":"09:00"}',
            now()-interval '1 minute','enabled')""",
            pid=pid,
            aid=aid,
            team=team,
        )
    return pid


async def _topologies(url, tmp_path):
    from agent_platform.applications.customer_service.main import create_app

    url = url.replace("postgresql://", "postgresql+asyncpg://")
    marker = tmp_path / "nexusdesk-scheduler-ready"
    env = {
        **os.environ,
        "TMPDIR": str(tmp_path),
        "AGENT_EMBEDDED_WORKER": "false",
        "AGENT_SCHEDULER_POLL_SECONDS": "1",
        "AGENT_DATABASE_URL": url,
        "AGENT_TASK_AUTOMATION_ENABLED": "false",
    }
    engine = create_async_engine(url)
    cfg = Settings(
        _env_file=None,
        database_url=url,
        embedded_worker=False,
        task_automation_enabled=True,
        scheduler_poll_seconds=1,
    )
    ctx = SimpleNamespace(engine=engine, settings=cfg)

    async def progress():
        async with engine.connect() as c:
            return await one(
                c,
                "SELECT detail->>'last_scan_at' AS scanned FROM worker_heartbeats WHERE worker_id='scheduler'",
            )

    try:
        await _process(env, marker)
        assert await progress() is None
        app = create_app(cfg)
        async with app.router.lifespan_context(app):
            assert not app.state.database_unavailable
            assert await progress() is None
            assert not any(
                t.get_coro().__qualname__ == "SchedulerWorker.serve" for t in asyncio.all_tasks()
            )
        pid = await _seed_due(engine)

        async def check_retry_wakeup():
            # The process completed its startup scan and is now idle. Only the
            # manual commit can wake it, and no second hint announces the retry.
            retry_pid = await _seed_due(engine)
            async with engine.begin() as c:
                plan = await one(
                    c,
                    """UPDATE task_plans SET next_due_at=now()+interval '1 hour'
                    WHERE id=:pid RETURNING *""",
                    pid=retry_pid,
                )
                run = await service.run_now(c, plan, RunNow(revision=1, request_id=uuid4()))
                await execute(
                    c,
                    """UPDATE task_plan_runs SET retry_at=now()+interval '1 second'
                    WHERE id=:id""",
                    id=run["id"],
                )
            async with asyncio.timeout(8):
                while True:
                    async with engine.connect() as c:
                        row = await one(
                            c,
                            """SELECT status,reason,decided_at>=retry_at AS on_time
                            FROM task_plan_runs WHERE id=:id""",
                            id=run["id"],
                        )
                    if row["status"] != "pending":
                        assert row == {
                            "status": "blocked",
                            "reason": "task_plan_permission_revoked",
                            "on_time": True,
                        }
                        break
                    await asyncio.sleep(0.1)

        env["AGENT_TASK_AUTOMATION_ENABLED"] = "true"
        env["AGENT_SCHEDULER_POLL_SECONDS"] = "60"
        await _process(env, marker, check_retry_wakeup)
        assert (await progress())["scanned"]
        async with engine.connect() as c:
            decision = await one(
                c,
                """SELECT p.state,a.status,a.reason,a.task_id
                FROM task_plans p JOIN task_plan_runs a ON a.plan_id=p.id
                WHERE p.id=:pid""",
                pid=pid,
            )
            assert decision == {
                "state": "paused",
                "status": "blocked",
                "reason": "task_plan_permission_revoked",
                "task_id": None,
            }
        sample = await worker_heartbeat(ctx)
        assert "scheduler" not in sample["stale"]
        async with engine.begin() as c:
            await execute(
                c,
                """UPDATE worker_heartbeats SET beat_at=now(),
             detail=jsonb_build_object('last_scan_at',now()-interval '1 hour')
             WHERE worker_id='scheduler'""",
            )
        sample = await worker_heartbeat(ctx)
        assert "scheduler" in sample["stale"]
        assert judge_worker_heartbeat(sample, cfg).status == "fail"
        embedded = create_app(cfg.model_copy(update={"embedded_worker": True}))
        async with embedded.router.lifespan_context(embedded):
            async with asyncio.timeout(15):
                while (await worker_heartbeat(ctx))["scheduler_scan_age_seconds"] > 60:
                    await asyncio.sleep(0.1)
            assert (
                sum(
                    t.get_coro().__qualname__ == "SchedulerWorker.serve"
                    for t in asyncio.all_tasks()
                )
                == 1
            )
        assert not any(
            t.get_coro().__qualname__ == "SchedulerWorker.serve" for t in asyncio.all_tasks()
        )
    finally:
        await engine.dispose()
