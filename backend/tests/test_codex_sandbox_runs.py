"""Phase 2. Independent PostgreSQL connections, synthetic remote receipts only."""

import asyncio
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.core_platform.platform_services.integrations.sandbox.codex_lifecycle import (
    CodexWorker,
    Instance,
    Limits,
    Page,
    unique_handle,
)
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import (
    Attempt,
    Claim,
    Progress,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


class Remote:
    image = "fixture.invalid/codex@sha256:" + "a" * 64
    policy = "b" * 64
    lost_create = False
    lost_destroy = False
    duplicate = False
    unavailable = False

    def __init__(self):
        self.deployment = uuid4().hex * 2
        self.instances = {}
        self.calls = []

    async def create(self, correlation, limits, deadline):
        assert limits == Limits()
        self.calls.append("create")
        handle = uuid4().hex
        now = datetime.now(UTC)
        self.instances[handle] = Instance(
            handle,
            correlation,
            self.deployment,
            self.image,
            self.policy,
            limits,
            now,
            now + limits.lifetime,
            True,
        )
        if self.lost_create:
            raise TimeoutError
        return handle

    async def search(self, correlation, page):
        handles = tuple(k for k, v in self.instances.items() if v.correlation_id == correlation)
        if self.duplicate:
            return Page(page, 2, handles if page == 1 else ("sentinel",), page == 1)
        return Page(page, len(handles), handles, False)

    async def inspect(self, handle):
        if self.unavailable:
            raise OSError
        return self.instances.get(handle)

    async def destroy(self, handle):
        assert handle != "sentinel"
        self.calls.append("destroy")
        del self.instances[handle]
        if self.lost_destroy:
            self.unavailable = True
            raise TimeoutError

    async def interrupt(self, handle):
        self.calls.append("interrupt")


@pytest.mark.asyncio
async def test_duplicate_pages():
    remote = Remote()
    correlation = uuid4()
    await remote.create(correlation, Limits(), None)
    remote.duplicate = True
    with pytest.raises(ValueError):
        await unique_handle(remote, correlation)
    assert remote.calls == ["create"]


@pytest_asyncio.fixture
async def env():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires migrated TEST_DATABASE_URL")
    engine = create_async_engine(url)
    remote = Remote()
    settings = Settings(opensandbox_codex_image=remote.image, opensandbox_codex_max_active=1)
    request = Attempt(
        tenant_id="t",
        business_id="b",
        workspace_id="w",
        actor="a",
        run_id=uuid4(),
        execution_id=uuid4(),
        attempt=1,
        fingerprint="f" * 64,
        deployment=remote.deployment,
        image=remote.image,
        policy=remote.policy,
        deadline=datetime.now(UTC) + timedelta(seconds=90),
    )

    def worker(enabled=True, quota=1):
        config = settings.model_copy(update={"opensandbox_codex_max_active": quota})
        return CodexWorker(engine, config, remote, admissions=enabled)

    try:
        yield worker, remote, request
    finally:
        await engine.dispose()


async def expire(worker):
    async with worker.runs.engine.begin() as conn:
        await execute(
            conn,
            """UPDATE codex_sandbox_runs SET lease_until=now()-interval '1 second'
            WHERE deployment=:d AND cleanup IN ('unknown','pending')""",
            d=worker.runs.deployment,
        )


@pytest.mark.postgres
@pytest.mark.asyncio
class TestLifecycle:
    async def test_allocate_only_bound_request(self, env):
        factory, _, first = env
        worker = factory()
        second = first.model_copy(update={"execution_id": uuid4(), "actor": "second"})
        await worker.enqueue(first)
        await worker.enqueue(second)
        assert await worker.allocate(second)
        assert (await worker.runs.progress(first)).status == "queued"
        await worker.cancel(second)
        await worker.cancel(first)

    async def test_race_and_queue(self, env):
        factory, remote, request = env
        a, b = factory(), factory()
        await asyncio.gather(a.enqueue(request), b.enqueue(request))
        for change in ({"fingerprint": "e" * 64}, {"actor": "other"}, {"tenant_id": "other"}):
            with pytest.raises(DomainError, match="conflict"):
                await b.enqueue(request.model_copy(update=change))
        second = request.model_copy(update={"execution_id": uuid4()})
        await b.enqueue(second)
        claims = await asyncio.gather(a.allocate(), b.allocate())
        assert sum(c is not None for c in claims) == 1
        assert await b.runs.progress(second) == Progress("queued", "none")
        await b.cancel(second)
        assert await a.runs.progress(second) == Progress("cancelled", "verified")
        await a.cancel(request)
        assert not await b.allocate()
        assert remote.calls == ["create", "destroy"]

    async def test_partition_after_command(self, env, monkeypatch):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        claim = await worker.allocate(request)
        search = remote.search

        async def disconnected(*args):
            if not remote.instances:
                raise ConnectionResetError()
            return await search(*args)

        async def command(*args):
            remote.calls.append("effect")
            monkeypatch.setattr(remote, "search", disconnected)
            raise ConnectionResetError()

        assert await worker.execute(claim, command) is None
        assert await worker.runs.progress(request) == Progress("uncertain", "unknown")
        assert await worker.runs.outstanding() == 1
        monkeypatch.setattr(remote, "search", search)
        await expire(worker)
        await worker.reconcile()
        assert await worker.runs.progress(request) == Progress("uncertain", "verified")
        assert remote.calls == ["create", "effect", "interrupt", "destroy"]

    async def test_lost_receipts(self, env):
        factory, remote, request = env
        worker = factory()
        remote.lost_create = True
        await worker.enqueue(request)
        claim = await worker.allocate()

        async def command(*args):
            remote.calls.append("effect")
            raise TimeoutError

        await worker.execute(claim, command)
        await factory(False).reconcile()
        with pytest.raises(DomainError):
            await worker.execute(claim, command)
        assert await worker.runs.progress(request) == Progress("uncertain", "verified")
        assert remote.calls == ["create", "effect", "interrupt", "destroy"]

    @pytest.mark.parametrize("stage", ["creating", "running"])
    async def test_restart_fences_owner(self, env, stage):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        if stage == "creating":
            row = await worker.runs.dequeue(request.image, request.policy)
            claim = Claim.from_row(row)
            await remote.create(claim.correlation_id, Limits(), request.deadline)
        else:
            claim = await worker.allocate()
            await worker.runs.command(claim)
        await expire(worker)
        recovery = factory(False)
        assert not await recovery.allocate()
        await recovery.reconcile()
        with pytest.raises(DomainError, match="lease_lost"):
            await worker.runs.finish(claim, "succeeded")
        assert await recovery.runs.progress(request) == Progress("uncertain", "verified")
        assert remote.calls.count("create") == remote.calls.count("destroy") == 1

    async def test_cancel_late_and_hold(self, env):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        claim = await worker.allocate()
        remote.lost_destroy = True
        started, release = asyncio.Event(), asyncio.Event()

        async def command(*args):
            started.set()
            await release.wait()

        task = asyncio.create_task(worker.execute(claim, command))
        await asyncio.wait_for(started.wait(), 3)
        await factory().cancel(request)
        release.set()
        with pytest.raises(DomainError, match="lease_lost"):
            await task
        assert await worker.runs.progress(request) == Progress("cancelled", "unknown")
        second = request.model_copy(update={"attempt": 2})
        await worker.enqueue(second)
        assert not await worker.allocate()
        await expire(worker)
        remote.unavailable = False
        await factory(False).reconcile()
        assert await worker.runs.progress(request) == Progress("cancelled", "verified")
        assert remote.calls == ["create", "interrupt", "destroy"]
        async with worker.runs.engine.connect() as conn:
            assert await one(
                conn,
                """SELECT outcome FROM codex_sandbox_terminals
              WHERE correlation_id=:id""",
                id=claim.correlation_id,
            ) == {"outcome": "cancelled"}
        assert await worker.allocate()
        await worker.cancel(second)

    async def test_quarantine(self, env):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        remote.duplicate = True
        assert not await worker.allocate()
        await worker.reconcile()
        assert await worker.runs.progress(request) == Progress("uncertain", "unknown")
        assert remote.calls == ["create"]

    async def test_timeout_and_drift(self, env):
        factory, remote, request = env
        worker = factory()
        with pytest.raises(DomainError):
            await factory(False).enqueue(request)
        expired = request.model_copy(update={"deadline": datetime.now(UTC) - timedelta(seconds=1)})
        await worker.enqueue(expired)
        assert await worker.runs.progress(expired) == Progress("timed_out", "verified")
        assert not await worker.allocate()
        request = request.model_copy(update={"attempt": 2})
        await worker.enqueue(request)
        claim = await worker.allocate()
        handle = next(iter(remote.instances))
        remote.instances[handle] = replace(remote.instances[handle], limits=Limits(cpu=4))

        async def forbidden(*args):
            pytest.fail("unverified command")

        await worker.execute(claim, forbidden)
        await worker.reconcile()
        assert remote.calls == ["create"]
        assert await worker.runs.progress(request) == Progress("uncertain", "unknown")

    async def test_success_and_rollback(self, env):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        claim = await worker.allocate()

        async def command(*args):
            remote.calls.append("effect")

        await worker.execute(claim, command)
        await factory(False).cancel(request)
        assert await worker.runs.progress(request) == Progress("succeeded", "verified")
        assert remote.calls == ["create", "effect", "destroy"]

    async def test_roll_back_in_flight_and_queued_with_lost_destroy(self, env):
        factory, remote, request = env
        active, cleanup = factory(), factory(False)
        queued = request.model_copy(update={"execution_id": uuid4()})
        await active.enqueue(request)
        await active.enqueue(queued)
        claim = await active.allocate()
        started, release = asyncio.Event(), asyncio.Event()

        async def effect(*args):
            remote.calls.append("effect")
            started.set()
            await release.wait()

        task = asyncio.create_task(active.execute(claim, effect))
        try:
            await asyncio.wait_for(started.wait(), 3)
            with pytest.raises(DomainError, match="admissions_active"):
                await active.drain()
            active.admissions = False
            remote.lost_destroy = True
            assert await cleanup.drain() == 1
            assert await cleanup.runs.progress(queued) == Progress("cancelled", "verified")
            assert await cleanup.runs.progress(request) == Progress("cancelled", "unknown")
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)
        with pytest.raises(DomainError, match="lease_lost"):
            task.result()
        # A replacement cannot reconcile the old ledger using its own endpoint.
        remote.deployment = uuid4().hex * 2
        with pytest.raises(DomainError, match="conflict"):
            await cleanup.drain()
        remote.deployment = request.deployment
        remote.unavailable = False
        await expire(cleanup)
        assert await cleanup.drain() == 0
        assert await cleanup.drain() == 0
        assert not await cleanup.allocate()
        assert remote.calls == ["create", "effect", "interrupt", "destroy"]

    async def test_shared_quota(self, env):
        factory, remote, request = env
        workers = [factory(quota=2) for _ in range(5)]
        attempts = [request.model_copy(update={"execution_id": uuid4()}) for _ in workers]
        for item in attempts:
            await workers[0].enqueue(item)
        claims = await asyncio.gather(*(w.allocate() for w in workers))
        assert sum(c is not None for c in claims) == 2
        assert remote.calls == ["create", "create"]
        assert await workers[0].runs.progress(attempts[2]) == Progress("queued", "none")
        await workers[0].cancel(attempts[0])
        assert await workers[1].allocate()
        assert await workers[0].runs.progress(attempts[2]) == Progress("ready", "pending")
        for item in attempts[1:]:
            await workers[0].cancel(item)

    async def test_running_deadline(self, env):
        factory, remote, request = env
        worker = factory()
        request = request.model_copy(update={"deadline": datetime.now(UTC) + timedelta(seconds=1)})
        await worker.enqueue(request)
        claim = await worker.allocate()

        async def stalled(*args):
            await asyncio.Event().wait()

        await asyncio.wait_for(worker.execute(claim, stalled), timeout=4)
        await factory(False).reconcile()
        assert await worker.runs.progress(request) == Progress("timed_out", "verified")
        assert remote.calls == ["create", "interrupt", "destroy"]
        with pytest.raises(DomainError):
            await worker.runs.heartbeat(claim)

    async def test_wrong_deployment_cannot_reap(self, env):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        await worker.allocate()
        await worker.runs.cancel(request)
        remote.deployment = uuid4().hex * 2
        await factory(False).reconcile()
        assert await worker.runs.progress(request) == Progress("cancelled", "pending")
        assert remote.calls == ["create"]
        remote.deployment = request.deployment
        await factory(False).reconcile()
        assert remote.calls == ["create", "destroy"]

    async def test_missing_receipt_and_empty_listing(self, env):
        factory, remote, request = env
        worker = factory()
        await worker.enqueue(request)
        await worker.runs.dequeue(request.image, request.policy)
        await expire(worker)
        await factory(False).reconcile()
        assert await worker.runs.progress(request) == Progress("uncertain", "unknown")
        assert remote.calls == []
