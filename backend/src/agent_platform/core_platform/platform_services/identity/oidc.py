"""Single registered public client. No client secrets, implicit or password grants."""

import json
import secrets
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from ..persistence.store import execute, one
from .access import Authenticated, identity_bindings
from .local_admin import digest
from .oidc_protocol import CLIENT, SCOPES, Provider, error, form_data, valid_authorization
from .oidc_store import exchange, find_family, refresh, revoke_grant
from .web_session import check_browser

router = APIRouter(prefix="/oidc", tags=["Desktop OIDC"])


@router.get("/.well-known/openid-configuration")
async def discovery(request: Request) -> dict:
    issuer = request.app.state.oidc.issuer
    return {
        "issuer": issuer,
        "authorization_endpoint": issuer + "/authorize",
        "token_endpoint": issuer + "/token",
        "userinfo_endpoint": issuer + "/userinfo",
        "revocation_endpoint": issuer + "/revoke",
        "jwks_uri": issuer + "/jwks",
        "scopes_supported": SCOPES,
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "claims_supported": ["iss", "sub", "aud", "iat", "exp", "nonce", "name"],
        "request_uri_parameter_supported": False,
        "authorization_response_iss_parameter_supported": True,
    }


@router.get("/jwks")
async def keys(request: Request) -> dict:
    return {"keys": [request.app.state.oidc.jwk]}


def cookie(provider: Provider) -> str:
    return "__Host-nd_authorize" if provider.origin.startswith("https:") else "nd_local_authorize"


@router.get("/authorize")
async def authorize(request: Request) -> Response:
    provider: Provider = request.app.state.oidc
    params = dict(request.query_params)
    if (
        len(request.scope["query_string"]) > 4096
        or len(params) != len(request.query_params.multi_items())
        or not valid_authorization(params)
    ):
        return error()
    # Do not persist optional, unrecognised client parameters.
    fields = ("redirect_uri", "state", "nonce", "scope", "code_challenge")
    params = {key: params[key] for key in fields}
    handle = secrets.token_urlsafe(32)
    browser = secrets.token_urlsafe(32)
    t = request.app.state.settings.tenant_id
    async with identity_bindings(request).engine.begin() as c:
        await execute(c, "DELETE FROM oidc_requests WHERE tenant_id=:t AND expires_at<=now()", t=t)
        count = await one(c, "SELECT count(*) AS n FROM oidc_requests WHERE tenant_id=:t", t=t)
        if count["n"] >= 2000:
            return error("temporarily_unavailable", 429)
        await execute(
            c,
            """INSERT INTO oidc_requests
            (handle_hash,tenant_id,issuer,browser_hash,params,expires_at)
            VALUES(:h,:t,:iss,:b,CAST(:params AS jsonb),now()+interval '10 minutes')""",
            h=digest(handle),
            t=t,
            iss=provider.issuer,
            b=digest(browser),
            params=json.dumps(params),
        )
    response = RedirectResponse(
        provider.origin + "/login?app=desktop&request=" + handle, status_code=303
    )
    response.set_cookie(
        cookie(provider),
        browser,
        httponly=True,
        secure=provider.origin.startswith("https:"),
        samesite="lax",
        max_age=600,
        path="/",
    )
    return response


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    handle: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")
    action: Literal["preview", "approve", "deny"]


@router.post("/decision")
async def decision(request: Request, body: Decision, user: Authenticated) -> Response:
    check_browser(request)
    provider: Provider = request.app.state.oidc
    if (
        request.headers.get("origin") != provider.origin
        or not request.headers.get("authorization", "").startswith("Bearer web_")
        or user.auth_source not in ("local", "sso")
        or not user.session_id
        or not user.user_id
    ):
        return error("access_denied", 403)
    async with identity_bindings(request).engine.begin() as c:
        row = await one(
            c,
            """SELECT params FROM oidc_requests WHERE handle_hash=:h AND issuer=:iss
            AND tenant_id=:t AND browser_hash=:b AND expires_at>now() AND code_hash IS NULL FOR UPDATE""",
            h=digest(body.handle),
            iss=provider.issuer,
            t=user.tenant,
            b=digest(request.cookies.get(cookie(provider), "")),
        )
        if not row:
            return error()
        params = row["params"]
        query = {"state": params["state"], "iss": provider.issuer}
        if body.action == "preview":
            return JSONResponse({"scope": params["scope"], "redirect_uri": params["redirect_uri"]})
        if body.action == "approve":
            query["code"] = secrets.token_urlsafe(32)
            await execute(
                c,
                """UPDATE oidc_requests SET code_hash=:code,source=:source,
                user_id=:u,web_session_id=:sid,expires_at=now()+interval '60 seconds'
                WHERE handle_hash=:h""",
                code=digest(query["code"]),
                source=user.auth_source,
                u=UUID(user.user_id),
                sid=UUID(user.session_id),
                h=digest(body.handle),
            )
        else:
            query["error"] = "access_denied"
            await execute(
                c, "DELETE FROM oidc_requests WHERE handle_hash=:h", h=digest(body.handle)
            )
    response = JSONResponse({"redirect_uri": params["redirect_uri"] + "?" + urlencode(query)})
    response.delete_cookie(
        cookie(provider), secure=provider.origin.startswith("https:"), httponly=True
    )
    return response


@router.post("/token")
async def token(request: Request) -> Response:
    form = await form_data(request)
    if not form:
        return error()
    if (
        form.get("client_id") != CLIENT
        or "client_secret" in form
        or "authorization" in request.headers
    ):
        return error("invalid_client")
    async with identity_bindings(request).engine.begin() as c:
        if form.get("grant_type") == "authorization_code":
            result = await exchange(c, request, form)
        elif form.get("grant_type") == "refresh_token":
            if "scope" in form:
                return error("invalid_scope")
            result = await refresh(c, request, form.get("refresh_token", ""))
        else:
            return error("unsupported_grant_type")
    return JSONResponse(result) if result else error("invalid_grant")


@router.post("/revoke")
async def revoke(request: Request) -> Response:
    form = await form_data(request)
    if not form.get("token") or form.get("client_id") != CLIENT:
        return error()
    t = request.app.state.settings.tenant_id
    value = form["token"]
    async with identity_bindings(request).engine.begin() as c:
        if value.startswith("ndrt_"):
            grant = await find_family(c, request, value)
        else:
            grant = await one(
                c,
                """SELECT * FROM oidc_grants WHERE access_hash=:h AND tenant_id=:t
                AND issuer=:iss FOR UPDATE""",
                h=digest(value),
                t=t,
                iss=request.app.state.oidc.issuer,
            )
        if grant:
            await revoke_grant(c, t, grant)
    return Response(status_code=200)


@router.get("/userinfo")
async def userinfo(request: Request, user: Authenticated) -> Response:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer ndat_"):
        return error("invalid_token", 401)
    async with identity_bindings(request).engine.connect() as c:
        grant = await one(
            c,
            """SELECT scope FROM oidc_grants WHERE tenant_id=:t AND access_hash=:h
            AND issuer=:iss AND access_until>now()""",
            t=user.tenant,
            h=digest(auth[7:]),
            iss=request.app.state.oidc.issuer,
        )
    if not grant:
        return error("invalid_token", 401)
    claims = {"sub": user.user_id}
    if "profile" in grant["scope"].split():
        claims["name"] = user.display_name
    return JSONResponse(claims)
