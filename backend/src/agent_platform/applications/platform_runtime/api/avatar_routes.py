"""Authenticated read and write endpoints for AI employee and team avatars."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response

from agent_platform.business_capabilities.agent_config import avatars, teams
from agent_platform.core_platform.platform_services.identity.access import Authenticated
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
)
from agent_platform.extension_contracts import BusinessScope

from .deps import business

router = APIRouter(prefix="/avatars", tags=["avatars"])

MANAGE_PERMISSION = {"agent": "agent.manage", "team": "team.manage"}


def _scope(request: Request, user) -> BusinessScope:
    return persisted_scope(user.tenant, request.state.business_scope)


def _require_manage(user, entity_type: str) -> None:
    if not user.can(MANAGE_PERMISSION[entity_type]):
        raise HTTPException(403, "insufficient_permission")


async def _ensure_entity(request: Request, user, scope, entity_type: str, entity_id: UUID) -> None:
    if entity_type == "agent":
        await business(request).agents.get(user.tenant, entity_id)
    else:
        async with business(request).agents.engine.connect() as connection:
            await teams.get_team(connection, scope, entity_id)


async def _read_upload(request: Request) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > avatars.UPLOAD_MAX_BYTES:
        raise DomainError("avatar_too_large", 413)
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > avatars.UPLOAD_MAX_BYTES:
            raise DomainError("avatar_too_large", 413)
        chunks.append(chunk)
    return b"".join(chunks)


async def _payload(connection, scope, entity_type: str, entity_id: UUID) -> dict:
    row = await avatars.load(connection, scope, entity_type, entity_id)
    if not row:
        return {"avatar_url": None, "avatar_source": None}
    return {
        "avatar_url": avatars.public_url(entity_type, entity_id, row["digest"]),
        "avatar_source": row["source"],
    }


@router.get("/{entity_type}/{entity_id}")
async def entity_avatar(
    entity_type: Literal["agent", "team"],
    entity_id: UUID,
    request: Request,
    user: Authenticated,
    v: str | None = Query(default=None, max_length=64),
) -> Response:
    scope = _scope(request, user)
    async with business(request).agents.engine.connect() as connection:
        row = await avatars.load(connection, scope, entity_type, entity_id)
    if not row:
        raise DomainError("avatar_not_found", 404)
    # A matching ?v= digest makes the bytes effectively immutable; otherwise the
    # browser may reuse the small image briefly under the caller's private cache.
    cache = "private, max-age=31536000, immutable" if v == row["digest"] else "private, max-age=300"
    return Response(
        content=row["bytes"],
        media_type=row["mime"],
        headers={
            "Cache-Control": cache,
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "ETag": f'"{row["digest"]}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.put("/{entity_type}/{entity_id}")
async def upload_entity_avatar(
    entity_type: Literal["agent", "team"],
    entity_id: UUID,
    request: Request,
    user: Authenticated,
) -> dict:
    """Replace the visible avatar with a user upload (raw image body)."""

    _require_manage(user, entity_type)
    scope = _scope(request, user)
    await _ensure_entity(request, user, scope, entity_type, entity_id)
    raw = await _read_upload(request)
    mime = avatars.effective_upload_mime(request.headers.get("content-type", ""), raw)
    async with business(request).agents.engine.begin() as connection:
        await avatars.store(connection, scope, entity_type, entity_id, raw, mime, source="upload")
        return await _payload(connection, scope, entity_type, entity_id)


@router.delete("/{entity_type}/{entity_id}")
async def reset_entity_avatar(
    entity_type: Literal["agent", "team"],
    entity_id: UUID,
    request: Request,
    user: Authenticated,
) -> dict:
    """Drop the user upload so the official bundled avatar shows again."""

    _require_manage(user, entity_type)
    scope = _scope(request, user)
    await _ensure_entity(request, user, scope, entity_type, entity_id)
    async with business(request).agents.engine.begin() as connection:
        await avatars.reset_upload(connection, scope, entity_type, entity_id)
        return await _payload(connection, scope, entity_type, entity_id)
