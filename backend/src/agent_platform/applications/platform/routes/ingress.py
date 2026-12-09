from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from agent_platform.applications.platform.routes.common import (
    business,
)
from agent_platform.business_capabilities.channel.service import IncomingMessage

ingress = APIRouter(tags=["channel-ingress"])
router = ingress


@ingress.post("/ingress/channels/{cid}/messages", status_code=202)
async def ingest(
    cid: UUID,
    body: IncomingMessage,
    request: Request,
    x_channel_token: Annotated[str, Header()],
    x_channel_timestamp: Annotated[str | None, Header()] = None,
    x_channel_signature: Annotated[str | None, Header()] = None,
):
    await business(request).channels.verify_signature(
        cid, await request.body(), x_channel_timestamp, x_channel_signature
    )
    return await business(request).channels.ingest(cid, x_channel_token, body)


@ingress.get("/ingress/channels/{cid}/replies")
async def channel_replies(
    cid: UUID,
    request: Request,
    x_channel_token: Annotated[str, Header()],
    session_id: Annotated[str, Query(min_length=1, max_length=128)],
    after: Annotated[int, Query(ge=0)] = 0,
):
    return await business(request).channels.replies(cid, x_channel_token, session_id, after)


@ingress.api_route(
    "/ingress/channels/{cid}/webhook/{provider}",
    methods=["GET", "POST"],
    status_code=200,
)
async def channel_webhook(cid: UUID, provider: str, request: Request):
    result = await business(request).channels.webhook(
        cid,
        provider,
        await request.body(),
        dict(request.query_params),
        dict(request.headers),
    )
    if result.ack is not None:
        return JSONResponse(result.ack)
    if result.challenge is not None:
        if provider == "feishu":
            return JSONResponse({"challenge": str(result.challenge)})
        return PlainTextResponse(str(result.challenge))
    if provider in {"wecom", "wecom_kf", "slack"}:
        return PlainTextResponse("")
    if provider == "dingtalk":
        return JSONResponse({"success": True})
    if provider == "feishu":
        return JSONResponse({"code": 0, "msg": "success"})
    return JSONResponse({"ok": True})
