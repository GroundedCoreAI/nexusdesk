from datetime import date
from pathlib import PurePath
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from agent_platform.core_platform.platform_services.identity.access import (
    Principal,
    require_permission,
)
from agent_platform.core_platform.platform_services.identity.guards import (
    KnowledgeAclManage,
    KnowledgeBrowse,
    KnowledgeManage,
    KnowledgePublish,
    ModelInvoke,
    ModelRead,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
)

from .acl import ORGANIZATION_SUBJECTS, AclBindingKey
from .acl_directory import AclDirectory
from .acl_legacy import require_legacy_documents, require_legacy_libraries
from .acl_reads import AclReads
from .acl_repository import AclRepository
from .chunking import ChunkingPolicy
from .parsers import allowed_formats
from .retrieval import LibrarySettings, SearchInput
from .wiki.schemas import (
    BuildInput,
    PageInput,
    PublishInput,
    ReviewInput,
    WikiQuery,
    WikiSettingsInput,
)
from .wiki.service import WikiService
from .wiki.synthesis import Synthesize, profiles, synthesize
from .workspace import DraftInput

KnowledgeRead = Annotated[Principal, Depends(require_permission("knowledge.read"))]

router = APIRouter(prefix="/knowledge-workspace", tags=["knowledge-workspace"])


def services(request):
    return request.app.state.runtime.groups.business


def settings(request):
    return request.app.state.runtime.groups.runtime.settings


def acl_directory(request: Request) -> AclDirectory | None:
    config = settings(request)
    if config.knowledge_directory_scope is None:
        return None
    return AclDirectory(
        services(request).knowledge_workspace.engine, config.knowledge_directory_scope
    )


def acl_reads(request: Request) -> AclReads:
    return AclReads(
        services(request).knowledge_workspace.engine,
        "enforce",
        acl_directory(request),
    )


class AclCreateInput(AclBindingKey):
    expires_at: AwareDatetime | None = None


@router.post("/acl/bindings", status_code=201)
async def create_acl_binding(
    body: AclCreateInput,
    request: Request,
    user: KnowledgeAclManage,
    operation: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> dict[str, UUID]:
    key = AclBindingKey.model_validate(body.model_dump(exclude={"expires_at"}))
    directory = acl_directory(request)
    if key.subject_type in ORGANIZATION_SUBJECTS and directory is None:
        raise RequestValidationError(
            [
                {
                    "loc": ("body", "subject_type"),
                    "type": "literal_error",
                    "msg": "Input should be 'USER' or 'ROLE'",
                }
            ]
        )
    repo = AclRepository(services(request).knowledge_workspace.engine, directory)
    return {"id": await repo.create(user, key, operation, body.expires_at)}


@router.delete("/acl/bindings/{binding_id}", status_code=204)
async def revoke_acl_binding(binding_id: UUID, request: Request, user: KnowledgeAclManage) -> None:
    await AclRepository(services(request).knowledge_workspace.engine).revoke(user, binding_id)


class FolderNameInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class FolderInput(FolderNameInput):
    parent_id: UUID | None = None


class LinkInput(BaseModel):
    document_id: UUID | None = None
    document_ids: list[UUID] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _merge(self):
        ids = list(self.document_ids)
        if self.document_id is not None and self.document_id not in ids:
            ids.insert(0, self.document_id)
        if not ids:
            raise ValueError("document_ids_required")
        self.document_ids = ids
        return self


class SettingsInput(BaseModel):
    revision: int = Field(ge=1)
    settings: LibrarySettings


class MoveInput(BaseModel):
    folder_id: UUID | None = None
    enabled: bool | None = None


@router.get("/search-library-choices")
async def search_library_choices(request: Request, user: KnowledgeRead) -> dict:
    return {"items": await acl_reads(request).search_library_choices(user)}


@router.get("/capabilities")
async def capabilities(request: Request, user: KnowledgeBrowse):
    s = settings(request)
    backend = services(request).vector_index.backend
    return {
        "local_formats": sorted(s.knowledge_internal_parser_formats),
        "allowed_formats": sorted(allowed_formats(s)),
        "parser_mode": s.knowledge_parser_mode
        or ("legacy" if s.knowledge_parser_url else "internal"),
        "external_parser": s.knowledge_parser_mode == "external"
        or (s.knowledge_parser_mode is None and bool(s.knowledge_parser_url)),
        "max_bytes": s.knowledge_upload_bytes,
        "max_extracted_chars": s.knowledge_extracted_chars,
        "max_document_chunks": 10000,
        "max_files": 10,
        "vector_backend": backend.name,
        "vector_ready": await backend.available(),
        "milvus": bool(s.milvus_url),
        "object_storage": bool(s.knowledge_s3_bucket),
    }


@router.get("/folders")
async def folders(request: Request, user: KnowledgeBrowse):
    return await services(request).knowledge_workspace.folders(user.tenant)


@router.post("/folders", status_code=201)
async def create_folder(body: FolderInput, request: Request, user: KnowledgeManage):
    return await services(request).knowledge_workspace.create_folder(
        user.tenant, user.actor, body.name, body.parent_id
    )


@router.patch("/folders/{fid}")
async def rename_folder(fid: UUID, body: FolderNameInput, request: Request, user: KnowledgeManage):
    return await services(request).knowledge_workspace.rename_folder(
        user.tenant, user.actor, fid, body.name
    )


@router.delete("/folders/{fid}", status_code=204)
async def delete_folder(fid: UUID, request: Request, user: KnowledgeManage):
    await services(request).knowledge_workspace.delete_folder(user.tenant, user.actor, fid)


@router.get("/documents")
async def documents(
    request: Request,
    user: KnowledgeBrowse,
    q: str = "",
    folder: UUID | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=200),
    kind: str | None = None,
    status: str | None = None,
    referenced: bool | None = None,
    include_deleted: bool = True,
):
    return await services(request).knowledge_workspace.list_documents(
        user.tenant,
        q,
        folder,
        offset,
        kind,
        status,
        limit,
        referenced=referenced,
        include_deleted=include_deleted,
    )


