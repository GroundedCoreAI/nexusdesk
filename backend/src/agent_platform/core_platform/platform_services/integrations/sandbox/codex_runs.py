"""Internal Codex attempt ledger. Never expose claims or instance handles to callers."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.sandbox import publication_allowed
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
)

Publication = Callable[[AsyncConnection, dict], Awaitable[list[dict]]]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Identity = Annotated[str, Field(min_length=1, max_length=256)]
Outcome = Literal["succeeded", "failed", "uncertain", "cancelled", "timed_out"]


class Attempt(BaseModel):
    """Built by the trusted dispatcher from authorized scope and immutable request pins."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    tenant_id: Identity
    business_id: Identity
    workspace_id: Identity
    actor: Identity
    run_id: UUID
    execution_id: UUID
    attempt: int = Field(gt=0)
    fingerprint: Digest
    deployment: Digest
    image: str = Field(pattern=r"^[a-z0-9.-]+(:[0-9]+)?(/[a-z0-9._-]+)+@sha256:[a-f0-9]{64}$")
    policy: Digest
    deadline: AwareDatetime


@dataclass(frozen=True)
class Claim:
    correlation_id: UUID
    owner: UUID
    epoch: int

    @classmethod
    def from_row(cls, row: dict) -> "Claim":
        return cls(row["correlation_id"], row["owner"], row["epoch"])


@dataclass(frozen=True)
class Progress:
    status: str
    cleanup: str


async def terminal(conn: AsyncConnection, row: dict, outcome: Outcome) -> None:
    """Caller holds the row lock. Revocation and terminal publication are indivisible."""
    await execute(
        conn,
        """
        UPDATE codex_sandbox_runs SET status=:outcome, revoked_at=clock_timestamp(),
        cleanup=CASE WHEN status='queued' THEN 'verified' ELSE cleanup END,
        owner=NULL, lease_until=NULL WHERE correlation_id=:id
    """,
        outcome=outcome,
        id=row["correlation_id"],
    )
    await execute(
        conn,
        """
        INSERT INTO codex_sandbox_terminals(correlation_id,outcome) VALUES (:id,:outcome)
    """,
        id=row["correlation_id"],
        outcome=outcome,
    )


