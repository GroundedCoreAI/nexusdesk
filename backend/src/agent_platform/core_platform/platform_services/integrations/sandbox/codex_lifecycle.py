"""Line B worker. Only trusted, deployment-bound clients may supply observations."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

from .codex_runs import Attempt, Claim, CodexRuns, Publication

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Limits:
    cpu: int = 2
    memory_mib: int = 2048
    processes: int = 128
    disk_mib: int = 2048
    output_bytes: int = 65536
    lifetime: timedelta = timedelta(seconds=180)


@dataclass(frozen=True)
class Instance:
    handle: str
    correlation_id: UUID
    deployment: str
    image: str
    policy: str
    limits: Limits
    created_at: datetime
    expires_at: datetime
    healthy: bool


@dataclass(frozen=True)
class Page:
    number: int
    total: int
    handles: tuple[str, ...]
    more: bool


class LifecycleClient(Protocol):
    """The adapter must enforce limits before startup and independently verify them.
    Missing evidence raises an error. Only authoritative not-found maps to None.
    """

    deployment: str
    image: str
    policy: str

    async def create(self, correlation: UUID, limits: Limits, deadline: datetime) -> str: ...
    async def search(self, correlation: UUID, page: int) -> Page: ...
    async def inspect(self, handle: str) -> Instance | None: ...
    async def interrupt(self, handle: str) -> None: ...
    async def destroy(self, handle: str) -> None: ...


class Command(Protocol):
    async def __call__(
        self, handle: str, claim: Claim, deadline: datetime, output_bytes: int
    ) -> Publication | None: ...


async def unique_handle(client: LifecycleClient, correlation: UUID) -> str | None:
    seen = set()
    total = None
    for number in range(1, 101):
        page = await client.search(correlation, number)
        if page.number != number or total not in (None, page.total):
            raise ValueError("inconsistent pages")
        total = page.total
        for handle in page.handles:
            if not handle or handle in seen:
                raise ValueError("invalid handle")
            seen.add(handle)
        if not page.more:
            if total != len(seen) or total > 1:
                raise ValueError("ambiguous correlation")
            return seen.pop() if seen else None
    raise ValueError("incomplete listing")


def matches(row: dict, instance: Instance, handle: str) -> bool:
    return (
        instance.handle == handle
        and instance.correlation_id == row["correlation_id"]
        and instance.deployment == row["deployment"]
        and instance.image == row["image"]
        and instance.policy == row["policy"]
        and instance.limits == Limits()
        and timedelta(0) < instance.expires_at - instance.created_at <= instance.limits.lifetime
    )


def remaining(row: dict) -> float:
    seconds = (row["deadline"] - datetime.now(UTC)).total_seconds()
    if seconds <= 0:
        raise TimeoutError
    return seconds


class CodexWorker:
    """One tick per admission. Run reconcile independently even during rollback."""

    def __init__(
        self,
        engine: AsyncEngine,
        settings: Settings,
        client: LifecycleClient,
        *,
        admissions: bool = False,
    ) -> None:
        self.client = client
        self.runs = CodexRuns(engine, client.deployment, settings.opensandbox_codex_max_active)
        self.admissions = admissions
        self.image = settings.opensandbox_codex_image

    def _qualified(self, image: str, policy: str) -> bool:
        return (
            self.admissions
            and self.image == image == self.client.image
            and self.client.policy == policy
            and self.client.deployment == self.runs.deployment
        )

    async def enqueue(self, attempt: Attempt) -> None:
        if not self._qualified(attempt.image, attempt.policy):
            raise DomainError("codex_not_qualified", 503)
        await self.runs.submit(attempt)

    async def allocate(self, attempt: Attempt | None = None) -> Claim | None:
        if not self._qualified(self.client.image, self.client.policy):
            return None
        row = await self.runs.dequeue(self.image, self.client.policy, attempt)
        if not row:
            return None
        claim = Claim.from_row(row)
        try:
            if not self._qualified(row["image"], row["policy"]):
                raise DomainError("codex_not_qualified", 503)
            await self.runs.heartbeat(claim)
            async with asyncio.timeout(min(20, remaining(row))):
                try:
                    receipt = await self.client.create(
                        claim.correlation_id, Limits(), row["deadline"]
                    )
                except (TimeoutError, OSError):
                    receipt = None
                handle = await unique_handle(self.client, claim.correlation_id)
                if not handle or (receipt is not None and receipt != handle):
                    raise ValueError("ambiguous")
                info = await self.client.inspect(handle)
                if (
                    not info
                    or not matches(row, info, handle)
                    or not info.healthy
                    or (info.expires_at < row["deadline"] or info.created_at > datetime.now(UTC))
                ):
                    raise ValueError("unverified")
            await self.runs.bind(claim, handle)
            return claim
        except (TimeoutError, OSError, ValueError, IntegrityError, DomainError):
            await self._uncertain(claim)
            return None

    async def _uncertain(self, claim: Claim) -> None:
        try:
            await self.runs.finish(claim, "uncertain")
        except DomainError as exc:
            if exc.code != "codex_lease_lost":
                raise
        await self.reconcile()

    async def execute(self, claim: Claim, command: Command) -> list[dict] | None:
        """Persist intent first. The callback must never publish an outcome itself."""
        if not self.admissions:
            raise DomainError("codex_not_qualified", 503)
        row = await self.runs.command(claim)
        try:
            async with asyncio.timeout(remaining(row)):
                if not self._qualified(row["image"], row["policy"]):
                    raise ValueError("unqualified")
                info = await self.client.inspect(row["handle"])
                if (
                    not info
                    or not matches(row, info, row["handle"])
                    or not info.healthy
                    or (info.expires_at < row["deadline"])
                ):
                    raise ValueError("unverified")
                await self.runs.heartbeat(claim)
                task = asyncio.create_task(
                    command(row["handle"], claim, row["deadline"], info.limits.output_bytes)
                )
                try:
                    while not task.done():
                        done, _ = await asyncio.wait(
                            {task}, timeout=self.runs.lease.total_seconds() / 3
                        )
                        if not done:
                            await self.runs.heartbeat(claim)
                    publish = await task
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                refs = await self.runs.finish(claim, "succeeded", publish)
        except (TimeoutError, OSError, ValueError):
            await self._uncertain(claim)
            return None
        except Exception:
            await self._uncertain(claim)
            raise
        await self.reconcile()
        return refs

    async def cancel(self, attempt: Attempt) -> None:
        await self.runs.cancel(attempt)
        await self.reconcile()

    async def drain(self) -> int:
        """One bounded rollback pass. Keep this client alive until zero outstanding.

        Freeze admissions on *all* replicas before calling. No automatic activation
        or migration reversal is authorized by this local reservation count.
        """
        if self.admissions:
            raise DomainError("admissions_active", 409)
        if self.client.deployment != self.runs.deployment:
            raise DomainError("codex_attempt_conflict", 409)
        await self.runs.revoke_batch()
        await self.reconcile()
        return await self.runs.outstanding()

    async def recovery_loop(self, stop: asyncio.Event) -> None:
        """Start with the original deployment client, even when admissions are disabled."""
        while not stop.is_set():
            await self.reconcile()
            try:
                async with asyncio.timeout(1):
                    await stop.wait()
            except TimeoutError:
                continue

    async def reconcile(self) -> None:
        rows = await self.runs.recover()
        await asyncio.gather(*(self._cleanup(row) for row in rows))

    async def _cleanup(self, row: dict) -> None:
        claim = Claim.from_row(row)
        verified = False
        try:
            async with asyncio.timeout(8):
                verified = await self._destroy(row)
        except (TimeoutError, OSError, ValueError, IntegrityError):
            pass
        if not verified:
            log.warning("Codex cleanup unknown correlation=%s", claim.correlation_id)
        await self.runs.cleaned(claim, verified)

    async def _destroy(self, row: dict) -> bool:
        if row["deployment"] != self.client.deployment:
            return False
        handle = await unique_handle(self.client, row["correlation_id"])
        if not handle:
            # A listing alone never proves absence, especially after a lost create.
            return bool(row["handle"] and await self.client.inspect(row["handle"]) is None)
        if row["handle"] and handle != row["handle"]:
            return False
        info = await self.client.inspect(handle)
        if not info or not matches(row, info, handle):
            return False
        if not row["handle"]:
            await self.runs.adopt_for_cleanup(Claim.from_row(row), handle)
        if row["command_at"] and row["status"] != "succeeded":
            try:
                async with asyncio.timeout(2):
                    await self.client.interrupt(handle)
            except (TimeoutError, OSError):
                pass
        try:
            async with asyncio.timeout(3):
                await self.client.destroy(handle)
        except (TimeoutError, OSError):
            pass
        # Require both management views after a potentially lost destroy receipt.
        # Preserve the capacity reservation while either view is unavailable.
        return (
            await self.client.inspect(handle) is None
            and await unique_handle(self.client, row["correlation_id"]) is None
        )