@router.post("/uploads", status_code=202)
async def upload(
    request: Request,
    user: KnowledgeManage,
    filename: str = Query(min_length=1, max_length=200),
    folder: UUID | None = None,
    mode: Literal["manual", "automatic"] = "manual",
    kb: UUID | None = None,
    strategy: Literal["hybrid", "fixed", "recursive", "llm_semantic"] | None = None,
    llm_profile_id: UUID | None = None,
    llm_profile_version: int | None = Query(None, ge=1),
    size: int = Query(800, ge=100, le=4000),
    overlap: int = Query(100, ge=0, le=500),
):
    if strategy and overlap >= size:
        raise DomainError("invalid_chunk_overlap", 422)
    w = services(request).knowledge_workspace
    if strategy == "llm_semantic":
        if llm_profile_id is None or llm_profile_version is None:
            raise DomainError("llm_chunking_profile_required", 422)
        snapshot = await w.gateway.catalog.resolve(user.tenant, llm_profile_id, llm_profile_version)
        if snapshot["spec"]["operation"] != "chat":
            raise DomainError("llm_chunking_profile_required", 422)
    policy = (
        ChunkingPolicy(
            strategy=strategy,
            size=size,
            overlap=overlap,
            llm_profile_id=llm_profile_id,
            llm_profile_version=llm_profile_version,
        )
        if strategy
        else None
    )
    content = bytearray()
    async for block in request.stream():
        content.extend(block)
        if len(content) > settings(request).knowledge_upload_bytes:
            raise DomainError("document_size_exceeded", 413)
    return await w.upload(
        user.tenant, user.actor, filename, bytes(content), folder, mode, kb, policy=policy
    )


@router.get("/documents/{did}")
async def detail(
    did: UUID,
    request: Request,
    user: KnowledgeRead,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    revision: int | None = Query(None, ge=1),
    kb: UUID | None = None,
):
    reads = acl_reads(request)
    permit = await reads.require_document(user, did, kb)
    async with reads.disclosure(permit) as connection:
        return await services(request).knowledge_workspace.detail(
            user.tenant, did, offset, limit, revision, library_id=kb, connection=connection
        )


@router.get("/documents/{did}/source")
async def source(
    did: UUID,
    request: Request,
    user: KnowledgeRead,
    offset: int = Query(0, ge=0),
    revision: int | None = Query(None, ge=1),
    kb: UUID | None = None,
):
    reads = acl_reads(request)
    permit = await reads.require_document(user, did, kb)
    async with reads.disclosure(permit) as connection:
        return await services(request).knowledge_workspace.source(
            user.tenant, did, offset, revision, connection=connection
        )


@router.post("/documents/{did}/replace", status_code=202)
async def replace_file(
    did: UUID,
    request: Request,
    user: KnowledgeManage,
    filename: str = Query(min_length=1, max_length=200),
):
    content = bytearray()
    async for block in request.stream():
        content.extend(block)
        if len(content) > settings(request).knowledge_upload_bytes:
            raise DomainError("document_size_exceeded", 413)
    return await services(request).knowledge_workspace.replace_file(
        user.tenant, user.actor, did, filename, bytes(content)
    )


