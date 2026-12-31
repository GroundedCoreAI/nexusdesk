"""Desktop sessions inherit the same live access and revocation rules as Web users."""

import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncConnection

from ..persistence.store import DomainError, audit, execute, one
from .local_admin import digest
from .memberships import live_access
from .oidc_protocol import ACCESS_SECONDS, REFRESH_SECONDS, Provider, verified


async def access_source(request: Request, token: str) -> str:
    provider = getattr(request.app.state, "oidc", None)
    if not provider:
        return ""
    async with request.app.state.runtime.identity.engine.connect() as c:
        row = await one(
            c,
            """SELECT local_id FROM oidc_grants
            WHERE tenant_id=:t AND issuer=:iss AND access_hash=:h
            AND access_until>now() AND expires_at>now()""",
            t=request.app.state.settings.tenant_id,
            iss=provider.issuer,
            h=digest(token),
        )
    if not row:
        return ""
    return "local" if row["local_id"] else "sso"


async def identity(c: AsyncConnection, request: Request, source: str, sid: UUID) -> dict | None:
    settings = request.app.state.settings
    if source == "sso":
        service = request.app.state.runtime.identity.enterprise
        try:
            row = await service.validate_session(c, session_id=sid)
        except DomainError:
            return None
        return None if row["app_id"] else row
    row = await one(
        c,
        """SELECT s.user_id,u.name,a.must_change_password
        FROM local_admin_sessions s JOIN enterprise_users u ON u.id=s.user_id
        JOIN local_admin_credentials a ON a.user_id=u.id
        WHERE s.id=:id AND s.tenant_id=:t AND u.tenant_id=:t AND a.tenant_id=:t
        AND u.enabled AND s.expires_at>now()""",
        id=sid,
        t=settings.tenant_id,
    )
    if not row or (row["must_change_password"] and settings.require_password_change):
        return None
    role, _ = await live_access(c, settings.tenant_id, row["user_id"])
    return row if role else None


async def revoke_grant(c: AsyncConnection, tenant: str, grant: dict) -> None:
    # Both FKs cascade to the family and its spent refresh tokens.
    if grant["local_id"]:
        await execute(
            c,
            "DELETE FROM local_admin_sessions WHERE tenant_id=:t AND id=:id",
            t=tenant,
            id=grant["local_id"],
        )
    else:
        await execute(
            c,
            "DELETE FROM enterprise_sessions WHERE tenant_id=:t AND id=:id",
            t=tenant,
            id=grant["sso_id"],
        )


async def issue(c: AsyncConnection, grant: dict, access: str) -> dict:
    result = {
        "token_type": "Bearer",
        "access_token": access,
        "expires_in": ACCESS_SECONDS,
        "scope": grant["scope"],
    }
    if "offline_access" in grant["scope"].split():
        token = "ndrt_" + secrets.token_urlsafe(32)
        await execute(
            c,
            "INSERT INTO oidc_refresh(token_hash,grant_id) VALUES(:h,:id)",
            h=digest(token),
            id=grant["id"],
        )
        result["refresh_token"] = token
    return result