class CodexRuns:
    def __init__(
        self,
        engine: AsyncEngine,
        deployment: str,
        max_active: int = 1,
        lease: timedelta = timedelta(seconds=30),
    ) -> None:
        if max_active < 1 or lease <= timedelta(0):
            raise ValueError("invalid reservation settings")
        self.engine = engine
        self.deployment = deployment
        self.max_active = max_active
        self.lease = lease

    async def _lookup(self, conn: AsyncConnection, attempt: Attempt) -> dict:
        row = await one(
            conn,
            """
            SELECT * FROM codex_sandbox_runs WHERE execution_id=:execution_id
            AND attempt=:attempt FOR UPDATE
        """,
            **attempt.model_dump(),
        )
        if (
            not row
            or attempt.deployment != self.deployment
            or any(row[k] != v for k, v in attempt.model_dump().items())
        ):
            raise DomainError("codex_attempt_conflict", 409)
        return row

    async def submit(self, attempt: Attempt) -> Progress:
        async with self.engine.begin() as conn:
            await execute(
                conn,
                """
                INSERT INTO codex_sandbox_runs(correlation_id,tenant_id,business_id,
                workspace_id,actor,run_id,execution_id,attempt,fingerprint,deployment,
                image,policy,deadline) VALUES (:id,:tenant_id,:business_id,:workspace_id,
                :actor,:run_id,:execution_id,:attempt,:fingerprint,:deployment,:image,
                :policy,:deadline) ON CONFLICT(execution_id,attempt) DO NOTHING
            """,
                id=uuid4(),
                **attempt.model_dump(),
            )
            row = await self._lookup(conn, attempt)
            if row["status"] == "queued" and await one(
                conn, "SELECT 1 WHERE clock_timestamp() >= :deadline", deadline=attempt.deadline
            ):
                await terminal(conn, row, "timed_out")
                return Progress("timed_out", "verified")
            return Progress(row["status"], row["cleanup"])

    async def progress(self, attempt: Attempt) -> Progress:
        async with self.engine.begin() as conn:
            row = await self._lookup(conn, attempt)
            return Progress(row["status"], row["cleanup"])

    async def cancel(self, attempt: Attempt) -> None:
        async with self.engine.begin() as conn:
            row = await self._lookup(conn, attempt)
            if row["revoked_at"] is None:
                await terminal(conn, row, "cancelled")

    async def revoke_batch(self, limit: int = 32) -> None:
        """Fence work on this deployment after the operator freezes all dispatchers."""
        async with self.engine.begin() as conn:
            await execute(
                conn, "SELECT pg_advisory_xact_lock(hashtextextended(:d,0))", d=self.deployment
            )
            rows = await many(
                conn,
                """SELECT correlation_id FROM codex_sandbox_runs
                WHERE deployment=:d AND revoked_at IS NULL
                ORDER BY created_at, correlation_id LIMIT :limit FOR UPDATE SKIP LOCKED""",
                d=self.deployment,
                limit=limit,
            )
            for row in rows:
                await terminal(conn, row, "cancelled")

    async def outstanding(self) -> int:
        """An unknown cleanup still owns its quota and blocks a clean cutover."""
        async with self.engine.connect() as conn:
            row = await one(
                conn,
                """SELECT count(*) AS n FROM codex_sandbox_runs
                WHERE deployment=:d AND cleanup <> 'verified'""",
                d=self.deployment,
            )
            return row["n"]

    async def dequeue(self, image: str, policy: str, attempt: Attempt | None = None) -> dict | None:
        """Serialize admission per deployment. Commit create intent before returning."""
        async with self.engine.begin() as conn:
            await execute(
                conn, "SELECT pg_advisory_xact_lock(hashtextextended(:d,0))", d=self.deployment
            )
            capacity = await one(
                conn,
                """SELECT count(*) AS used FROM codex_sandbox_runs
                WHERE deployment=:d AND cleanup IN ('pending','unknown')""",
                d=self.deployment,
            )
            if capacity["used"] >= self.max_active:
                return None
            return await one(
                conn,
                """
                UPDATE codex_sandbox_runs SET status='creating', cleanup='pending',
                    allocating_at=clock_timestamp(),
                    phase_ms=jsonb_build_object('queue_ms',
                        greatest(0,round(extract(epoch FROM (clock_timestamp()-created_at))*1000)::bigint)),
                    owner=:owner, epoch=epoch+1,
                    lease_until=least(deadline,clock_timestamp()+CAST(:lease AS interval))
                WHERE correlation_id=(SELECT correlation_id FROM codex_sandbox_runs
                    WHERE deployment=:d AND image=:image AND policy=:policy
                    AND status='queued' AND deadline>clock_timestamp()
                    AND (CAST(:execution AS uuid) IS NULL OR
                         (execution_id=:execution AND attempt=:number AND fingerprint=:fingerprint))
                    ORDER BY created_at,correlation_id LIMIT 1 FOR UPDATE SKIP LOCKED)
                RETURNING *
            """,
                d=self.deployment,
                image=image,
                policy=policy,
                execution=attempt.execution_id if attempt else None,
                number=attempt.attempt if attempt else None,
                fingerprint=attempt.fingerprint if attempt else None,
                owner=uuid4(),
                lease=self.lease,
            )

    async def _locked(self, conn: AsyncConnection, claim: Claim) -> dict:
        row = await one(
            conn,
            """SELECT * FROM codex_sandbox_runs WHERE correlation_id=:id
            AND deployment=:d AND owner=:owner AND epoch=:epoch FOR UPDATE""",
            id=claim.correlation_id,
            d=self.deployment,
            owner=claim.owner,
            epoch=claim.epoch,
        )
        if not row or not await one(
            conn, "SELECT 1 WHERE clock_timestamp()<:until", until=row["lease_until"]
        ):
            raise DomainError("codex_lease_lost", 409)
        return row

    async def heartbeat(self, claim: Claim) -> None:
        async with self.engine.begin() as conn:
            row = await self._locked(conn, claim)
            if row["revoked_at"] is not None:
                raise DomainError("codex_revoked", 409)
            if not await publication_allowed(conn, row):
                await terminal(conn, row, "cancelled")
            else:
                await execute(
                    conn,
                    """UPDATE codex_sandbox_runs SET
                    lease_until=least(deadline,clock_timestamp()+CAST(:lease AS interval))
                    WHERE correlation_id=:id""",
                    lease=self.lease,
                    id=claim.correlation_id,
                )

                return
        raise DomainError("codex_revoked", 409)

    async def bind(self, claim: Claim, handle: str) -> None:
        async with self.engine.begin() as conn:
            row = await self._locked(conn, claim)
            if row["status"] != "creating" or not handle:
                raise DomainError("codex_invalid_transition", 409)
            await execute(
                conn,
                """UPDATE codex_sandbox_runs SET handle=:handle,status='ready',
                phase_ms=phase_ms || jsonb_strip_nulls(jsonb_build_object('allocation_ms',
                    CASE WHEN allocating_at IS NOT NULL THEN
                    greatest(0,round(extract(epoch FROM (clock_timestamp()-allocating_at))*1000)::bigint) END))
                WHERE correlation_id=:id""",
                handle=handle,
                id=claim.correlation_id,
            )

    async def mark_ready(self, claim: Claim, input_ms: int, engine_ms: int) -> None:
        async with self.engine.begin() as conn:
            await self._locked(conn, claim)
            await execute(
                conn,
                """UPDATE codex_sandbox_runs SET phase_ms=CAST(:data AS jsonb)||phase_ms
                WHERE correlation_id=:id AND status='running' AND revoked_at IS NULL""",
                data=json.dumps({"input_ms": input_ms, "engine_ms": engine_ms}),
                id=claim.correlation_id,
            )

    async def command(self, claim: Claim) -> dict:
        async with self.engine.begin() as conn:
            row = await self._locked(conn, claim)
            if row["status"] != "ready":
                raise DomainError("codex_invalid_transition", 409)
            return await one(
                conn,
                """UPDATE codex_sandbox_runs SET status='running',
                command_at=clock_timestamp() WHERE correlation_id=:id RETURNING *""",
                id=claim.correlation_id,
            )

    async def finish(
        self, claim: Claim, outcome: Outcome, publish: Publication | None = None
    ) -> list[dict]:
        async with self.engine.begin() as conn:
            row = await self._locked(conn, claim)
            if (
                outcome not in ("failed", "uncertain", "succeeded")
                or (outcome == "succeeded" and row["status"] != "running")
                or row["revoked_at"] is not None
            ):
                raise DomainError("codex_invalid_transition", 409)
            if outcome == "succeeded" and not await publication_allowed(conn, row):
                await terminal(conn, row, "cancelled")
            else:
                refs = []
                if publish and outcome == "succeeded":
                    refs = await publish(conn, row)
                    if not await publication_allowed(conn, row):
                        raise DomainError("codex_revoked", 409)
                await terminal(conn, row, outcome)
                return refs
        raise DomainError("codex_revoked", 409)

    async def recover(self, limit: int = 32) -> list[dict]:
        """Fence abandoned owners. Never re-dispatch a possibly executed command."""
        async with self.engine.begin() as conn:
            rows = await many(
                conn,
                """
                SELECT *,deadline<=clock_timestamp() AS expired FROM codex_sandbox_runs
                WHERE deployment=:d AND cleanup<>'verified' AND
                    ((status='queued' AND deadline<=clock_timestamp()) OR
                    (status<>'queued' AND (lease_until IS NULL OR lease_until<=clock_timestamp())))
                ORDER BY lease_until NULLS FIRST,deadline LIMIT :limit FOR UPDATE SKIP LOCKED
            """,
                d=self.deployment,
                limit=limit,
            )
            work = []
            for row in rows:
                if row["revoked_at"] is None:
                    await terminal(conn, row, "timed_out" if row["expired"] else "uncertain")
                if row["status"] != "queued":
                    work.append(
                        await one(
                            conn,
                            """UPDATE codex_sandbox_runs
                        SET epoch=epoch+1,owner=:owner,
                        lease_until=clock_timestamp()+CAST(:lease AS interval)
                        WHERE correlation_id=:id RETURNING *""",
                            owner=uuid4(),
                            lease=self.lease,
                            id=row["correlation_id"],
                        )
                    )
            return work

    async def adopt_for_cleanup(self, claim: Claim, handle: str) -> None:
        async with self.engine.begin() as conn:
            row = await self._locked(conn, claim)
            if row["revoked_at"] is None or row["handle"] is not None:
                raise DomainError("codex_invalid_transition", 409)
            await execute(
                conn,
                """UPDATE codex_sandbox_runs SET handle=:handle
                WHERE correlation_id=:id""",
                handle=handle,
                id=claim.correlation_id,
            )

    async def cleaned(self, claim: Claim, verified: bool) -> None:
        async with self.engine.begin() as conn:
            row = await self._locked(conn, claim)
            if row["revoked_at"] is None:
                raise DomainError("codex_invalid_transition", 409)
            await execute(
                conn,
                """UPDATE codex_sandbox_runs SET cleanup=:cleanup,
                owner=NULL,lease_until=CASE WHEN :verified THEN NULL
                ELSE clock_timestamp()+interval '5 seconds' END WHERE correlation_id=:id""",
                cleanup="verified" if verified else "unknown",
                verified=verified,
                id=claim.correlation_id,
            )
