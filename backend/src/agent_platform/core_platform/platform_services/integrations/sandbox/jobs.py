"""One durable reservation per qualified deployment. No queue and no replay."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.agent_runtime.execution_steps import Origin, write_step
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)

from .contracts import CalculationClient

log = logging.getLogger(__name__)
Authorization = Callable[[], Awaitable[None]]


def public(job: dict) -> dict:
    return {k: job[k] for k in ("request_id", "status", "cleanup", "cancelled", "total_cents")}


async def record(conn, job: dict, phase: str) -> None:
    if job["run_id"]:
        row = await one(
            conn, "SELECT * FROM runtime_runs WHERE id=:id FOR UPDATE", id=job["run_id"]
        )
        if not row:
            if phase in {"verified", "failed", "cleanup_unknown", "create_unknown"}:
                return
            raise DomainError("sandbox_run_missing", 409)
        origin = Origin.run(row)
    else:
        origin = Origin(
            job["tenant_id"],
            job["business_id"],
            job["workspace_id"],
            "skill_test",
            job["request_id"],
            job["actor"],
            job["resource"],
        )
    await write_step(
        conn,
        origin,
        "sandbox." + phase,
        {"round": job["round"], "job_id": job["id"]},
        job=job["id"],
        index=job["tool_index"],
        attempt=job["epoch"] or 1,
    )


async def read_job(engine, origin: Origin, request: UUID) -> dict:
    async with engine.connect() as conn:
        row = await one(
            conn,
            """SELECT * FROM sandbox_jobs WHERE tenant_id=:tenant_id AND
            business_id=:business_id AND workspace_id=:workspace_id AND actor=:actor AND
            origin=:origin AND resource=:resource AND request_id=:request""",
            **vars(origin),
            request=request,
        )
    if not row:
        raise DomainError("not_found", 404)
    return row


class Jobs:
    def __init__(self, engine: AsyncEngine, client: CalculationClient):
        self.engine = engine
        self.client = client
        self.tasks: dict[UUID, asyncio.Task] = {}

    async def get(self, origin: Origin, request: UUID) -> dict:
        return await read_job(self.engine, origin, request)

    async def reserve(self, origin: Origin, request: UUID, pins: dict) -> tuple[dict, bool]:
        await self.reconcile()
        async with self.engine.begin() as conn:
            await execute(
                conn,
                "SELECT pg_advisory_xact_lock(hashtextextended(:d,0))",
                d=self.client.deployment,
            )
            params = {**vars(origin), "request": request}
            old = await one(
                conn,
                """SELECT * FROM sandbox_jobs WHERE tenant_id=:tenant_id AND
                business_id=:business_id AND workspace_id=:workspace_id AND actor=:actor AND
                origin=:origin AND request_id=:request""",
                **params,
            )
            if old:
                if old["fingerprint"] != pins["fingerprint"] or old["resource"] != origin.resource:
                    raise DomainError("sandbox_request_conflict", 409)
                return old, False
            busy = await one(
                conn,
                """SELECT * FROM sandbox_jobs WHERE deployment=:d AND cleanup<>'verified'""",
                d=self.client.deployment,
            )
            if busy:
                paused = busy["failures"] >= 3 and all(
                    busy[k] == params[k]
                    for k in ("tenant_id", "business_id", "workspace_id", "resource")
                )
                raise DomainError("sandbox_paused" if paused else "sandbox_capacity", 429)
            job = await one(
                conn,
                """INSERT INTO sandbox_jobs
                (id,tenant_id,business_id,workspace_id,actor,origin,request_id,resource,
                 deployment,image,correlation_id,revision,digest,definition_digest,fingerprint,
                 run_id,round,tool_index,epoch) VALUES
                (:id,:tenant_id,:business_id,:workspace_id,:actor,:origin,:request,:resource,
                 :deployment,:image,:token,:revision,:digest,:definition_digest,:fingerprint,
                 :run_id,:round,:tool_index,:epoch) RETURNING *""",
                **params,
                **pins,
                id=uuid4(),
                deployment=self.client.deployment,
                image=self.client.image,
                token=uuid4(),
            )
            await record(conn, job, "accepted")
            return job, True

    async def cancel(self, job: dict) -> None:
        async with self.engine.begin() as conn:
            row = await one(
                conn,
                """UPDATE sandbox_jobs SET cancelled=true,updated_at=now()
                WHERE id=:id AND status IN ('accepted','creating','created','writing','running','validated')
                AND NOT cancelled RETURNING *""",
                id=job["id"],
            )
            if row:
                await record(conn, row, "cancelled")
        task = self.tasks.get(job["id"])
        if row and task and row["status"] != "accepted":
            task.cancel()
        elif row and row["handle"] and row["deployment"] == self.client.deployment:
            try:
                await self.client.cancel(row["handle"], row["correlation_id"])
            except Exception:  # noqa: BLE001 - retain reservation, no raw provider error
                log.warning("sandbox cancellation uncertain job=%s", row["id"])

    async def _finish(
        self, job: dict, absent: bool, value: int | None, claim: UUID | None = None
    ) -> dict | None:
        async with self.engine.begin() as conn:
            row = await one(
                conn,
                """UPDATE sandbox_jobs SET
                status=CASE WHEN cancelled THEN 'cancelled' WHEN :ok THEN 'succeeded' ELSE 'failed' END,
                total_cents=CASE WHEN NOT cancelled AND :ok THEN CAST(:value AS bigint) END,
                cleanup=CASE WHEN :absent THEN 'verified' WHEN handle IS NULL THEN 'create_unknown'
                    ELSE 'cleanup_unknown' END,updated_at=now(),check_at=now()+interval '10 seconds',
                failures=failures+CASE WHEN :absent THEN 0 ELSE 1 END, claim=NULL
                WHERE id=:id AND cleanup<>'verified' AND (cleanup='pending' OR claim IS NOT NULL) AND claim IS NOT DISTINCT FROM CAST(:claim AS uuid)
                RETURNING *""",
                id=job["id"],
                claim=claim,
                absent=absent,
                ok=absent and value is not None,
                value=value,
            )
            if row:
                await record(conn, row, row["cleanup"])
                await record(conn, row, row["status"])
                if not absent:
                    log.warning(
                        "sandbox recovery required job=%s rounds=%s", row["id"], row["failures"]
                    )
            return row

    async def _absent(self, handle: str | None, token: UUID) -> bool:
        if not handle:
            return False
        for delay in (0, 1, 2, 4):
            await asyncio.sleep(delay)
            try:
                if await self.client.inspect(handle, token) == "absent":
                    return True
            except Exception:  # noqa: BLE001 - all inspection failures are inconclusive
                log.warning("sandbox inspection unavailable")
        return False

    async def reconcile(self) -> None:
        claim = uuid4()
        async with self.engine.begin() as conn:
            job = await one(
                conn,
                """UPDATE sandbox_jobs SET claim=:claim,check_at=now()+interval '60 seconds'
                WHERE deployment=:deployment AND cleanup<>'verified' AND check_at<=now()
                AND (failures<3 OR expiry_bound<=now()) RETURNING *""",
                claim=claim,
                deployment=self.client.deployment,
            )
        if not job:
            return
        absent = job["status"] == "accepted" and job["cleanup"] == "pending"
        token = job["correlation_id"]
        try:
            async with asyncio.timeout(30):
                if not absent:
                    handle = job["handle"]
                    state = await self.client.inspect(handle, token)
                    if not handle and state.startswith("match:"):
                        handle = state[6:]
                        async with self.engine.begin() as conn:
                            updated = await one(
                                conn,
                                """UPDATE sandbox_jobs SET handle=:handle
                                WHERE id=:id AND claim=:claim RETURNING id""",
                                id=job["id"],
                                claim=claim,
                                handle=handle,
                            )
                            if not updated:
                                return
                        state = "active"
                    if handle and state == "active":
                        await self.client.cancel(handle, token)
                    absent = state == "absent" and bool(handle) or await self._absent(handle, token)
        except Exception:  # noqa: BLE001 - never release uncertain capacity
            absent = False
        await self._finish(job, absent, None, claim)

    async def run(
        self, job: dict, script: bytes, items: list[int], authorize: Authorization, deadline: float
    ) -> dict | None:
        started = False
        handle = None
        total = None

        async def stage(phase: str, instance: str | None = None) -> None:
            nonlocal handle
            if instance:
                handle = instance
            async with self.engine.begin() as conn:
                row = await one(
                    conn,
                    """UPDATE sandbox_jobs SET status=:phase,
                    handle=coalesce(:handle,handle),updated_at=now()
                    WHERE id=:id AND claim IS NULL AND cleanup='pending'
                    AND check_at>now() RETURNING *""",
                    phase=phase,
                    handle=instance,
                    id=job["id"],
                )
                if not row:
                    raise DomainError("sandbox_stale", 409)
                await record(conn, row, phase)
            if phase != "destroying":
                if row["cancelled"]:
                    raise DomainError("sandbox_cancelled", 409)
                await authorize()

        try:
            async with asyncio.timeout(max(0, deadline - time.monotonic() - 4)):
                await stage("creating")
                started = True
                total = await self.client.execute(
                    job["correlation_id"], script, items, deadline, stage
                )
        except Exception:  # noqa: BLE001 - reject all guest and transport errors
            total = None
        finally:
            absent = not started
            try:
                async with asyncio.timeout(max(0, deadline - time.monotonic())):
                    if started:
                        absent = await self._absent(handle, job["correlation_id"])
                    if total is not None:
                        await authorize()
            except Exception:  # noqa: BLE001 - authorization or verification failed
                total = None
            outcome = await self._finish(job, absent, total)
        return outcome

    def schedule(
        self, job: dict, script: bytes, items: list[int], authorize: Authorization, deadline: float
    ) -> None:
        task = asyncio.create_task(self.run(job, script, items, authorize, deadline))
        self.tasks[job["id"]] = task

        def done(t: asyncio.Task) -> None:
            self.tasks.pop(job["id"], None)
            if not t.cancelled() and t.exception():
                log.error("sandbox job interrupted id=%s", job["id"])

        task.add_done_callback(done)