async def exchange(c: AsyncConnection, request: Request, form: dict[str, str]) -> dict | None:
    provider: Provider = request.app.state.oidc
    t = request.app.state.settings.tenant_id
    # Consume once even when the verifier is invalid. Errors return, so DELETE commits.
    code = await one(
        c,
        """DELETE FROM oidc_requests WHERE code_hash=:h AND tenant_id=:t
        AND issuer=:iss AND expires_at>now() RETURNING *""",
        h=digest(form.get("code", "")),
        t=t,
        iss=provider.issuer,
    )
    if not code or not verified(code["params"], form):
        return None
    local = code["source"] == "local"
    user = await identity(c, request, code["source"], code["web_session_id"])
    if not user or user["user_id"] != code["user_id"]:
        return None
    params = code["params"]
    scope = params["scope"]
    now = datetime.now(UTC)
    lifetime = REFRESH_SECONDS if "offline_access" in scope.split() else ACCESS_SECONDS
    expiry = now + timedelta(seconds=lifetime)
    sid = uuid4()
    access = "ndat_" + secrets.token_urlsafe(32)
    args = {
        "id": sid,
        "h": digest(access),
        "t": t,
        "expiry": expiry,
        "web": code["web_session_id"],
        "u": user["user_id"],
    }
    if local:
        created = await one(
            c,
            """INSERT INTO local_admin_sessions
            (id,tenant_id,user_id,token_hash,expires_at,user_agent)
            SELECT :id,:t,user_id,:h,:expiry,'NexusDesk Desktop' FROM local_admin_sessions
            WHERE id=:web AND tenant_id=:t AND user_id=:u AND expires_at>now() RETURNING id""",
            **args,
        )
    else:
        created = await one(
            c,
            """INSERT INTO enterprise_sessions
            (id,tenant_id,user_id,provider_id,provider_revision,token_hash,expires_at,user_agent)
            SELECT :id,:t,user_id,provider_id,provider_revision,:h,:expiry,'NexusDesk Desktop'
            FROM enterprise_sessions WHERE id=:web AND tenant_id=:t AND user_id=:u
            AND app_id IS NULL AND NOT revoked AND expires_at>now() RETURNING id""",
            **args,
        )
    if not created:
        return None
    grant = await one(
        c,
        """INSERT INTO oidc_grants
        (id,tenant_id,issuer,scope,local_id,sso_id,access_hash,access_until,expires_at)
        VALUES(:id,:t,:iss,:scope,:local,:sso,:h,:until,:expiry) RETURNING *""",
        id=sid,
        t=t,
        iss=provider.issuer,
        scope=scope,
        local=sid if local else None,
        sso=None if local else sid,
        h=digest(access),
        until=now + timedelta(seconds=ACCESS_SECONDS),
        expiry=expiry,
    )
    await audit(c, t, "enterprise:" + str(user["user_id"]), "desktop.login", sid)
    result = await issue(c, grant, access)
    result["id_token"] = provider.id_token(user["user_id"], user["name"], params)
    return result


async def find_family(c: AsyncConnection, request: Request, token: str) -> dict | None:
    return await one(
        c,
        """SELECT g.*,r.used FROM oidc_refresh r JOIN oidc_grants g ON g.id=r.grant_id
        WHERE r.token_hash=:h AND g.tenant_id=:t AND g.issuer=:iss AND g.expires_at>now()
        FOR UPDATE OF g,r""",
        h=digest(token),
        t=request.app.state.settings.tenant_id,
        iss=request.app.state.oidc.issuer,
    )


async def refresh(c: AsyncConnection, request: Request, token: str) -> dict | None:
    grant = await find_family(c, request, token)
    if not grant:
        return None
    t = grant["tenant_id"]
    sid = grant["id"]
    local = grant["local_id"] is not None
    if grant["used"] or not await identity(c, request, "local" if local else "sso", sid):
        await revoke_grant(c, t, grant)
        return None
    await execute(c, "UPDATE oidc_refresh SET used=true WHERE token_hash=:h", h=digest(token))
    access = "ndat_" + secrets.token_urlsafe(32)
    new_hash = digest(access)
    await execute(
        c,
        "UPDATE local_admin_sessions SET token_hash=:h WHERE id=:id AND tenant_id=:t"
        if local
        else "UPDATE enterprise_sessions SET token_hash=:h WHERE id=:id AND tenant_id=:t",
        h=new_hash,
        id=sid,
        t=t,
    )
    remaining = await one(
        c,
        """UPDATE oidc_grants SET access_hash=:h,
        access_until=least(expires_at,now()+interval '15 minutes')
        WHERE id=:id RETURNING floor(extract(epoch FROM access_until-now())) AS seconds""",
        h=new_hash,
        id=sid,
    )
    result = await issue(c, grant, access)
    result["expires_in"] = int(remaining["seconds"])
    return result
