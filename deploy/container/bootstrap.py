"""Container initialization. Never print connection strings or credentials."""

import asyncio
import os
import secrets
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from agent_platform.applications.local_tls import ensure_certificate
from agent_platform.core_platform.platform_services.identity.local_admin import (
    hash_password,
    seed_default_admin,
    verify_password,
)
from agent_platform.core_platform.platform_services.persistence.database import (
    create_engine,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    Settings,
)
from agent_platform.core_platform.platform_services.secrets.vault import CredentialVault
from sqlalchemy import text


def local_token(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            os.chmod(path, 0o600)
            stream.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    value = path.read_text(encoding="utf-8").strip()
    if len(value) < 32 or any(
        c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
        for c in value
    ):
        raise RuntimeError("Invalid local access token file")
    return value


def validate_production(settings):
    if (
        settings.environment != "production"
        or settings.quickstart_mode
        or settings.embedded_worker
    ):
        raise RuntimeError(
            "Production requires production environment and separate workers"
        )
    if settings.channel_worker_embedded:
        raise RuntimeError(
            "Production requires the standalone channel worker; "
            "leave AGENT_EMBEDDED_CHANNEL_WORKER unset or false"
        )
    for name in (
        "database_url",
        "api_token",
        "operator_api_token",
        "viewer_api_token",
        "model_name",
        "model_api_key",
        "milvus_token",
        "knowledge_s3_access_key",
        "knowledge_s3_secret_key",
    ):
        value = getattr(settings, name)
        value = (
            value.get_secret_value() if hasattr(value, "get_secret_value") else value
        )
        if value and "REPLACE" in str(value):
            raise RuntimeError("Replace deployment placeholders before starting")
    if settings.model_backend == "demo":
        raise RuntimeError("Production deployment must not use the demo default model")
    if not settings.require_password_change:
        # Quickstart turns this off so its shared demo account signs straight in.
        # Production must never inherit that, or the seeded default stays valid.
        raise RuntimeError(
            "Production must require the first-login password change"
        )


async def wait_database(settings):
    engine = create_engine(settings)
    try:
        for attempt in range(30):
            try:
                async with engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
                return
            except Exception:  # noqa: BLE001 -- bounded startup retry, credentials never logged
                if attempt == 29:
                    raise RuntimeError(
                        "Database connection failed; check deployment configuration"
                    ) from None
                await asyncio.sleep(2)
    finally:
        await engine.dispose()


EXECUTION_KEY_BYTES = 32


def ensure_execution_credential_key(existing_credentials, key_file):
    """Create the execution installation key when the deployment has none.

    The runtime vault reads this file as raw HKDF input and deliberately never
    creates it (02 FR-1/FR-11): a missing key must fail closed instead of being
    invented behind an operator's back at request time. Deployment initialization
    is the one place allowed to mint it, exactly as ``CredentialVault(create=True)``
    does for master.key, so a fresh deployment can store its first execution
    credential without an undocumented manual step.

    An existing key is never replaced. Ciphertext written under a lost key is
    unrecoverable, so a deployment that already has credentials and no key is
    told to restore it rather than silently orphan every stored secret. An empty
    file carries no ciphertext either way and is treated as absent.

    Returns True only when this call created the key.
    """
    path = Path(key_file)
    try:
        current = path.read_bytes()
    except FileNotFoundError:
        current = b""
    except OSError:
        # Present but unreadable (permissions, or the path is a directory):
        # distinct from missing, and never something to overwrite.
        raise RuntimeError(
            "Execution credential key exists but is unreadable; fix its permissions before deployment"
        ) from None
    if current:
        return False
    if existing_credentials:
        raise RuntimeError(
            "Existing execution credentials require the original execution.key; restore it before deployment"
        )
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Atomic and non-replacing, mirroring CredentialVault: a concurrent
    # bootstrap that wins the link must leave one agreed key, not half of each.
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".execution-key-")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(secrets.token_bytes(EXECUTION_KEY_BYTES))
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        try:
            os.link(temporary, path)
        except FileExistsError:
            # An empty file left by an aborted initialization still occupies the
            # path. Replacing it is safe -- it holds no ciphertext -- but a real
            # key written by a concurrent bootstrap must win instead.
            if path.stat().st_size:
                return False
            os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
    if len(path.read_bytes()) != EXECUTION_KEY_BYTES:
        raise RuntimeError("Execution credential key could not be written")
    return True


