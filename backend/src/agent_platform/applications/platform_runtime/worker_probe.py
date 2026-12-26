"""Probe Codex in the environment that actually claims runtime jobs."""

import asyncio
import hashlib
import logging
import platform
import re
import shutil
import socket
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications.platform_runtime.worker_heartbeat import BEAT_SECONDS
from agent_platform.core_platform.agent_execution.workspace.execution_workdir import (
    private_workdir_supported,
)
from agent_platform.core_platform.platform_services.persistence.store import execute, many
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    CODEX_CLI_MIN_MEMORY_BYTES,
    Settings,
)

logger = logging.getLogger(__name__)
VERSION = re.compile(r"\bcodex(?:-cli)?\s+(\d+\.\d+\.\d+(?:[-+][\w.-]+)?)\b")
# The one status that also answers "can anything run here": the query in
# ``has_verified_runtime_worker`` and the reporter must never drift apart.
VERIFIED_STATUS = "cli_verified"


def _detected_cli() -> str | None:
    native = shutil.which("codex.exe") if platform.system() == "Windows" else shutil.which("codex")
    if native:
        return native
    shim = shutil.which("codex.cmd") or shutil.which("codex.ps1")
    if not shim or platform.system() != "Windows":
        return shim
    target = {
        "amd64": ("x86_64", "win32-x64"),
        "x86_64": ("x86_64", "win32-x64"),
        "arm64": ("aarch64", "win32-arm64"),
        "aarch64": ("aarch64", "win32-arm64"),
    }.get(platform.machine().lower())
    if target is None:
        return shim
    arch, package = target
    vendor_path = Path("vendor") / f"{arch}-pc-windows-msvc"
    packages = Path(shim).parent / "node_modules" / "@openai"
    for root in (
        packages / "codex" / "node_modules" / "@openai" / f"codex-{package}",
        packages / f"codex-{package}",
        packages / "codex",
    ):
        for directory in ("bin", "codex"):
            binary = root / vendor_path / directory / "codex.exe"
            if binary.is_file():
                return str(binary)
    return shim


async def _cli_output(path: str, *args: str) -> str:
    result = await asyncio.to_thread(
        subprocess.run,
        [path, *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=5,
        check=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


async def probe_codex(settings) -> tuple[str, str | None]:
    configured = settings.codex_cli_executable_path
    path = configured or _detected_cli()
    if not path:
        return "missing", None
    # The runtime launches a binary directly. Avoid shell wrappers in the probe.
    if path.lower().endswith((".bat", ".cmd", ".ps1")):
        return "unsupported_launcher", None
    try:
        output = await _cli_output(path, "--version")
        match = VERSION.search(output)
        if match is None:
            return "probe_failed", None
        version = match[1]
        help_text = await _cli_output(path, "exec", "--help")
    except (OSError, subprocess.SubprocessError):
        return "probe_failed", None
    if "--ephemeral" not in help_text:
        return "incompatible", version
    if not configured or not settings.codex_allowed_versions:
        return "configuration_required", version
    if version not in settings.codex_allowed_versions:
        return "incompatible", version
    return VERIFIED_STATUS, version


async def local_codex_defaults(settings: Settings) -> Settings:
    """Resolve missing local defaults before building the host and adapter registry."""
    if settings.environment != "development" or not settings.embedded_worker:
        return settings
    fields = settings.model_fields_set
    path = settings.codex_cli_executable_path or _detected_cli()
    if not path or not Path(path).is_absolute():
        return settings
    updates = {"codex_cli_executable_path": path}
    if not settings.execution_runtime_host_id:
        digest = hashlib.sha256(socket.gethostname().encode()).hexdigest()[:16]
        updates["execution_runtime_host_id"] = f"local-{digest}"
    if "execution_resource_memory_bytes" not in fields:
        updates["execution_resource_memory_bytes"] = max(
            settings.execution_resource_memory_bytes, CODEX_CLI_MIN_MEMORY_BYTES
        )
    elif settings.execution_resource_memory_bytes < CODEX_CLI_MIN_MEMORY_BYTES:
        return settings
    if "codex_trusted_tenants" not in fields:
        updates["codex_trusted_tenants"] = (settings.tenant_id,)
    if "codex_allowed_versions" not in fields:
        status, version = await probe_codex(settings.model_copy(update=updates))
        if status != "configuration_required" or not version:
            return settings
        updates["codex_allowed_versions"] = (version,)
    return Settings.model_validate({**settings.model_dump(), **updates})


async def probe_runtime(settings: Settings) -> tuple[str, str | None]:
    status, version = await probe_codex(settings)
    if status == VERIFIED_STATUS and not private_workdir_supported():
        return "unsupported_workdir", version
    return status, version


async def _report(engine, worker_id, settings) -> None:
    host = socket.gethostname()
    loop = asyncio.get_running_loop()
    next_probe = 0.0
    while True:
        if loop.time() >= next_probe:
            status, version = await probe_runtime(settings)
            verified = False
            if (
                status == VERIFIED_STATUS
                and version == "0.177.0"
                and settings.environment == "development"
                and settings.tenant_id in settings.codex_validation_tenants
                and settings.tenant_id in settings.codex_trusted_tenants
            ):
                try:
                    help_text = await _cli_output(
                        settings.codex_cli_executable_path, "app-server", "--help"
                    )
                    verified = "--listen" in help_text and "stdio://" in help_text
                except (OSError, subprocess.SubprocessError):
                    logger.warning("App Server probe failed")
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
    """Whether any live worker in this tenant reports a usable, allowed CLI.

    ``cli_verified`` is not a deploy-time claim: ``probe_codex`` only writes it
    after running ``--version``, checking that ``exec --help`` still exposes
    ``--ephemeral``, and matching the reported version against the worker's own
    allowlist. So this row is the observation the deployment gate can only
    assert, which is why the console asks it instead of trusting a switch.

    The window matches ``runtime_worker_probes`` so one staleness rule governs
    both the diagnostic table and the availability answer. A miss is not an
    error: a worker that has never started, or one idle past the window, simply
    means "nothing is able to act right now".
    """
    async with engine.connect() as conn:
        return await verified_on_connection(conn, tenant_id)


async def verified_on_connection(conn, tenant_id: str) -> bool:
    rows = await many(
        conn,
        """
            SELECT 1 AS present FROM runtime_worker_probes
            WHERE tenant_id = :tenant_id AND status = :status
              AND beat_at > now() - interval '45 seconds'
            LIMIT 1
        """,
        tenant_id=tenant_id,
        status=VERIFIED_STATUS,
    )
    return bool(rows)


def validation_enabled(settings, tenant: str) -> bool:
    return (
        settings.environment == "development"
        and tenant in settings.codex_validation_tenants
        and tenant in settings.codex_trusted_tenants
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
        """SELECT bool_and(app_server_verified AND status=:status AND version='0.177.0') AS ready
        FROM runtime_worker_probes WHERE tenant_id=:tenant AND beat_at>now()-interval '45 seconds'""",
        status=VERIFIED_STATUS,
        tenant=tenant,
    )
    return bool(rows and rows[0]["ready"])
