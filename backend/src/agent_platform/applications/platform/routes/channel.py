from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import Field

from agent_platform.applications.platform.routes.common import (
    EnabledInput,
    Input,
    NameInput,
    business,
)
from agent_platform.core_platform.platform_services.identity.access import (
    Admin,
    Reader,
)

router = APIRouter(tags=["platform"])


class ChannelInput(NameInput):
    application_id: UUID
    application_version: int = Field(ge=1)
    signing_secret_ref: str | None = Field(
        default=None, pattern=r"^AGENT_CHANNEL_SECRET_[A-Z0-9_]+$"
    )
    provider: str = Field(default="generic_webhook", pattern=r"^[a-z][a-z0-9_]{0,39}$")
    config: dict[str, object] = Field(default_factory=dict)
    credentials: dict[str, str] = Field(default_factory=dict)


class ChannelUpdateInput(Input):
    config: dict[str, object] | None = None
    credentials: dict[str, str] | None = None


class ChannelApplicationVersionInput(Input):
    application_version: int = Field(ge=1)


@router.get("/channels")
async def channels(request: Request, user: Reader):
    return await business(request).channels.list(user.tenant)


@router.get("/channels/providers")
async def channel_providers(request: Request, user: Reader):
    return business(request).channels.providers()


@router.post("/channels", status_code=201)
async def channel(body: ChannelInput, request: Request, user: Admin):
    return await business(request).channels.create(
        user.tenant,
        user.actor,
        body.name,
        body.application_id,
        body.application_version,
        body.signing_secret_ref,
        provider=body.provider,
        config=body.config,
        credentials=body.credentials,
    )


@router.put("/channels/{cid}/application-version")
async def switch_channel_application_version(
    cid: UUID,
    body: ChannelApplicationVersionInput,
    request: Request,
    user: Admin,
):
    return await business(request).channels.switch_application_version(
        user.tenant,
        user.actor,
        cid,
        body.application_version,
    )


@router.post("/channels/{cid}/config")
async def configure_channel(cid: UUID, body: ChannelUpdateInput, request: Request, user: Admin):
    return await business(request).channels.update(
        user.tenant,
        user.actor,
        cid,
        config=body.config,
        credentials=body.credentials,
    )


@router.patch("/channels/{cid}")
async def toggle_channel(cid: UUID, body: EnabledInput, request: Request, user: Admin):
    return await business(request).channels.toggle(user.tenant, user.actor, cid, body.enabled)


@router.delete("/channels/{cid}", status_code=204)
async def delete_channel(cid: UUID, request: Request, user: Admin):
    await business(request).channels.delete(user.tenant, user.actor, cid)


@router.post("/channels/{cid}/rotate-token")
async def rotate_channel(cid: UUID, request: Request, user: Admin):
    return await business(request).channels.rotate(user.tenant, user.actor, cid)


@router.get("/channels/{cid}/deliveries")
async def channel_deliveries(
    cid: UUID,
    request: Request,
    user: Reader,
    page: int = Query(default=1, ge=1),
):
    return await business(request).channels.deliveries(user.tenant, cid, page)


@router.post("/channels/{cid}/deliveries/{did}/retry")
async def retry_channel_delivery(cid: UUID, did: UUID, request: Request, user: Admin):
    return await business(request).channels.retry_delivery(user.tenant, user.actor, cid, did)
