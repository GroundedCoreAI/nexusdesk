from uuid import UUID

from fastapi import APIRouter, Request
from jsonschema import Draft202012Validator
from pydantic import Field

from agent_platform.applications.platform.routes.common import (
    EnabledInput,
    Input,
    RevisionInput,
    groups,
    runtime,
)
from agent_platform.core_platform.platform_services.identity.access import (
    Admin,
    Reader,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    many,
)
from agent_platform.core_platform.tool_gateway.service import HttpTool, ToolInput

router = APIRouter(tags=["platform"])


class ToolDraftInput(ToolInput):
    revision: int = Field(ge=1)


class ToolSimulation(Input):
    definition: HttpTool
    arguments: dict
    response: dict | list | str | int | float | bool | None = None


def tool_services(request):
    return groups(request).tools


@router.get("/tools")
async def tools(request: Request, user: Reader):
    return await tool_services(request).tools.list(user.tenant)


@router.post("/tools", status_code=201)
async def create_tool(body: ToolInput, request: Request, user: Admin):
    return await tool_services(request).tools.create(user.tenant, user.actor, body)


@router.patch("/tools/{tid}")
async def enable_tool(tid: UUID, body: EnabledInput, request: Request, user: Admin):
    return await tool_services(request).tools.toggle(user.tenant, user.actor, tid, body.enabled)


@router.put("/tools/{tid}")
async def update_tool(tid: UUID, body: ToolDraftInput, request: Request, user: Admin):
    spec = ToolInput.model_validate(body.model_dump(exclude={"revision"}))
    return await tool_services(request).tools.update(
        user.tenant, user.actor, tid, spec, body.revision
    )


@router.get("/tools/{tid}/versions")
async def tool_versions(tid: UUID, request: Request, user: Reader):
    return await tool_services(request).tools.versions(user.tenant, tid)


@router.post("/tools/{tid}/publish")
async def publish_tool(tid: UUID, body: RevisionInput, request: Request, user: Admin):
    return await tool_services(request).tools.publish(user.tenant, user.actor, tid, body.revision)


@router.post("/tool-simulations")
async def simulate_tool(body: ToolSimulation, user: Admin):
    if not Draft202012Validator(body.definition.parameters).is_valid(body.arguments):
        raise DomainError("invalid_arguments")
    if body.definition.response_schema is not None and not Draft202012Validator(
        body.definition.response_schema
    ).is_valid(body.response):
        raise DomainError("invalid_output_schema")
    return {
        "ok": True,
        "data": body.response,
        "execution_status": "succeeded",
        "simulation": True,
        "upstream_called": False,
    }


@router.get("/tool-calls")
async def tool_calls(request: Request, user: Reader, before: UUID | None = None):
    async with runtime(request).engine.connect() as c:
        return await many(
            c,
            "SELECT * FROM tool_calls WHERE tenant_id=:t AND (CAST(:before AS uuid) IS NULL OR (created_at,id) < (SELECT created_at,id FROM tool_calls WHERE id=:before AND tenant_id=:t)) ORDER BY created_at DESC,id DESC LIMIT 100",
            t=user.tenant,
            before=before,
        )