@router.get("/documents/{did}/download")
async def download(did: UUID, request: Request, user: KnowledgeRead, kb: UUID | None = None):
    reads = acl_reads(request)
    permit = await reads.require_document(user, did, kb)
    w = services(request).knowledge_workspace
    async with reads.disclosure(permit) as c:
        doc = await w.document(c, user.tenant, did)
        if doc["original"] is None:
            raise DomainError("original_file_unavailable", 404)
    return Response(
        bytes(doc["original"]),
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(doc["filename"])},
    )


@router.post("/documents/{did}/preview")
async def preview(
    did: UUID,
    body: ChunkingPolicy,
    request: Request,
    user: KnowledgeBrowse,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    revision: int | None = Query(None, ge=1),
    kb: UUID | None = None,
):
    reads = acl_reads(request)
    permit = await reads.require_document(user, did, kb)
    if body.strategy == "semantic" and not user.can("knowledge.manage"):
        raise DomainError("insufficient_role", 403)
    async with reads.disclosure(permit) as connection:
        return await services(request).knowledge_workspace.preview(
            user.tenant, did, body, offset, limit, revision, connection=connection
        )


@router.put("/documents/{did}/draft")
async def save_draft(did: UUID, body: DraftInput, request: Request, user: KnowledgeManage):
    return await services(request).knowledge_workspace.save_draft(
        user.tenant, user.actor, did, body
    )


@router.patch("/documents/{did}")
async def move(did: UUID, body: MoveInput, request: Request, user: KnowledgeManage):
    return await services(request).knowledge_workspace.mutate_document(
        user.tenant, user.actor, did, body.folder_id, body.enabled
    )


@router.delete("/documents/{did}")
async def delete(
    did: UUID, request: Request, user: KnowledgeManage, only_unreferenced: bool = False
):
    return await services(request).knowledge_workspace.mutate_document(
        user.tenant, user.actor, did, delete=True, only_unreferenced=only_unreferenced
    )


@router.get("/libraries/{kid}")
async def library(kid: UUID, request: Request, user: KnowledgeBrowse):
    return await services(request).knowledge_workspace.library(user.tenant, kid)


class CopyLibraryInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.post("/libraries/{kid}/copy", status_code=201)
async def copy_library(
    kid: UUID, body: CopyLibraryInput, request: Request, user: KnowledgeManage
) -> dict:
    name = body.name.strip()
    if not name:
        raise DomainError("knowledge_library_name_required", 422)
    return await services(request).knowledge_workspace.copy_library(
        user.tenant, user.actor, kid, name
    )


@router.get("/libraries/{kid}/delete-check")
async def library_delete_checks(kid: UUID, request: Request, user: KnowledgeManage) -> dict:
    return await services(request).knowledge_workspace.library_delete_checks(user.tenant, kid)


@router.delete("/libraries/{kid}", status_code=204)
async def delete_library(kid: UUID, request: Request, user: KnowledgeManage) -> None:
    await services(request).knowledge_workspace.delete_library(user.tenant, user.actor, kid)


class DocumentReprocess(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy: ChunkingPolicy


@router.post("/libraries/{kid}/documents/{did}/reprocess", status_code=202)
async def reprocess_library_document(
    kid: UUID, did: UUID, body: DocumentReprocess, request: Request, user: KnowledgeManage
):
    return await services(request).knowledge_workspace.start_reprocess(
        user.tenant, user.actor, kid, did, body.policy
    )


@router.get("/libraries/{kid}/documents/{did}/markdown")
async def library_document_markdown(
    kid: UUID, did: UUID, request: Request, user: KnowledgeRead, attachment: bool = False
):
    reads = acl_reads(request)
    permit = await reads.require_document(user, did, kid)
    async with reads.disclosure(permit) as connection:
        document = await services(request).knowledge_workspace.library_document_markdown(
            user.tenant, kid, did, connection=connection
        )
    if not attachment:
        return {"content": document["content"], "version": document["version"]}
    stem = PurePath(document["filename"] or document["title"]).stem
    return Response(
        document["content"],
        media_type="text/markdown",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(stem + ".md", safe="")
        },
    )


class ChunkEdit(BaseModel):
    content: str = Field(min_length=1, max_length=200000)


