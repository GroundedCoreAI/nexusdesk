"""T9.1: independent connections and a real PostgreSQL queue, no model calls."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from test_execution_migration import migration_database as _migration_database
from test_scheduler_worker import _seed_due
from test_ticket_migrations import migrate

from agent_platform.applications.platform_runtime.scheduler import SchedulerWorker
from agent_platform.business_capabilities.task_automation import service
from agent_platform.business_capabilities.task_automation.schemas import (
    Plan,
    RunNow,
    Schedule,
    Transition,
)
from agent_platform.core_platform.agent_runtime.notify import Listener, Notifier
from agent_platform.core_platform.platform_services.persistence.store import execute, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

migration_database = _migration_database


@pytest.mark.asyncio
async def test_hint_during_scan_and_shutdown():
    cfg = Settings(_env_file=None, task_automation_enabled=True, scheduler_poll_seconds=60)
    listener = SimpleNamespace(on=AsyncMock(), off=AsyncMock(), conn=None)
    worker = SchedulerWorker(None, cfg, listener)
    scans = []

    async def scan():
        scans.append(1)
        if len(scans) == 1:
            handler = listener.on.await_args.args[1]
            handler("")
            handler("")
        else:
            worker.stop()
        return 60

    worker.scan = scan
    await asyncio.wait_for(worker.serve(), 2)
    assert len(scans) == 2
    listener.off.assert_awaited_once_with(service.WORK_CHANNEL, listener.on.await_args.args[1])


@pytest.mark.asyncio
async def test_listener_failure_keeps_polling():
    listener = SimpleNamespace(on=AsyncMock(side_effect=OSError()), off=AsyncMock(), conn=None)
    cfg = Settings(_env_file=None, task_automation_enabled=True, scheduler_poll_seconds=1)
    worker = SchedulerWorker(None, cfg, listener)
    worker.scan = AsyncMock(return_value=1)

    async def stop_after_recovery():
        if worker.scan.await_count == 2:
            worker.stop()

    await asyncio.wait_for(worker.serve(stop_after_recovery), 4)
    assert listener.on.await_count == 2


@pytest.mark.postgres
def test_transactional_wakeups(migration_database):
    migrate(migration_database, "head")
    asyncio.run(_exercise(migration_database.replace("postgresql://", "postgresql+asyncpg://")))


async def _exercise(url):
    engine = create_async_engine(url)
    listener = Listener(url)
    messages = asyncio.Queue()
    await listener.on(service.WORK_CHANNEL, messages.put_nowait)
    try:
        pid = await _seed_due(engine)
        async with engine.begin() as c:
            plan = await one(c, "SELECT * FROM task_plans WHERE id=:pid", pid=pid)
            team = await one(c, "SELECT * FROM ai_teams WHERE id=:team", team=plan["team_id"])
            assert await service.next_delay(c, 30) == 0.25
            await execute(c, "UPDATE task_plans SET next_due_at=now()+interval '20 seconds'")
            assert 10 < await service.next_delay(c, 30) <= 20
            assert await service.next_delay(c, 5) == 5
        cmd = RunNow(revision=1, request_id=uuid4())
        async with engine.connect() as c:
            await service.run_now(c, plan, cmd)
            await c.rollback()
        # A distinct barrier on the same channel orders all prior committed notifications.
        async with engine.begin() as c:
            await execute(c, "SELECT pg_notify(:channel,'barrier')", channel=service.WORK_CHANNEL)
        assert await asyncio.wait_for(messages.get(), 3) == "barrier"
        async with engine.begin() as c:
            await service.run_now(c, plan, cmd)
            await execute(c, "UPDATE task_plan_runs SET retry_at=now()+interval '8 seconds'")
            assert 2 < await service.next_delay(c, 30) <= 8
        assert await asyncio.wait_for(messages.get(), 3) == ""
        async with engine.begin() as c:
            await service.run_now(c, plan, cmd)
            await execute(c, "SELECT pg_notify(:channel,'replay')", channel=service.WORK_CHANNEL)
        assert await asyncio.wait_for(messages.get(), 3) == "replay"
        owner = {
            "tenant": plan["tenant_id"],
            "business": plan["business_id"],
            "workspace": plan["workspace_id"],
            "owner": plan["owner_id"],
            "actor": plan["actor"],
        }
        body = Plan(
            team_id=plan["team_id"],
            name="Plan",
            instruction="test",
            schedule=Schedule(kind="manual"),
        )
        async with engine.begin() as c:
            paused = await service.transition(c, plan, Transition(revision=1, action="pause"))
            assert await service.next_delay(c, 30) == 30
        assert await asyncio.wait_for(messages.get(), 3) == ""
        async with engine.begin() as c:
            await service.save(c, owner, body, team, 1, pid, paused["revision"])
        assert await asyncio.wait_for(messages.get(), 3) == ""
        async with engine.begin() as c:
            draft = await service.save(c, owner, body, team, 1)
        assert await asyncio.wait_for(messages.get(), 3) == ""
        async with engine.begin() as c:
            await service.transition(c, draft, Transition(revision=1, action="enable"))
        assert await asyncio.wait_for(messages.get(), 3) == ""
        await listener.off(service.WORK_CHANNEL, messages.put_nowait)
        await _live_loop(engine, listener)
    finally:
        await listener.close()
        await engine.dispose()


async def _live_loop(engine, listener):
    cfg = Settings(_env_file=None, task_automation_enabled=True, scheduler_poll_seconds=60)
    worker = SchedulerWorker(SimpleNamespace(agents=SimpleNamespace(engine=engine)), cfg, listener)
    scanned = asyncio.Queue()

    async def complete():
        scanned.put_nowait(True)

    async def cycle():
        await asyncio.wait_for(scanned.get(), 5)

    running = asyncio.create_task(worker.serve(complete))
    try:
        await cycle()
        initial = listener.conn
        initial.terminate()
        await cycle()
        assert listener.conn is not initial and not listener.conn.is_closed()
        # Commit a new deadline while sleeping. No second notification is sent at due time.
        pid = await _seed_due(engine)
        async with engine.begin() as c:
            await execute(
                c,
                "UPDATE task_plans SET next_due_at=clock_timestamp()+interval '1 second' WHERE id=:pid",
                pid=pid,
            )
            await Notifier.wake(c, service.WORK_CHANNEL)
        await cycle()
        await cycle()
        async with engine.connect() as c:
            row = await one(
                c, "SELECT status,reason FROM task_plan_runs WHERE plan_id=:pid", pid=pid
            )
            assert row == {"status": "blocked", "reason": "task_plan_permission_revoked"}
    finally:
        worker.stop()
        await asyncio.wait_for(running, 3)
    assert service.WORK_CHANNEL not in listener.handlers
    assert not listener.conn.is_closed()
    # Simulate a missed hint by inserting directly after the initial scan.
    fallback = SchedulerWorker(
        worker.services, cfg.model_copy(update={"scheduler_poll_seconds": 1}), listener
    )
    running = asyncio.create_task(fallback.serve(complete))
    try:
        await cycle()
        pid = await _seed_due(engine)
        async with asyncio.timeout(5):
            while True:
                await cycle()
                async with engine.connect() as c:
                    if await one(c, "SELECT id FROM task_plan_runs WHERE plan_id=:id", id=pid):
                        break
    finally:
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)
    assert service.WORK_CHANNEL not in listener.handlers
