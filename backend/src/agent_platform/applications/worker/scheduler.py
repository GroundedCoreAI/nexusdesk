"""Production scheduler entry point. No API server or runtime executor is started."""

import asyncio
import signal
import sys
import time
from pathlib import Path
from tempfile import gettempdir

from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

# Container-local progress. Another replica's shared role heartbeat cannot mask a stuck process.
_PROGRESS = Path(gettempdir()) / "nexusdesk-scheduler-ready"


async def _mark_ready() -> None:
    await asyncio.to_thread(_PROGRESS.touch)


def healthy(settings: Settings) -> bool:
    try:
        age = time.time() - _PROGRESS.stat().st_mtime
    except OSError:
        return False
    return age <= max(
        settings.monitor_worker_heartbeat_timeout_seconds, 3 * settings.scheduler_poll_seconds
    )


async def main(settings: Settings | None = None) -> None:
    settings = settings or Settings()
    if settings.embedded_worker:
        raise RuntimeError("Standalone scheduler requires AGENT_EMBEDDED_WORKER=false")
    await asyncio.to_thread(_PROGRESS.unlink, missing_ok=True)
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    assert task is not None
    loop.add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        if not settings.task_automation_enabled:
            # Keep the default-off service healthy without connecting or claiming work.
            while True:
                await _mark_ready()
                await asyncio.sleep(settings.scheduler_poll_seconds)
        from agent_platform.applications.customer_service.runtime_composition import (
            runtime_services,
        )
        from agent_platform.applications.platform_runtime.scheduler import build_scheduler_worker
        from agent_platform.applications.platform_runtime.worker_heartbeat import start_heartbeat

        async with runtime_services(settings) as services:
            worker = build_scheduler_worker(services.groups.business, settings, services.listener)
            beat = start_heartbeat(services.groups.runtime.engine, "scheduler")
            try:
                await worker.serve(_mark_ready)
            finally:
                worker.stop()
                beat.cancel()
                await asyncio.gather(beat, return_exceptions=True)
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
        await asyncio.to_thread(_PROGRESS.unlink, missing_ok=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--healthcheck"]:
        sys.exit(0 if healthy(Settings()) else 1)
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