@router.patch("/libraries/{kid}/chunks/{chunk_id}")
async def edit_library_chunk(
    kid: UUID, chunk_id: UUID, body: ChunkEdit, request: Request, user: KnowledgeManage
):
    if not body.content.strip():
        raise DomainError("document_has_no_text", 422)
    return await services(request).knowledge_workspace.edit_library_chunk(
        user.tenant, user.actor, kid, chunk_id, body.content
    )


@router.get("/libraries/{kid}/chunks")
async def library_chunks(
    kid: UUID,
    request: Request,
    user: KnowledgeBrowse,
    view: Literal["working", "published"] = "working",
    document_id: UUID | None = None,
    q: str = Query(default="", max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    return await services(request).knowledge_workspace.library_chunks(
        user.tenant, kid, view, document_id, q, limit, offset
    )


@router.get("/libraries/{kid}/versions")
async def library_versions(kid: UUID, request: Request, user: KnowledgeBrowse):
    return await services(request).knowledge_workspace.library_versions(user.tenant, kid)


@router.get("/libraries/{kid}/audit")
async def library_audit(kid: UUID, request: Request, user: KnowledgeBrowse):
    return await services(request).knowledge_workspace.library_audit(user.tenant, kid)


@router.post("/libraries/{kid}/documents")
async def link(kid: UUID, body: LinkInput, request: Request, user: KnowledgeManage):
    return await services(request).knowledge_workspace.link(
        user.tenant, user.actor, kid, body.document_ids
    )


@router.delete("/libraries/{kid}/documents/{did}")
async def unlink(kid: UUID, did: UUID, request: Request, user: KnowledgeManage):
    w = services(request).knowledge_workspace
    async with w.engine.begin() as c:
        await require_legacy_libraries(c, user.tenant, [kid])
        await require_legacy_documents(c, user.tenant, [did])
        await w.base(c, user.tenant, kid, True)
        await execute(
            c, "DELETE FROM knowledge_links WHERE kb_id=:k AND document_id=:d", k=kid, d=did
        )
        await execute(c, "UPDATE knowledge_bases SET revision=revision+1 WHERE id=:k", k=kid)
        await audit(c, user.tenant, user.actor, "knowledge.document_unlinked", did, kb_id=str(kid))
    return {"ok": True}


@router.put("/libraries/{kid}/settings")
async def save_settings(kid: UUID, body: SettingsInput, request: Request, user: KnowledgeManage):
    w = services(request).knowledge_workspace
    chunking = body.settings.chunking
    if chunking.strategy == "semantic":
        snapshot = await w.gateway.catalog.resolve(
            user.tenant, chunking.semantic_profile_id, chunking.semantic_profile_version
        )
        if snapshot["spec"]["operation"] != "embed":
            raise DomainError("semantic_embedding_profile_required", 422)
    if body.settings.mode != "keyword" and not body.settings.embedding:
        raise DomainError("embedding_profile_required")
    for ref, operation in [(body.settings.rerank, "rerank")]:
        if ref:
            snapshot = await w.gateway.catalog.resolve(user.tenant, ref.id, ref.version)
            if snapshot["spec"]["operation"] != operation:
                raise DomainError("invalid_knowledge_model_operation")
    async with w.engine.begin() as c:
        base = await w.base(c, user.tenant, kid, True)
        selected = body.settings.embedding
        expected = selected.model_dump(mode="json") if selected else None
        if base["settings"].get("embedding") != expected:
            raise DomainError("knowledge_embedding_locked", 409)
        if base["revision"] != body.revision:
            raise DomainError("knowledge_settings_conflict", 409)
        await execute(
            c,
            "UPDATE knowledge_bases SET settings=CAST(:s AS jsonb),revision=revision+1 WHERE id=:k",
            k=kid,
            s=body.settings.model_dump_json(),
        )
        await w.request_draft_index(c, kid)
        await audit(c, user.tenant, user.actor, "knowledge.settings_changed", kid)
    return {"revision": body.revision + 1}


@router.post("/libraries/{kid}/publish", status_code=202)
async def publish(kid: UUID, request: Request, user: KnowledgePublish):
    return await services(request).knowledge_workspace.publish(user.tenant, user.actor, kid)


@router.post("/search")
async def search(body: SearchInput, request: Request, user: KnowledgeRead):
    retrieval = services(request).retrieval
    if settings(request).knowledge_directory_scope is None:
        if not user.can("knowledge.browse"):
            raise DomainError("knowledge_base_not_found", 404)
        return await retrieval.search(user.tenant, body)
    return await retrieval.search_for_principal(user, body, acl_reads(request))


@router.get("/tasks")
async def tasks(request: Request, user: KnowledgeBrowse, kb: UUID | None = None):
    return await services(request).knowledge_workspace.tasks(user.tenant, library_id=kb)


@router.post("/tasks/{tid}/{action}")
async def task_action(
    tid: UUID, action: Literal["retry", "cancel"], request: Request, user: KnowledgeManage
):
    return await services(request).knowledge_workspace.task_action(
        user.tenant, user.actor, tid, action
    )


@router.post("/documents/{did}/preview-tasks")
async def start_preview_task(
    did: UUID,
    body: ChunkingPolicy,
    request: Request,
    user: KnowledgeManage,
    revision: int = Query(..., ge=1),
):
    return await services(request).knowledge_workspace.start_preview(
        user.tenant, user.actor, did, body, revision
    )


@router.get("/documents/{did}/tasks")
async def document_tasks(did: UUID, request: Request, user: KnowledgeBrowse):
    return await services(request).knowledge_workspace.tasks(user.tenant, did)


@router.get("/tasks/{tid}/result")
async def preview_task_result(
    tid: UUID,
    request: Request,
    user: KnowledgeBrowse,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    kb: UUID | None = None,
):
    reads = acl_reads(request)
    permit = await reads.require_preview_result(user, tid, kb)
    async with reads.disclosure(permit) as connection:
        return await services(request).knowledge_workspace.preview_result(
            user.tenant,
            tid,
            offset,
            limit,
            connection=connection,
            authorized_document_id=permit.document_id if permit else None,
        )


# --- Knowledge Center (migration 0081); appended only, existing lines untouched ---
from .center import (
    ApplicationInput,
    ApplicationTestInput,
    ApplicationUpdateInput,
    DecisionInput,
    KnowledgeCenter,
)


def _center(request):
    w = services(request).knowledge_workspace
    return KnowledgeCenter(w.engine)


@router.get("/applications")
async def list_applications(request: Request, user: KnowledgeBrowse):
    return await _center(request).applications(user.tenant)


@router.post("/applications", status_code=201)
async def create_application(body: ApplicationInput, request: Request, user: KnowledgeManage):
    return await _center(request).create_application(user.tenant, user.actor, body)


@router.get("/applications/{app_id}")
async def get_application(app_id: UUID, request: Request, user: KnowledgeBrowse):
    return await _center(request).application(user.tenant, app_id)


@router.put("/applications/{app_id}")
async def update_application(
    app_id: UUID, body: ApplicationUpdateInput, request: Request, user: KnowledgeManage
):
    return await _center(request).update_application(user.tenant, user.actor, app_id, body)


@router.delete("/applications/{app_id}", status_code=204)
async def delete_application(app_id: UUID, request: Request, user: KnowledgeManage):
    await _center(request).delete_application(user.tenant, user.actor, app_id)


@router.post("/applications/{app_id}/test")
async def test_application(
    app_id: UUID, body: ApplicationTestInput, request: Request, user: KnowledgeBrowse
):
    return await _center(request).test(user.tenant, app_id, body, services(request).retrieval)


@router.get("/reviews")
async def list_reviews(request: Request, user: KnowledgeBrowse, status: str | None = None):
    return await _center(request).reviews(user.tenant, status)


@router.post("/libraries/{kid}/documents/{did}/review")
async def submit_review(kid: UUID, did: UUID, request: Request, user: KnowledgeManage):
    return await services(request).knowledge_workspace.submit_review(
        user.tenant, user.actor, kid, did
    )


@router.post("/reviews/{review_id}/decision")
async def decide_review(
    review_id: UUID, body: DecisionInput, request: Request, user: KnowledgePublish
):
    return await _center(request).decide(user.tenant, user.actor, review_id, body)


@router.get("/reviews/{review_id}/diff")
async def review_diff(review_id: UUID, request: Request, user: KnowledgeBrowse):
    return await _center(request).diff(user.tenant, review_id)


@router.get("/analytics/overview")
async def analytics_overview(
    request: Request,
    user: KnowledgeBrowse,
    start: date | None = None,
    end: date | None = None,
    kb: UUID | None = None,
):
    return await _center(request).overview(user.tenant, start, end, kb)


WIKI = "/libraries/{kid}/wiki"


def _wiki(request: Request, user: Principal, kid: UUID) -> WikiService:
    return WikiService(services(request).knowledge_workspace, acl_reads(request), user, kid)


@router.get(WIKI)
async def wiki_config(kid: UUID, request: Request, user: KnowledgeBrowse) -> dict:
    return await _wiki(request, user, kid).settings()


@router.put(WIKI)
async def configure_wiki(
    kid: UUID, body: WikiSettingsInput, request: Request, user: KnowledgeManage
) -> dict:
    return await _wiki(request, user, kid).settings(body)


@router.get(WIKI + "/pages")
async def wiki_pages(kid: UUID, request: Request, user: KnowledgeBrowse) -> list[dict]:
    return await _wiki(request, user, kid).directory()


@router.get(WIKI + "/drafts")
async def wiki_drafts(kid: UUID, request: Request, user: KnowledgeManage) -> list[dict]:
    return await _wiki(request, user, kid).directory(draft=True)


@router.post(WIKI + "/pages", status_code=201)
async def create_wiki_page(
    kid: UUID, body: PageInput, request: Request, user: KnowledgeManage
) -> dict:
    return await _wiki(request, user, kid).save(body)


@router.get(WIKI + "/pages/{pid}")
async def wiki_page(kid: UUID, pid: UUID, request: Request, user: KnowledgeBrowse) -> dict:
    return await _wiki(request, user, kid).read(pid)


@router.get(WIKI + "/pages/{pid}/draft")
async def wiki_head(kid: UUID, pid: UUID, request: Request, user: KnowledgeManage) -> dict:
    return await _wiki(request, user, kid).read(pid, draft=True)


@router.put(WIKI + "/pages/{pid}/draft")
async def save_wiki_page(
    kid: UUID, pid: UUID, body: PageInput, request: Request, user: KnowledgeManage
) -> dict:
    return await _wiki(request, user, kid).save(body, pid)


@router.get(WIKI + "/pages/{pid}/versions/{version}")
async def wiki_version(
    kid: UUID, pid: UUID, version: int, request: Request, user: KnowledgeManage
) -> dict:
    if not 1 <= version <= 2147483647:
        raise DomainError("not_found", 404)
    return await _wiki(request, user, kid).read(pid, version=version)


@router.post(WIKI + "/pages/{pid}/publish")
async def publish_wiki_page(
    kid: UUID, pid: UUID, body: PublishInput, request: Request, user: KnowledgePublish
) -> dict:
    return await _wiki(request, user, kid).publish(pid, body)


@router.get(WIKI + "/pages/{pid}/versions")
async def wiki_versions(
    kid: UUID, pid: UUID, request: Request, user: KnowledgeManage
) -> list[dict]:
    return await _wiki(request, user, kid).history(pid)


@router.get(WIKI + "/jobs")
async def wiki_jobs(kid: UUID, request: Request, user: KnowledgeManage) -> list[dict]:
    return await _wiki(request, user, kid).jobs()


@router.post(WIKI + "/jobs", status_code=202)
async def build_wiki(kid: UUID, body: BuildInput, request: Request, user: KnowledgeManage) -> dict:
    return await _wiki(request, user, kid).schedule(body.mode, body.generation)


@router.post(WIKI + "/jobs/{jid}/cancel")
async def cancel_wiki(kid: UUID, jid: UUID, request: Request, user: KnowledgeManage) -> dict:
    return await _wiki(request, user, kid).cancel(jid)


@router.post(WIKI + "/search")
async def wiki_test_search(
    kid: UUID, body: WikiQuery, request: Request, user: KnowledgeManage
) -> dict:
    return {"items": await _wiki(request, user, kid).test_search(body.query)}


@router.post(WIKI + "/synthesize", status_code=201)
async def wiki_synthesize(
    kid: UUID, body: Synthesize, request: Request, user: KnowledgeManage, _invoke: ModelInvoke
) -> dict:
    return await synthesize(_wiki(request, user, kid), body)


@router.get(WIKI + "/profiles")
async def wiki_profiles(
    kid: UUID, request: Request, user: KnowledgeManage, _invoke: ModelInvoke, _read: ModelRead
) -> list[dict]:
    return await profiles(_wiki(request, user, kid))


@router.get(WIKI + "/health")
async def wiki_health(kid: UUID, request: Request, user: KnowledgeManage) -> dict:
    return await _wiki(request, user, kid).health()


@router.post(WIKI + "/pages/{pid}/review")
async def wiki_review(
    kid: UUID, pid: UUID, body: ReviewInput, request: Request, user: KnowledgePublish
) -> dict:
    return await _wiki(request, user, kid).decide(pid, body)