async def initialize_key(settings):
    engine = create_engine(settings)
    try:
        async with engine.connect() as connection:
            existing = await connection.scalar(
                text(
                    "SELECT (SELECT count(*) FROM gateway_credentials) + (SELECT count(*) FROM tool_credentials)"
                )
            )
            execution_credentials = await connection.scalar(
                text("SELECT count(*) FROM execution_credentials")
            )
        if existing and not settings.model_credential_key_file.exists():
            raise RuntimeError(
                "Existing encrypted credentials require the original master.key; restore it before deployment"
            )
        CredentialVault(settings.model_credential_key_file).cipher(create=True)
        if ensure_execution_credential_key(
            execution_credentials, settings.execution_credential_key_file
        ):
            print("Created the execution credential key.", flush=True)
    finally:
        await engine.dispose()


async def initialize_administrator(settings):
    engine = create_engine(settings)
    try:
        await seed_default_admin(engine, settings.tenant_id)
        initial_password = os.environ.get("AGENT_INITIAL_ADMIN_PASSWORD")
        if initial_password and not settings.quickstart_mode:
            async with engine.begin() as connection:
                parameters = {"tenant": settings.tenant_id}
                result = await connection.execute(
                    text("""
                        SELECT password_hash FROM local_admin_credentials
                        WHERE tenant_id = :tenant AND username = 'admin'
                              AND must_change_password
                        FOR UPDATE
                    """),
                    parameters,
                )
                current_hash = result.scalar_one_or_none()
                # Alembic can already have seeded the historical default.
                # Preserve an administrator's changed or generated password.
                if current_hash and verify_password("nexusdesk", current_hash):
                    password_hash = await asyncio.to_thread(
                        hash_password, initial_password, settings.password_policy
                    )
                    await connection.execute(
                        text("""
                            UPDATE local_admin_credentials SET password_hash = :password_hash
                            WHERE tenant_id = :tenant AND username = 'admin'
                        """),
                        {**parameters, "password_hash": password_hash},
                    )
    finally:
        await engine.dispose()


async def check_storage(settings):
    if settings.milvus_url:
        import httpx

        async with httpx.AsyncClient(trust_env=False, timeout=15) as client:
            response = await client.post(
                settings.milvus_url.rstrip("/") + "/v2/vectordb/collections/list",
                headers={
                    "Authorization": "Bearer "
                    + settings.milvus_token.get_secret_value()
                }
                if settings.milvus_token
                else {},
                json={},
            )
            response.raise_for_status()
            if response.json().get("code") != 0:
                raise RuntimeError("Milvus access check failed")
    if settings.knowledge_s3_bucket:
        import boto3
        from botocore.config import Config

        client = boto3.client(
            "s3",
            endpoint_url=settings.knowledge_s3_endpoint,
            aws_access_key_id=settings.knowledge_s3_access_key.get_secret_value()
            if settings.knowledge_s3_access_key
            else None,
            aws_secret_access_key=settings.knowledge_s3_secret_key.get_secret_value()
            if settings.knowledge_s3_secret_key
            else None,
            config=Config(
                connect_timeout=5,
                read_timeout=10,
                retries={"max_attempts": 1},
                s3={"addressing_style": "path"},
            ),
        )
        await asyncio.to_thread(client.head_bucket, Bucket=settings.knowledge_s3_bucket)


def render_nginx_config(settings):
    """Render the quickstart nginx config, including its TLS material.

    Quickstart serves HTTPS so that a browser reaching the demo over a LAN address
    gets a secure context; plain HTTP on a non-loopback host would not be one, and
    the console relies on secure-only APIs. See agent_platform.applications.local_tls.
    """
    certificate, key, authority = ensure_certificate(
        Path("/data/tls"), settings.tls_hosts
    )
    config = (
        Path("/app/deploy/nginx.conf.template")
        .read_text()
        .replace("__TLS_CERTIFICATE__", str(certificate))
        .replace("__TLS_KEY__", str(key))
    )
    target = Path("/tmp/nexusdesk-nginx.conf")
    target.write_text(config)
    target.chmod(0o600)
    return authority


async def initialize_base(settings: Settings, mode: str) -> None:
    """Run the mandatory initialization required by every deployment.

    This prepares only the database schema, the default administrator, the
    credential keys and, for ``migrate``, checks the configured storage.
    Demo datasets are never written here, and the legacy demo seeding
    commands have been removed.
    """
    await wait_database(settings)
    await asyncio.to_thread(
        subprocess.run, [sys.executable, "-m", "alembic", "upgrade", "head"], check=True
    )
    await initialize_administrator(settings)
    await initialize_key(settings)
    if mode == "migrate":
        await check_storage(settings)


