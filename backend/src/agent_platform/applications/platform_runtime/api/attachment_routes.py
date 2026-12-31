"""Authenticated, private attachment endpoints. Never expose a public object URL."""

import hashlib
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response

from agent_platform.business_capabilities.attachments import ingestion, service
from agent_platform.core_platform.authorization.business_roles import has_workspace_action
from agent_platform.core_platform.platform_services.identity.access import Authenticated, Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
)

from .authorization import runtime_identity
from .deps import business

router = APIRouter(prefix="/attachments", tags=["attachments"])


async def writer(request: Request, user: Authenticated):
    identity = runtime_identity(request, user)
    service.owner(identity)
    actions = ("conversation.write", "team.task.submit")
    if not any(user.can(action) for action in actions):
        async with business(request).agents.engine.connect() as c:
            for action in actions:
                if await has_workspace_action(
                    c, request.state.business_scope, UUID(identity.principal_id), action
                ):
                    return user
        raise DomainError("insufficient_permission", 403)
    return user


Writer = Annotated[Principal, Depends(writer)]


@router.post("", status_code=202)
async def upload(
    request: Request, user: Writer, name: str, ocr_bytes: int = Query(0, ge=0, le=2_000_000)
):
    identity = runtime_identity(request, user)
    params = service.owner(identity)
    ext, limit = service.limits(name)
    if ocr_bytes and ext not in service.IMAGES:
        raise DomainError("invalid_attachment_content", 422)
    buffer = bytearray()
    async for part in request.stream():
        if len(buffer) + len(part) > limit + ocr_bytes:
            raise DomainError("attachment_too_large", 413)
        buffer.extend(part)
    if len(buffer) <= ocr_bytes:
        raise DomainError("empty_attachment", 422)
    try:
        ocr = buffer[:ocr_bytes].decode() if ocr_bytes else None
    except UnicodeError:
        raise DomainError("invalid_attachment_content", 422) from None
    if ocr and "\0" in ocr:
        raise DomainError("invalid_attachment_content", 422)
    raw = bytes(memoryview(buffer)[ocr_bytes:])
    if ext in service.IMAGES:
        signature = b"\x89PNG\r\n\x1a\n" if ext == "png" else b"\xff\xd8\xff"
        if not raw.startswith(signature):
            raise DomainError("invalid_attachment_content", 422)
    aid = uuid4()
    async with business(request).agents.engine.begin() as c:
        await execute(
            c,
            """INSERT INTO workspace_attachments
            (id,tenant_id,business_id,workspace_id,principal_id,name,status,size_bytes,digest,original,ocr_text,expires_at)
            VALUES (:aid,:tenant,:business,:workspace,:principal,:name,'parsing',:size,:digest,:raw,:ocr,
            now()+make_interval(days=>:days))""",
            **params,
            aid=aid,
            name=name,
            size=len(raw),
            raw=raw,
            ocr=ocr,
            digest=hashlib.sha256(raw).hexdigest(),
            days=request.app.state.settings.attachment_retention_days,
        )
        await audit(c, user.tenant, user.actor, "attachment.upload", aid)
    return {"id": aid, "name": name, "status": "parsing", "size_bytes": len(raw)}


@router.get("")
async def list_attachments(
    request: Request,
    response: Response,
    user: Writer,
    q: str = Query("", max_length=180),
    status: Literal["ready", "failed", "parsing"] | None = None,
    offset: int = Query(0, ge=0, le=2147483647),
    limit: int = Query(20, ge=1, le=50),
) -> dict:
    response.headers["Cache-Control"] = "private, no-store"
    async with business(request).agents.engine.connect() as c:
        return await service.list_owned(
            c, runtime_identity(request, user), q, status, offset, limit
        )


@router.get("/{aid}")
async def info(aid: UUID, request: Request, response: Response, user: Writer):
    response.headers["Cache-Control"] = "private, no-store"
    async with business(request).agents.engine.connect() as c:
        item = await service.owned(c, runtime_identity(request, user), aid)
        if artifact := (item["outline"] or {}).get("artifact"):
            item["artifact"] = artifact
        return item


@router.get("/{aid}/preview")
async def preview(
    aid: UUID,
    request: Request,
    response: Response,
    user: Writer,
    start: int = Query(1, ge=1, le=20000),
):
    async with business(request).agents.engine.begin() as c:
        response.headers["Cache-Control"] = "private, no-store"
        item = await service.owned(c, runtime_identity(request, user), aid, "*", lock=" FOR SHARE")
        if item["status"] != "ready":
            raise DomainError("attachment_not_ready", 409)
        if (item["outline"] or {}).get("artifact"):
            await ingestion.original(item, request.app.state.settings)
        await audit(c, user.tenant, user.actor, "attachment.preview", aid, start=start)
        return await service.read(c, aid, start)


@router.get("/{aid}/download")
async def download(aid: UUID, request: Request, user: Writer):
    async with business(request).agents.engine.begin() as c:
        item = await service.owned(c, runtime_identity(request, user), aid, "*", lock=" FOR SHARE")
        raw = await ingestion.original(item, request.app.state.settings)
        await audit(c, user.tenant, user.actor, "attachment.download", aid)
    return Response(
        raw,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(item["name"], safe=""),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/{aid}/retry", status_code=202)
async def retry(aid: UUID, request: Request, user: Writer):
    async with business(request).agents.engine.begin() as c:
        item = await service.owned(c, runtime_identity(request, user), aid, lock=" FOR UPDATE")
        if item["status"] != "failed":
            raise DomainError("attachment_not_failed", 409)
        await execute(
            c, "UPDATE workspace_attachments SET status='parsing',error=NULL WHERE id=:aid", aid=aid
        )
        return {"id": aid, "status": "parsing"}


@router.delete("/{aid}", status_code=204)
async def remove(aid: UUID, request: Request, user: Writer):
    async with business(request).agents.engine.begin() as c:
        await service.owned(c, runtime_identity(request, user), aid, lock=" FOR UPDATE")
        await execute(c, "UPDATE workspace_attachments SET status='deleted' WHERE id=:aid", aid=aid)
        await audit(c, user.tenant, user.actor, "attachment.delete", aid)
    return Response(status_code=204)
