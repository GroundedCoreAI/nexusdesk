"""Materialize scheduled occurrences and drain ready work in bounded batches."""

from agent_platform.business_capabilities.task_automation import service
from agent_platform.core_platform.platform_services.persistence.store import one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

from . import automation_dispatcher
from .service_groups import BusinessCapabilityServices


async def poll(services: BusinessCapabilityServices, settings: Settings) -> None:
    if not settings.task_automation_enabled:
        return
    engine = services.agents.engine
    batch = settings.scheduler_batch_size
    async with engine.begin() as c:
        clock = await one(c, "SELECT now() AS instant")
        await service.tick(c, clock["instant"], batch)
        ready = await one(
            c,
            """SELECT 1 FROM task_plan_heads WHERE retry_at<=now() LIMIT 1""",
        )
    if ready:
        for _ in range(batch):
            if not await automation_dispatcher.dispatch_next(services, settings):
                break