async def initialize_official_resources(settings: Settings) -> dict | None:
    """Import the bundled demo catalog when the seed switch is enabled.

    Applies to every deployment shape (quickstart, demo and production migrate).
    The importer is idempotent and serialized by a database advisory lock, so a
    restart preserves user edits and concurrent startups do not duplicate rows.
    """

    if not settings.seed_execution_governance_demo:
        return None
    from agent_platform.applications.resource_loader.importer import import_all
    from agent_platform.core_platform.platform_services.tenant_isolation.service import (
        DEFAULT_BUSINESS_ID,
        DEFAULT_WORKSPACE_ID,
    )
    from agent_platform.extension_contracts import BusinessScope

    scope = BusinessScope(
        tenant_id=settings.tenant_id,
        business_id=DEFAULT_BUSINESS_ID,
        workspace_id=DEFAULT_WORKSPACE_ID,
    )
    return await import_all(settings, scope, once=settings.quickstart_mode)


def report_official_resources(report: dict | None) -> bool:
    """Print a concise import summary; return False when any group failed."""

    if not report:
        return True
    ok = True
    for section, result in report.items():
        if not isinstance(result, dict):
            continue
        failed = [*result.get("failed", []), *result.get("drafts", [])]
        if failed:
            ok = False
            for item in failed:
                print(
                    f"Official resource import failed [{section}] {item.get('key')}: "
                    f"{item.get('error') or item.get('reason')} {item.get('detail', '')}".rstrip(),
                    file=sys.stderr,
                    flush=True,
                )
    examples = report.get("examples") or {}
    created_employees = len((report.get("employees") or {}).get("created") or [])
    created_applications = len(examples.get("applications") or [])
    print(
        ("Official resources ready: " if ok else "Official resources imported with warnings: ")
        + f"{created_employees} new employees, "
        + f"{created_applications} new example applications.",
        flush=True,
    )
    return ok


def main(mode):
    if mode == "quickstart":
        # Still generated even though nothing injects it any more: a configured
        # service token switches off the anonymous development fallback in
        # agent_platform.core_platform.platform_services.identity.access, and it leaves an operator a
        # break-glass credential for the login page's service-token field.
        os.environ["AGENT_API_TOKEN"] = local_token(
            Path("/data/credentials/local-access.token")
        )
    settings = Settings()
    if mode == "quickstart":
        if not settings.quickstart_mode or settings.model_backend != "demo":
            raise RuntimeError("Quickstart requires explicit demo mode")
    elif mode == "migrate":
        validate_production(settings)
    else:
        raise RuntimeError("Unknown deployment mode")
    asyncio.run(initialize_base(settings, mode))
    if settings.seed_execution_governance_demo:
        try:
            report = asyncio.run(initialize_official_resources(settings))
            report_official_resources(report)
        except Exception as exc:  # noqa: BLE001 -- service still starts; failure is logged
            print(
                "Official resource import failed during startup: "
                + (str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__),
                file=sys.stderr,
                flush=True,
            )
            print(redacted_traceback(exc), file=sys.stderr, flush=True)
    if mode == "migrate":
        print("Migrations and configured storage checks completed.", flush=True)
        return
    authority = render_nginx_config(settings)
    print(
        "NexusDesk quickstart: https://localhost:8080 — local demonstration only\n"
        f"Self-signed certificate. Import {authority} as a trusted root to avoid the\n"
        "browser warning. Reaching it over a LAN address needs that address in\n"
        "AGENT_TLS_HOSTS, for example AGENT_TLS_HOSTS=192.168.1.50.",
        flush=True,
    )
    os.execvp("supervisord", ["supervisord", "-c", "/app/deploy/supervisord.conf"])


# Values of these variables are credentials or connection strings: never let
# traceback formatting echo them, even when a failure happens deep in a driver.
_SECRET_ENV_NAMES = (
    "AGENT_DATABASE_URL",
    "AGENT_API_TOKEN",
    "AGENT_OPERATOR_API_TOKEN",
    "AGENT_VIEWER_API_TOKEN",
    "AGENT_MODEL_API_KEY",
    "AGENT_KNOWLEDGE_MINERU_API_TOKEN",
    "AGENT_MILVUS_TOKEN",
    "AGENT_KNOWLEDGE_S3_ACCESS_KEY",
    "AGENT_KNOWLEDGE_S3_SECRET_KEY",
    "AGENT_SKILL_S3_ACCESS_KEY",
    "AGENT_SKILL_S3_SECRET_KEY",
)


def redacted_traceback(exc):
    """Format the real traceback with credential values removed."""
    rendered = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    for name in _SECRET_ENV_NAMES:
        value = os.environ.get(name)
        if value and len(value) >= 4:
            rendered = rendered.replace(value, "[REDACTED]")
    return rendered


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:  # noqa: BLE001 -- diagnostics keep the cause, not credentials
        print(
            "Deployment initialization failed: "
            + (str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__)
            + ". See deployment README.",
            file=sys.stderr,
        )
        print(redacted_traceback(exc), file=sys.stderr)
        sys.exit(1)
