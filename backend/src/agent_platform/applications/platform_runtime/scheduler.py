"""One scheduling loop for embedded and standalone deployments."""

import asyncio
import logging
import socket
from collections.abc import Awaitable, Callable

import asyncpg
from sqlalchemy.exc import SQLAlchemyError

from agent_platform.business_capabilities.task_automation import service
from agent_platform.core_platform.agent_runtime.notify import Listener
from agent_platform.core_platform.platform_services.persistence.store import DomainError, execute
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

from . import task_automation
from .service_groups import BusinessCapabilityServices

logger = logging.getLogger(__name__)


class SchedulerWorker:
    def __init__(
        self, services: BusinessCapabilityServices, settings: Settings, listener: Listener
    ) -> None:
        self.services = services
        self.settings = settings
        self.listener = listener
        self.stopping = asyncio.Event()
        self.wakeup = asyncio.Event()
        self._connection: asyncpg.Connection | None = None

    def stop(self) -> None:
        self.stopping.set()
        self.wakeup.set()

    def _wake(self, _payload: str) -> None:
        self.wakeup.set()

    def _lost(self, _connection: asyncpg.Connection) -> None:
        self.wakeup.set()

    async def _listen(self) -> None:
        # on() is idempotent and reattaches all channels after a connection loss.
        # A slow LISTEN connection must not prevent durable scans through the pool.
        try:
            async with asyncio.timeout(2):
                await self.listener.on(service.WORK_CHANNEL, self._wake)
            conn = self.listener.conn
            if conn is not None and not conn.is_closed() and conn is not self._connection:
                conn.add_termination_listener(self._lost)
                self._connection = conn
        except (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
            logger.warning("Scheduler listener unavailable (%s)", type(exc).__name__)

    async def scan(self) -> float:
        await task_automation.poll(self.services, self.settings)
        # A process heartbeat alone cannot prove that the queue is making progress.
        # Normal heartbeats preserve detail, and scan completion preserves beat_at.
        async with self.services.agents.engine.begin() as c:
            await execute(
                c,
                """INSERT INTO worker_heartbeats(worker_id,host,started_at,beat_at,detail)
                VALUES ('scheduler',:host,now(),now(),jsonb_build_object('last_scan_at',now()))
                ON CONFLICT (worker_id) DO UPDATE SET detail=worker_heartbeats.detail || excluded.detail""",
                host=socket.gethostname(),
            )
            return await service.next_delay(c, self.settings.scheduler_poll_seconds)

    async def serve(self, on_success: Callable[[], Awaitable[None]] | None = None) -> None:
        if not self.settings.task_automation_enabled:
            return
        try:
            while not self.stopping.is_set():
                # Clear only BEFORE reading durable state. A concurrent commit during
                # the scan or the transition to sleep must force another iteration.
                self.wakeup.clear()
                await self._listen()
                if self.stopping.is_set():
                    break
                delay = self.settings.scheduler_poll_seconds
                try:
                    delay = await self.scan()
                    deadline = asyncio.get_running_loop().time() + delay
                    if on_success:
                        await on_success()
                    delay = max(0.0, deadline - asyncio.get_running_loop().time())
                except (SQLAlchemyError, DomainError, ValueError, TimeoutError, OSError) as exc:
                    logger.warning("Scheduler scan failed (%s)", type(exc).__name__)
                try:
                    await asyncio.wait_for(self.wakeup.wait(), timeout=delay)
                except TimeoutError:
                    pass
        finally:
            if self._connection is not None and not self._connection.is_closed():
                self._connection.remove_termination_listener(self._lost)
            await self.listener.off(service.WORK_CHANNEL, self._wake)


def build_scheduler_worker(
    services: BusinessCapabilityServices, settings: Settings, listener: Listener
) -> SchedulerWorker:
    return SchedulerWorker(services, settings, listener)


def embedded_scheduler_worker(
    services: BusinessCapabilityServices, settings: Settings, listener: Listener
) -> SchedulerWorker | None:
    if not settings.embedded_worker or not settings.task_automation_enabled:
        return None
    return build_scheduler_worker(services, settings, listener)
