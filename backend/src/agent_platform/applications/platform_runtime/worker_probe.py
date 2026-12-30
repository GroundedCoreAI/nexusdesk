"""Probe Codex in the environment that actually claims runtime jobs."""

import asyncio
import logging
import socket
from datetime import UTC, datetime

from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications.platform_runtime.worker_heartbeat import BEAT_SECONDS
from agent_platform.core_platform.platform_services.persistence.store import execute, many
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    Settings,
)

logger = logging.getLogger(__name__)
VERIFIED_STATUS = "opensandbox_verified"


async def probe_runtime(settings: Settings) -> tuple[str, str | None]:
    from uuid import uuid4

    from .sandbox_deployment import qualified_client, verify_listeners

    client = qualified_client(settings)
    if client is None:
        return "configuration_required", None
    try:
        async with asyncio.timeout(8):
            page = await client.search(uuid4(), 1)
            await verify_listeners(settings, client)
            if page.total or page.handles or page.more or page.number != 1:
                return "probe_failed", None
    except Exception:  # noqa: BLE001 - suppress sensitive transport details
        return "probe_failed", None
    return VERIFIED_STATUS, "0.177.0"


async def _report(engine, worker_id, settings) -> None:
    host = socket.gethostname()
    loop = asyncio.get_running_loop()
    next_probe = 0.0
    while True:
        if loop.time() >= next_probe:
            status, version = await probe_runtime(settings)
            verified = status == VERIFIED_STATUS and validation_enabled(
                settings, settings.tenant_id
            )
            checked_at = datetime.now(UTC)
            next_probe = loop.time() + 60
        try:
            async with engine.begin() as conn:
                await execute(
                    conn,
                    """
                    INSERT INTO runtime_worker_probes
                        (worker_id, tenant_id, host, status, version, checked_at, beat_at,app_server_verified)
                    VALUES (:worker_id, :tenant_id, :host, :status, :version, :checked_at, now(),:verified)
                    ON CONFLICT (worker_id) DO UPDATE SET
                        app_server_verified=EXCLUDED.app_server_verified,status = EXCLUDED.status, version = EXCLUDED.version,
                        checked_at = EXCLUDED.checked_at, beat_at = now()
                """,
                    worker_id=worker_id,
                    tenant_id=settings.tenant_id,
                    host=host,
                    status=status,
                    version=version,
                    verified=verified,
                    checked_at=checked_at,
                )
                await execute(
                    conn,
                    """
                    DELETE FROM runtime_worker_probes
                    WHERE tenant_id = :tenant_id AND beat_at < now() - interval '1 day'
                """,
                    tenant_id=settings.tenant_id,
                )
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("Runtime worker probe report skipped (%s)", type(exc).__name__)
        await asyncio.sleep(BEAT_SECONDS)


async def serve_runtime_worker(worker, engine, settings) -> None:
    reporter = asyncio.create_task(_report(engine, worker.owner, settings))
    try:
        await worker.serve()
    finally:
        reporter.cancel()
        await asyncio.gather(reporter, return_exceptions=True)


async def runtime_worker_probes(engine, tenant_id: str) -> list[dict]:
    async with engine.connect() as conn:
        return await many(
            conn,
            """
            SELECT worker_id, host, status, version, checked_at,
                   beat_at > now() - interval '45 seconds' AS online
            FROM runtime_worker_probes
            WHERE tenant_id = :tenant_id AND beat_at > now() - interval '1 day'
            ORDER BY beat_at DESC LIMIT 100
        """,
            tenant_id=tenant_id,
        )


async def has_verified_runtime_worker(engine, tenant_id: str) -> bool:
    """Unpinned queues require every live worker to support remote execution."""
    async with engine.connect() as conn:
        return await verified_on_connection(conn, tenant_id)


async def verified_on_connection(conn, tenant_id: str) -> bool:
    rows = await many(
        conn,
        """
            SELECT bool_and(status=:status AND version='0.177.0' AND checked_at>now()-interval '90 seconds') AS ready FROM runtime_worker_probes
            WHERE tenant_id = :tenant_id
              AND beat_at > now() - interval '45 seconds'
        """,
        tenant_id=tenant_id,
        status=VERIFIED_STATUS,
    )
    return bool(rows and rows[0]["ready"])


def validation_enabled(settings, tenant: str) -> bool:
    from .sandbox_deployment import validation_tenants

    return (
        settings.opensandbox_app_server_enabled
        and settings.opensandbox_codex_enabled
        and tenant in validation_tenants(settings)
        and "0.177.0" in settings.codex_allowed_versions
    )


async def validation_workers_ready(engine, settings, tenant: str) -> bool:
    if not validation_enabled(settings, tenant):
        return False
    async with engine.connect() as conn:
        return await validation_on_connection(conn, settings, tenant)


async def validation_on_connection(conn, settings, tenant: str) -> bool:
    if not validation_enabled(settings, tenant):
        return False
    # The queue has no protocol affinity. Every live worker must be ready.
    rows = await many(
        conn,
        """SELECT bool_and(checked_at>now()-interval '90 seconds' AND app_server_verified AND status=:status AND version='0.177.0') AS ready
        FROM runtime_worker_probes WHERE tenant_id=:tenant AND beat_at>now()-interval '45 seconds'""",
        status=VERIFIED_STATUS,
        tenant=tenant,
    )
    return bool(rows and rows[0]["ready"])
