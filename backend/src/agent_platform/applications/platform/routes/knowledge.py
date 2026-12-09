from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import Field

from agent_platform.applications.platform.routes.common import (
    EnabledInput,
    Input,
    NameInput,
    business,
    runtime,
)
from agent_platform.business_capabilities.evaluation.scoring import ProfileRef
from agent_platform.business_capabilities.knowledge.chunking import ChunkingPolicy, chunk_document
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.platform_services.identity.access import (
    Admin,
    Reader,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
)

router = APIRouter(tags=["platform"])


class KnowledgeBaseCreateInput(NameInput):
    chunking: ChunkingPolicy | None = None
    embedding: ProfileRef | None = None
    mode: Literal["keyword", "vector", "hybrid"] = "keyword"
    description: str = Field(default="", max_length=200)
    business: str = Field(default="", max_length=100)
    type: str = Field(default="", max_length=100)


class ChunkPreview(Input):
    content: str = Field(min_length=1, max_length=200000)
    policy: ChunkingPolicy = Field(default_factory=ChunkingPolicy)


@router.get("/knowledge-bases")
async def bases(request: Request, user: Reader):
    return await business(request).knowledge.bases(user.tenant)


@router.post("/knowledge-bases", status_code=201)
async def create_base(body: KnowledgeBaseCreateInput, request: Request, user: Admin):
    if (body.mode != "keyword") != (body.embedding is not None):
        raise DomainError("embedding_profile_required", 422)
    if body.embedding:
        catalog = business(request).knowledge_workspace.gateway.catalog
        snapshot = await catalog.resolve(user.tenant, body.embedding.id, body.embedding.version)
        if snapshot["spec"]["operation"] != "embed":
            raise DomainError("invalid_knowledge_model_operation", 422)
    return await business(request).knowledge.create_base(
        user.tenant,
        user.actor,
        body.name,
        spec={"description": body.description, "business": body.business, "category": body.type},
        chunking=body.chunking,
        embedding=body.embedding.model_dump(mode="json") if body.embedding else None,
        mode=body.mode,
    )


@router.get("/knowledge-bases/{kid}/documents")
async def documents(kid: UUID, request: Request, user: Reader):
    return await business(request).knowledge.documents(user.tenant, kid)


@router.post("/knowledge/chunk-preview")
async def chunk_preview(body: ChunkPreview, user: Admin):
    return {"chunks": chunk_document(body.content, body.policy), "policy": body.policy.model_dump()}


@router.post("/knowledge-bases/{kid}/uploads", status_code=202)
async def knowledge_upload(
    kid: UUID, request: Request, user: Admin, filename: str = Query(min_length=1, max_length=255)
):
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > runtime(request).settings.knowledge_upload_bytes:
            raise DomainError("document_size_exceeded", 413)
    return await business(request).ingestion.create(
        user.tenant, user.actor, kid, filename, bytes(content)
    )


@router.get("/knowledge-bases/{kid}/jobs")
async def knowledge_jobs(kid: UUID, request: Request, user: Reader):
    return await business(request).ingestion.list(user.tenant, kid)


@router.post("/knowledge-jobs/{jid}/cancel")
async def cancel_knowledge(jid: UUID, request: Request, user: Admin):
    return await business(request).ingestion.cancel(user.tenant, user.actor, jid)


@router.post("/knowledge-jobs/{jid}/retry")
async def retry_knowledge(jid: UUID, request: Request, user: Admin):
    return await business(request).ingestion.retry(user.tenant, user.actor, jid)


@router.get("/knowledge-jobs/{jid}/pages")
async def knowledge_pages(jid: UUID, request: Request, user: Reader):
    return await business(request).ingestion.pages(user.tenant, jid)


@router.post("/knowledge-bases/{kid}/vector-index")
async def build_vector_index(kid: UUID, body: ProfileRef, request: Request, user: Admin):
    groups = business(request)
    async with groups.knowledge_workspace.engine.connect() as connection:
        base = await groups.knowledge_workspace.base(connection, user.tenant, kid)
    if base["settings"].get("embedding") != body.model_dump(mode="json"):
        raise DomainError("knowledge_embedding_locked", 409)
    return await groups.vector_index.build(user.tenant, user.actor, kid, body)


@router.get("/knowledge-bases/{kid}/vector-search")
async def vector_search(
    kid: UUID, request: Request, user: Reader, q: str = Query(min_length=1, max_length=500)
):
    return await business(request).vector_index.search(user.tenant, kid, q)


@router.post("/knowledge-bases/{kid}/documents", status_code=201)
async def create_document(kid: UUID, body: DocumentInput, request: Request, user: Admin):
    return await business(request).knowledge.save_document(user.tenant, user.actor, kid, body)


@router.put("/knowledge-bases/{kid}/documents/{did}")
async def update_document(
    kid: UUID,
    did: UUID,
    body: DocumentInput,
    request: Request,
    user: Admin,
    version: Annotated[int, Query(ge=1)],
):
    return await business(request).knowledge.save_document(
        user.tenant, user.actor, kid, body, did, version
    )


@router.patch("/documents/{did}")
async def enable_document(did: UUID, body: EnabledInput, request: Request, user: Admin):
    return await business(request).knowledge.toggle(user.tenant, user.actor, did, body.enabled)


@router.get("/knowledge/search")
async def search(
    request: Request,
    user: Reader,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    kb: UUID | None = None,
):
    return await business(request).knowledge.search(user.tenant, q, [kb] if kb else None)
