"""Offline, single-operation recovery for the initialized emergency account."""

import asyncio
import sys
from getpass import getpass

from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.core_platform.platform_services.identity.local_admin import (
    DUMMY_HASH,
    LocalAdmin,
    verify_password,
)
from agent_platform.core_platform.platform_services.identity.memberships import (
    active_admin_exists,
    invalidate_account_access,
    lock_memberships,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


async def recover(service: LocalAdmin, login: str, password: str) -> None:
    """No bearer token is issued. Only restore the verified account after total lockout."""
    tenant = service.tenant
    login = login.strip().lower()
    await service.limit(login, "server-console")
    async with service.engine.begin() as conn:
        await audit(conn, tenant, "server-console", "authorization.recovery.attempt", "emergency")
        row = await one(
            conn,
            """SELECT user_id,password_hash FROM local_admin_credentials
            WHERE tenant_id=:t AND username=:login AND is_emergency""",
            t=tenant,
            login=login,
        )
    valid = await asyncio.to_thread(
        verify_password, password, row["password_hash"] if row else DUMMY_HASH
    )
    if not valid or not row:
        raise DomainError("RECOVERY_DENIED", 403)
    uid = row["user_id"]
    async with service.engine.begin() as conn:
        await lock_memberships(conn, tenant)
        if not await one(
            conn,
            """SELECT u.id FROM enterprise_users u JOIN local_admin_credentials c
            ON c.tenant_id=u.tenant_id AND c.user_id=u.id WHERE u.enabled AND u.id=:uid AND u.tenant_id=:t
            AND c.is_emergency AND c.username=:login AND c.password_hash=:hash FOR UPDATE""",
            uid=uid,
            t=tenant,
            login=login,
            hash=row["password_hash"],
        ):
            raise DomainError("RECOVERY_DENIED", 403)
        if await active_admin_exists(conn, tenant):
            raise DomainError("RECOVERY_NOT_REQUIRED", 409)
        await execute(conn, "SELECT assign_builtin_role(:uid,'admin')", uid=uid)
        if not await active_admin_exists(conn, tenant):
            raise DomainError("RECOVERY_DENIED", 403)
        await invalidate_account_access(conn, tenant)
        await execute(conn, "DELETE FROM local_admin_sessions WHERE user_id=:uid", uid=uid)
        await execute(
            conn, "UPDATE enterprise_sessions SET revoked=true WHERE user_id=:uid", uid=uid
        )
        await execute(
            conn,
            "UPDATE enterprise_users SET revision=revision+1,auth_version=auth_version+1 WHERE id=:uid",
            uid=uid,
        )
        await audit(conn, tenant, "server-console", "authorization.recovery.restore", uid)


async def main() -> None:
    settings = Settings()
    engine = create_async_engine(settings.database_url.get_secret_value())
    try:
        await recover(
            LocalAdmin(engine, settings.tenant_id, settings.password_policy),
            input("Emergency username ").strip(),
            getpass("Emergency password "),
        )
    except DomainError as exc:
        raise SystemExit(exc.code) from None
    finally:
        await engine.dispose()
    sys.stdout.write("Administrator access restored. Sign in again.\n")


if __name__ == "__main__":
    asyncio.run(main())
