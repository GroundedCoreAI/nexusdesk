import asyncio
import hashlib
import json
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
    required,
    transaction,
)
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    resource_scope_clause,
    resource_scope_values,
)
from agent_platform.extension_contracts import BusinessScope

from .acl_legacy import (
    LEGACY_DOCUMENT,
    LEGACY_TASK,
    require_legacy_documents,
    require_legacy_libraries,
)
from .chunking import ChunkingPolicy, chunk_pages
from .parsers import extract_pages, validate_file_format
from .service import tokens


class ChunkEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=4000)
    source: dict = Field(default_factory=dict)
    enabled: bool = True


class DraftInput(BaseModel):
    revision: int = Field(ge=1)
    policy: ChunkingPolicy = Field(default_factory=ChunkingPolicy)
    chunks: list[ChunkEdit] | None = Field(default=None, min_length=1, max_length=10000)
    offset: int | None = Field(default=None, ge=0)
    replace_count: int = Field(default=0, ge=0, le=100)
    regenerate: bool = False


class Workspace:
    def __init__(self, engine, settings, client, vector, gateway):
        self.engine, self.settings, self.client = engine, settings, client
        self.vector, self.gateway = vector, gateway

    async def document(self, c, tenant, did, lock=False):
        scope_sql, scope_params = resource_scope_clause(alias="d")
        return required(
            await one(
                c,
                "SELECT * FROM knowledge_documents d WHERE id=:id AND tenant_id=:t"
                + scope_sql
                + (" FOR UPDATE" if lock else ""),
                id=did,
                t=tenant,
                **scope_params,
            )
        )

    async def base(self, c, tenant, kid, lock=False):
        scope_sql, scope_params = resource_scope_clause(alias="k")
        return required(
            await one(
                c,
                "SELECT * FROM knowledge_bases k WHERE id=:id AND tenant_id=:t AND k.enabled"
                + scope_sql
                + (" FOR UPDATE" if lock else ""),
                id=kid,
                t=tenant,
                **scope_params,
            )
        )

    async def copy_library(self, tenant: str, actor: str, kid: UUID, name: str) -> dict:
        async with self.engine.begin() as c:
            await require_legacy_libraries(c, tenant, [kid])
            source = await self.base(c, tenant, kid, True)
            copied = required(
                await one(
                    c,
                    """INSERT INTO knowledge_bases(id,tenant_id,business_id,workspace_id,name,spec,settings)
                SELECT :copy,tenant_id,business_id,workspace_id,:name,spec,settings
                FROM knowledge_bases WHERE id=:source RETURNING *""",
                    copy=uuid4(),
                    source=kid,
                    name=name,
                )
            )
            documents = await many(
                c,
                """SELECT l.document_id,l.draft_version
                FROM knowledge_links l JOIN knowledge_documents d ON d.id=l.document_id
                WHERE l.kb_id=:source AND l.enabled AND d.enabled AND d.processing<>'deleted'
                AND d.tenant_id=:t AND d.business_id=:business AND d.workspace_id=:workspace
                ORDER BY d.id FOR UPDATE OF d""",
                source=kid,
                t=tenant,
                business=source["business_id"],
                workspace=source["workspace_id"],
            )
            for document in documents:
                did = document["document_id"]
                version = required(
                    await one(
                        c,
                        "SELECT COALESCE(max(version),0)+1 AS n FROM knowledge_versions WHERE document_id=:d",
                        d=did,
                    )
                )["n"]
                await execute(
                    c,
                    """INSERT INTO knowledge_versions(document_id,version,content,chunking,pages)
                    SELECT document_id,:version,content,chunking,pages FROM knowledge_versions
                    WHERE document_id=:d AND version=:source_version""",
                    d=did,
                    version=version,
                    source_version=document["draft_version"],
                )
                await execute(
                    c,
                    """INSERT INTO knowledge_chunks(id,document_id,version,ordinal,content,terms,source,enabled)
                    SELECT gen_random_uuid(),document_id,:version,ordinal,content,terms,source,enabled
                    FROM knowledge_chunks WHERE document_id=:d AND version=:source_version""",
                    d=did,
                    version=version,
                    source_version=document["draft_version"],
                )
                await execute(
                    c,
                    """INSERT INTO knowledge_links(kb_id,document_id,draft_version)
                    VALUES(:copy,:d,:version)""",
                    copy=copied["id"],
                    d=did,
                    version=version,
                )
            await audit(
                c, tenant, actor, "knowledge.library_copied", copied["id"], source_id=str(kid)
            )
            return copied

    async def library_delete_checks(self, tenant: str, kid: UUID) -> dict:
        async with self.engine.connect() as c:
            await require_legacy_libraries(c, tenant, [kid])
            base = await self.base(c, tenant, kid)
            return await self._library_delete_checks(c, base)

    async def _library_delete_checks(self, c, base: dict) -> dict:
        kid = base["id"]
        references = await many(
            c,
            """SELECT DISTINCT kind,name FROM (
                SELECT 'knowledge_application' AS kind, name
                FROM knowledge_applications WHERE tenant_id=:t
                AND jsonb_exists(knowledge_base_ids,:key)
                UNION ALL
                SELECT 'agent',a.name FROM agents a LEFT JOIN agent_versions v
                    ON v.agent_id=a.id AND v.version=a.published_version
                WHERE a.tenant_id=:t AND NOT a.archived AND
                    (jsonb_exists(a.draft->'knowledge_base_ids',:key)
                    OR jsonb_exists(v.config->'knowledge_base_ids',:key))
                UNION ALL
                SELECT 'open_application', name FROM open_applications
                WHERE tenant_id=:t AND :kid=ANY(knowledge_base_ids)
                UNION ALL
                SELECT 'service_application',a.name FROM service_applications a
                LEFT JOIN service_application_skills s ON s.application_id=a.id AND s.enabled
                LEFT JOIN service_application_versions v ON v.application_id=a.id AND v.version=a.published_version
                LEFT JOIN agent_versions av ON av.agent_id=a.agent_id AND av.version=a.agent_version
                WHERE a.tenant_id=:t AND NOT a.archived AND
                    (jsonb_exists(s.config->'knowledge_base_ids',:key)
                    OR jsonb_exists(av.config->'knowledge_base_ids',:key)
                    OR jsonb_path_exists(v.config,'$.skills[*].knowledge_base_ids[*] ? (@ == $id)',
                        jsonb_build_object('id',CAST(:key AS text))))
            ) refs ORDER BY kind,name""",
            t=base["tenant_id"],
            kid=kid,
            key=str(kid),
        )
        active = await one(
            c,
            """SELECT id FROM knowledge_tasks WHERE tenant_id=:t AND business_id=:business
            AND workspace_id=:workspace AND status IN ('queued','running') AND
            ((kind='index' AND resource_id=:kid) OR config->>'kb_id'=:key) LIMIT 1""",
            t=base["tenant_id"],
            business=base["business_id"],
            workspace=base["workspace_id"],
            kid=kid,
            key=str(kid),
        )
        return {"references": references, "active_tasks": bool(active) or base["index_requested"]}

    async def delete_library(self, tenant: str, actor: str, kid: UUID) -> None:
        async with self.engine.begin() as c:
            await require_legacy_libraries(c, tenant, [kid])
            base = await self.base(c, tenant, kid, True)
            checks = await self._library_delete_checks(c, base)
            if checks["references"]:
                raise DomainError("knowledge_library_in_use", 409)
            if checks["active_tasks"]:
                raise DomainError("knowledge_library_has_active_tasks", 409)
            await execute(c, "UPDATE knowledge_bases SET enabled=false WHERE id=:id", id=kid)
            await execute(c, "UPDATE knowledge_links SET enabled=false WHERE kb_id=:id", id=kid)
            await audit(c, tenant, actor, "knowledge.library_deleted", kid)

    async def folders(self, tenant):
        scope_sql, scope_params = resource_scope_clause(alias="f")
        async with self.engine.connect() as c:
            return await many(
                c,
                "SELECT * FROM knowledge_folders f WHERE tenant_id=:t"
                + scope_sql
                + " ORDER BY name",
                t=tenant,
                **scope_params,
            )

    async def validate_folder_name(self, c, tenant, parent, name, folder=None):
        name = name.strip()
        if not name:
            raise DomainError("knowledge_folder_name_required", 422)
        scope_sql, scope_params = resource_scope_clause(alias="f")
        await execute(
            c,
            "SELECT pg_advisory_xact_lock(hashtextextended(:key,0))",
            key=f"knowledge-folder:{tenant}:{parent}",
        )
        existing = await one(
            c,
            "SELECT id FROM knowledge_folders f WHERE tenant_id=:t"
            + scope_sql
            + " AND parent_id IS NOT DISTINCT FROM CAST(:parent AS uuid)"
            + " AND lower(btrim(name))=lower(:name)"
            + " AND id IS DISTINCT FROM CAST(:folder AS uuid)",
            t=tenant,
            parent=parent,
            name=name,
            folder=folder,
            **scope_params,
        )
        if existing:
            raise DomainError("knowledge_folder_name_exists", 409)
        return name

    async def create_folder(self, tenant, actor, name, parent):
        scope_sql, scope_params = resource_scope_clause(alias="f")
        scope_values = resource_scope_values()
        async with self.engine.begin() as c:
            if parent:
                required(
                    await one(
                        c,
                        "SELECT id FROM knowledge_folders f WHERE id=:id AND tenant_id=:t"
                        + scope_sql,
                        id=parent,
                        t=tenant,
                        **scope_params,
                    )
                )
            name = await self.validate_folder_name(c, tenant, parent, name)
            row = await one(
                c,
                """INSERT INTO knowledge_folders(
                    id,tenant_id,business_id,workspace_id,name,parent_id
                ) VALUES(:id,:t,:business_id,:workspace_id,:n,:p) RETURNING *""",
                id=uuid4(),
                t=tenant,
                **scope_values,
                n=name,
                p=parent,
            )
            await audit(c, tenant, actor, "knowledge.folder_created", row["id"])
            return row

    async def rename_folder(self, tenant, actor, folder, name):
        scope_sql, scope_params = resource_scope_clause(alias="f")
        async with self.engine.begin() as c:
            current = required(
                await one(
                    c,
                    "SELECT parent_id FROM knowledge_folders f WHERE id=:id AND tenant_id=:t"
                    + scope_sql,
                    id=folder,
                    t=tenant,
                    **scope_params,
                )
            )
            name = await self.validate_folder_name(c, tenant, current["parent_id"], name, folder)
            row = required(
                await one(
                    c,
                    "UPDATE knowledge_folders f SET name=:name WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " RETURNING f.*",
                    id=folder,
                    t=tenant,
                    name=name,
                    **scope_params,
                )
            )
            await audit(c, tenant, actor, "knowledge.folder_renamed", folder)
            return row

    async def delete_folder(self, tenant, actor, folder):
        scope_sql, scope_params = resource_scope_clause(alias="f")
        async with self.engine.begin() as c:
            required(
                await one(
                    c,
                    "SELECT id FROM knowledge_folders f WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " FOR UPDATE",
                    id=folder,
                    t=tenant,
                    **scope_params,
                )
            )
            occupied = await one(
                c,
                """SELECT 1 FROM knowledge_folders WHERE parent_id=:id
                UNION ALL SELECT 1 FROM knowledge_documents WHERE folder_id=:id AND processing<>'deleted'
                LIMIT 1""",
                id=folder,
            )
            if occupied:
                raise DomainError("knowledge_folder_not_empty", 409)
            await execute(
                c,
                "UPDATE knowledge_documents SET folder_id=NULL WHERE folder_id=:id AND processing='deleted'",
                id=folder,
            )
            await execute(c, "DELETE FROM knowledge_folders WHERE id=:id", id=folder)
            await audit(c, tenant, actor, "knowledge.folder_deleted", folder)

    async def list_documents(
        self,
        tenant,
        query="",
        folder=None,
        offset=0,
        kind=None,
        status=None,
        limit=20,
        *,
        referenced=None,
        include_deleted=True,
    ):
        scope_sql, scope_params = resource_scope_clause(alias="d")
        filters = (
            "d.tenant_id=:t"
            + scope_sql
            + " AND d.title ILIKE :q AND (CAST(:folder AS uuid) IS NULL OR d.folder_id=CAST(:folder AS uuid)) "
            "AND (CAST(:kind AS text) IS NULL OR lower(d.filename) LIKE :kind) "
            "AND (CAST(:status AS text) IS NULL OR d.processing=:status)"
        )
        filters += LEGACY_DOCUMENT
        if not include_deleted:
            filters += " AND d.processing<>'deleted'"
        if referenced is not None:
            filters += (
                " AND EXISTS (SELECT 1 FROM knowledge_links l "
                "WHERE l.document_id=d.id AND l.enabled) = :referenced"
            )
            scope_params = {**scope_params, "referenced": referenced}
        params = {
            "t": tenant,
            "q": "%" + query + "%",
            "folder": str(folder) if folder else None,
            "kind": "%." + kind.lower() if kind else None,
            "status": status,
            **scope_params,
        }
        async with self.engine.connect() as c:
            total = await one(
                c, "SELECT count(*) total FROM knowledge_documents d WHERE " + filters, **params
            )
            rows = await many(
                c,
                """SELECT d.id,d.title,d.filename,d.file_size,d.folder_id,d.processing,d.error_code,d.current_version,d.enabled,d.updated_at,d.created_by,
                (SELECT count(*) FROM knowledge_chunks ch WHERE ch.document_id=d.id AND ch.version=d.current_version) AS chunk_count,
                (SELECT count(*) FROM knowledge_links l WHERE l.document_id=d.id AND l.enabled) AS library_count,
                (SELECT count(*) FROM knowledge_links l WHERE l.document_id=d.id AND l.enabled AND l.published_version IS NOT NULL) AS published_library_count,
                (SELECT count(*) FROM knowledge_links l WHERE l.document_id=d.id AND l.enabled AND l.published_version IS DISTINCT FROM d.current_version) AS pending_library_count
                FROM knowledge_documents d WHERE """
                + filters
                + " ORDER BY d.updated_at DESC,d.id LIMIT :limit OFFSET :offset",
                **params,
                limit=limit,
                offset=offset,
            )
            return {"items": rows, "total": total["total"]}

    async def detail(
        self,
        tenant,
        did,
        offset=0,
        limit=20,
        revision=None,
        *,
        library_id=None,
        connection: AsyncConnection | None = None,
    ):
        async with transaction(self.engine, connection) as c:
            doc = await self.document(c, tenant, did)
            doc.pop("original", None)
            if revision is not None and revision != doc["current_version"]:
                raise DomainError("document_version_conflict", 409)
            version = await one(
                c,
                "SELECT version,chunking FROM knowledge_versions WHERE document_id=:d AND version=:v",
                d=did,
                v=doc["current_version"],
            )
            chunks = await many(
                c,
                "SELECT id,ordinal,content,source,enabled FROM knowledge_chunks WHERE document_id=:d AND version=:v ORDER BY ordinal LIMIT :limit OFFSET :offset",
                d=did,
                v=doc["current_version"],
                limit=limit,
                offset=offset,
            )
            count = await one(
                c,
                "SELECT count(*) total FROM knowledge_chunks WHERE document_id=:d AND version=:v",
                d=did,
                v=doc["current_version"],
            )
            links = await many(
                c,
                """SELECT l.*,k.name FROM knowledge_links l
                JOIN knowledge_bases k ON k.id=l.kb_id
                WHERE l.document_id=:d AND k.tenant_id=:t AND k.enabled
                  AND (CAST(:library_id AS uuid) IS NULL OR k.id=:library_id)"""
                + resource_scope_clause(alias="k")[0],
                d=did,
                t=tenant,
                library_id=library_id,
                **resource_scope_clause(alias="k")[1],
            )
            return {
                **doc,
                "version": version,
                "chunks": chunks,
                "libraries": links,
                "total": count["total"],
                "offset": offset,
                "limit": limit,
            }

    async def source(
        self, tenant, did, offset=0, revision=None, *, connection: AsyncConnection | None = None
    ):
        async with transaction(self.engine, connection) as c:
            doc = await self.document(c, tenant, did)
            if revision is not None and revision != doc["current_version"]:
                raise DomainError("document_version_conflict", 409)
            row = required(
                await one(
                    c,
                    "SELECT substring(content FROM :start FOR 10000) text,char_length(content) total FROM knowledge_versions WHERE document_id=:d AND version=:v",
                    start=offset + 1,
                    d=did,
                    v=doc["current_version"],
                )
            )
            return {**row, "offset": offset, "limit": 10000, "revision": doc["current_version"]}

    async def enqueue(self, c, tenant, kind, resource, config, scope=None):
        resolved = persisted_scope(tenant, scope)
        row = await one(
            c,
            """INSERT INTO knowledge_tasks(
                id,tenant_id,business_id,workspace_id,kind,resource_id,config
            )
            VALUES(:id,:t,:business_id,:workspace_id,:k,:r,CAST(:config AS jsonb))
            ON CONFLICT(tenant_id,business_id,workspace_id,kind,resource_id)
            WHERE status IN ('queued','running') DO NOTHING RETURNING *""",
            id=uuid4(),
            t=tenant,
            business_id=resolved.business_id,
            workspace_id=resolved.workspace_id,
            k=kind,
            r=resource,
            config=json.dumps(config, default=str),
        )
        if not row:
            raise DomainError("knowledge_task_already_active", 409)
        return row

    async def upload(
        self,
        tenant,
        actor,
        filename,
        content,
        folder,
        mode,
        kid,
        *,
        policy: ChunkingPolicy | None = None,
    ):
        filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
        if not filename or len(filename) > 200:
            raise DomainError("invalid_document_filename")
        validate_file_format(self.settings, filename)
        if not content or len(content) > self.settings.knowledge_upload_bytes:
            raise DomainError("document_size_exceeded", 413)
        if mode == "automatic" and not kid:
            raise DomainError("automatic_requires_knowledge_base")
        async with self.engine.begin() as c:
            if folder:
                required(
                    await one(
                        c,
                        "SELECT id FROM knowledge_folders f WHERE id=:id AND tenant_id=:t"
                        + resource_scope_clause(alias="f")[0],
                        id=folder,
                        t=tenant,
                        **resource_scope_clause(alias="f")[1],
                    )
                )
            base = await self.base(c, tenant, kid, True) if kid else None
            policy = policy or ChunkingPolicy.model_validate(
                base["settings"].get("chunking", {}) if base else {}
            )
            digest = hashlib.sha256(content).hexdigest()
            await execute(
                c, "SELECT pg_advisory_xact_lock(hashtextextended(:key,0))", key=tenant + digest
            )
            existing = await one(
                c,
                "SELECT id FROM knowledge_documents d WHERE tenant_id=:t"
                + resource_scope_clause(alias="d")[0]
                + " AND content_hash=:hash AND processing<>'deleted'",
                t=tenant,
                hash=digest,
                **resource_scope_clause(alias="d")[1],
            )
            if existing:
                raise DomainError("document_already_uploaded:" + str(existing["id"]), 409)
            did = uuid4()
            await execute(
                c,
                """INSERT INTO knowledge_documents(
                    id,tenant_id,business_id,workspace_id,title,folder_id,filename,file_size,
                    original,processing,created_by,content_hash
                )
                VALUES(
                    :id,:t,:business_id,:workspace_id,:name,:folder,:name,:size,:raw,
                    'queued',:actor,:hash
                )""",
                id=did,
                t=tenant,
                **resource_scope_values(),
                name=filename,
                folder=folder,
                size=len(content),
                raw=content,
                hash=digest,
                actor=actor,
            )
            task = await self.enqueue(
                c, tenant, "parse", did, {"mode": mode, "kb_id": kid, "policy": policy.model_dump()}
            )
            await audit(c, tenant, actor, "knowledge.file_uploaded", did)
            return {"id": did, "task_id": task["id"]}

    async def write_version(self, c, doc, pages, policy, chunks):
        version = (
            await one(
                c,
                "SELECT coalesce(max(version),0)+1 AS v FROM knowledge_versions WHERE document_id=:d",
                d=doc["id"],
            )
        )["v"]
        if not chunks:
            raise DomainError("document_has_no_chunks")
        if len(chunks) > 10000:
            raise DomainError("document_too_many_chunks", 413)
        await execute(
            c,
            """INSERT INTO knowledge_versions(document_id,version,content,chunking,pages)
            VALUES(:d,:v,:text,CAST(:policy AS jsonb),CAST(:pages AS jsonb))""",
            d=doc["id"],
            v=version,
            text="\n\n".join(p["text"] for p in pages),
            policy=policy.model_dump_json(),
            pages=json.dumps(pages),
        )
        for ordinal, chunk in enumerate(chunks):
            await execute(
                c,
                """INSERT INTO knowledge_chunks(id,document_id,version,ordinal,content,terms,source,enabled)
                VALUES(:id,:d,:v,:o,:text,to_tsvector('simple',:terms),CAST(:source AS jsonb),:enabled)""",
                id=uuid4(),
                d=doc["id"],
                v=version,
                o=ordinal,
                text=chunk["content"],
                terms=" ".join(tokens(chunk["content"])),
                source=json.dumps(chunk.get("source", {})),
                enabled=chunk.get("enabled", True),
            )
        await execute(
            c,
            "UPDATE knowledge_documents SET current_version=:v,processing='ready',error_code=NULL,updated_at=now() WHERE id=:d",
            v=version,
            d=doc["id"],
        )
        return version

    async def replace_file(self, tenant, actor, did, filename, content):
        filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
        if not filename or len(filename) > 200:
            raise DomainError("unsupported_document_format", 415)
        validate_file_format(self.settings, filename)
        if not content or len(content) > self.settings.knowledge_upload_bytes:
            raise DomainError("document_size_exceeded", 413)
        digest = hashlib.sha256(content).hexdigest()
        scope_sql, scope_params = resource_scope_clause(alias="d")
        async with self.engine.begin() as c:
            await execute(
                c, "SELECT pg_advisory_xact_lock(hashtextextended(:key,0))", key=tenant + digest
            )
            doc = await self.document(c, tenant, did, True)
            if doc["processing"] in {"queued", "running", "deleted"}:
                raise DomainError("document_not_replaceable", 409)
            if await one(
                c,
                "SELECT id FROM knowledge_documents d WHERE tenant_id=:t"
                + scope_sql
                + " AND content_hash=:hash AND processing<>'deleted'",
                t=tenant,
                hash=digest,
                **scope_params,
            ):
                raise DomainError("document_already_uploaded", 409)
            current = await one(
                c,
                "SELECT chunking FROM knowledge_versions WHERE document_id=:d AND version=:v",
                d=did,
                v=doc["current_version"],
            )
            policy = ChunkingPolicy.model_validate((current or {}).get("chunking") or {})
            task = await self.enqueue(
                c,
                tenant,
                "parse",
                did,
                {"mode": "manual", "kb_id": None, "policy": policy.model_dump()},
            )
            await execute(
                c,
                "UPDATE knowledge_documents SET filename=:name,title=:name,original=:content,file_size=:size,content_hash=:hash,processing='queued',error_code=NULL,updated_at=now() WHERE id=:d",
                name=filename,
                content=content,
                size=len(content),
                hash=digest,
                d=did,
            )
            await audit(c, tenant, actor, "knowledge.file_replaced", did)
            return {"id": did, "task_id": task["id"]}

    async def generate_chunks(self, tenant, did, pages, policy, connection=None, progress=None):
        if policy.strategy not in {"semantic", "llm_semantic"}:
            loop = asyncio.get_running_loop()
            last_report = 0.0

            def report(completed, total):
                nonlocal last_report
                import time

                now = time.monotonic()
                if progress and (completed == total or now - last_report >= 0.5):
                    asyncio.run_coroutine_threadsafe(
                        progress("chunking_pages", completed, total), loop
                    ).result()
                    last_report = now

            return await asyncio.to_thread(chunk_pages, pages, policy, report if progress else None)
        from .semantic import llm_semantic_chunks, semantic_chunks

        # The source and fixed model version are part of the cache identity.
        key = hashlib.sha256(
            ("semantic-v1:" + policy.model_dump_json() + json.dumps(pages, sort_keys=True)).encode()
        ).hexdigest()
        async with transaction(self.engine, connection) as cache:
            await self.document(cache, tenant, did, True)
            await execute(
                cache,
                "SELECT pg_advisory_xact_lock(hashtextextended(:key,9123))",
                key=str(did) + key,
            )
            row = await one(
                cache,
                """SELECT chunks FROM knowledge_semantic_cache
                WHERE document_id=:d AND cache_key=:key
                  AND tenant_id=:t AND business_id=:business_id AND workspace_id=:workspace_id""",
                d=did,
                t=tenant,
                **resource_scope_values(),
                key=key,
            )
            if row:
                return row["chunks"]
            split = llm_semantic_chunks if policy.strategy == "llm_semantic" else semantic_chunks
            chunks = await split(pages, policy, self.gateway, tenant, progress=progress)
            if len(chunks) > 10000:
                raise DomainError("document_too_many_chunks", 413)
            await execute(
                cache,
                """INSERT INTO knowledge_semantic_cache(
                    document_id,tenant_id,business_id,workspace_id,cache_key,chunks
                ) VALUES(:d,:t,:business_id,:workspace_id,:key,CAST(:chunks AS jsonb))""",
                d=did,
                t=tenant,
                **resource_scope_values(),
                key=key,
                chunks=json.dumps(chunks),
            )
            return chunks

    async def start_preview(self, tenant, actor, did, policy, revision):
        async with self.engine.begin() as c:
            await require_legacy_documents(c, tenant, [did])
            doc = await self.document(c, tenant, did)
            if doc["current_version"] != revision or doc["processing"] != "ready":
                raise DomainError("document_version_conflict", 409)
            task = await self.enqueue(
                c,
                tenant,
                "preview",
                did,
                {"revision": revision, "policy": policy.model_dump(mode="json")},
            )
            await audit(c, tenant, actor, "knowledge.preview_requested", did)
            return {"task_id": task["id"], "status": task["status"]}

    async def start_reprocess(self, tenant, actor, kid, did, policy):
        async with self.engine.begin() as c:
            await require_legacy_libraries(c, tenant, [kid])
            await require_legacy_documents(c, tenant, [did])
            doc = await self.document(c, tenant, did, True)
            await self.base(c, tenant, kid, True)
            link = await one(
                c,
                """
                SELECT COALESCE(draft_version,published_version) AS version
                FROM knowledge_links WHERE kb_id=:k AND document_id=:d AND enabled
            """,
                k=kid,
                d=did,
            )
            if (
                not doc["enabled"]
                or doc["processing"] != "ready"
                or not link
                or not link["version"]
            ):
                raise DomainError("document_not_ready", 409)
            task = await self.enqueue(
                c,
                tenant,
                "preview",
                did,
                {
                    "revision": doc["current_version"],
                    "policy": policy.model_dump(mode="json"),
                    "reprocess": {
                        "library_id": str(kid),
                        "version": link["version"],
                    },
                },
            )
            await audit(c, tenant, actor, "knowledge.reprocess_requested", did, kb_id=str(kid))
            return {"task_id": task["id"], "status": task["status"]}

    async def save_reprocessed_document(self, c, tenant, doc, config, pages, policy, chunks):
        kid = UUID(config["library_id"])
        await self.base(c, tenant, kid, True)
        link = await one(
            c,
            """
            SELECT COALESCE(draft_version,published_version) AS version
            FROM knowledge_links WHERE kb_id=:k AND document_id=:d AND enabled FOR UPDATE
        """,
            k=kid,
            d=doc["id"],
        )
        if not link or link["version"] != config["version"]:
            raise DomainError("document_version_conflict", 409)
        new_version = await self.write_version(c, doc, pages, policy, chunks)
        await execute(
            c,
            """
            UPDATE knowledge_links SET draft_version=:v WHERE kb_id=:k AND document_id=:d
        """,
            k=kid,
            d=doc["id"],
            v=new_version,
        )
        await execute(
            c,
            """
            UPDATE knowledge_bases SET revision=revision+1 WHERE id=:k
        """,
            k=kid,
        )
        await self.request_draft_index(c, kid)

    async def progress(self, task, stage, completed=None, total=None):
        async with self.engine.begin() as c:
            await self.live_task(c, task)
            await execute(
                c,
                "UPDATE knowledge_tasks SET progress=CAST(:p AS jsonb),updated_at=now() WHERE id=:id",
                id=task["id"],
                p=json.dumps({"stage": stage, "completed": completed, "total": total}),
            )

    async def preview_task(self, tenant, task):
        did = task["resource_id"]
        revision = task["config"]["revision"]
        reprocess = task["config"].get("reprocess")
        policy = ChunkingPolicy.model_validate(task["config"]["policy"])
        await self.progress(task, "chunking")
        async with self.engine.connect() as c:
            doc = await self.document(c, tenant, did)
            if doc["current_version"] != revision or doc["processing"] != "ready":
                raise DomainError("document_version_conflict", 409)
            version = required(
                await one(
                    c,
                    "SELECT pages,content FROM knowledge_versions WHERE document_id=:d AND version=:v",
                    d=did,
                    v=reprocess["version"] if reprocess else revision,
                )
            )

        async def report(stage, completed=None, total=None):
            await self.progress(task, stage, completed, total)

        pages = version["pages"] or [{"page_num": 1, "text": version["content"]}]
        chunks = await self.generate_chunks(
            tenant,
            did,
            pages,
            policy,
            progress=report,
        )
        if len(chunks) > 10000:
            raise DomainError("document_too_many_chunks", 413)
        await report("saving_preview", len(chunks), len(chunks))
        async with self.engine.begin() as c:
            await self.live_task(c, task)
            doc = await self.document(c, tenant, did, True)
            if doc["current_version"] != revision or doc["processing"] != "ready":
                raise DomainError("document_version_conflict", 409)
            if reprocess:
                await self.save_reprocessed_document(
                    c, tenant, doc, reprocess, pages, policy, chunks
                )
                await self.finish(c, task)
                return
            await execute(
                c,
                "UPDATE knowledge_tasks SET result=CAST(:r AS jsonb) WHERE id=:id",
                id=task["id"],
                r=json.dumps(chunks),
            )
            await self.finish(c, task)

    async def preview_result(
        self,
        tenant,
        tid,
        offset,
        limit,
        *,
        connection: AsyncConnection | None = None,
        authorized_document_id: UUID | None = None,
    ):
        scope_sql, scope_params = resource_scope_clause()
        async with transaction(self.engine, connection) as c:
            task = required(
                await one(
                    c,
                    "SELECT resource_id,status,config FROM knowledge_tasks WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " AND kind='preview' FOR SHARE",
                    id=tid,
                    t=tenant,
                    **scope_params,
                )
            )
            if authorized_document_id is not None and task["resource_id"] != authorized_document_id:
                raise DomainError("not_found", 404)
            if task["status"] != "completed":
                raise DomainError("knowledge_preview_not_ready", 409)
            doc = await self.document(c, tenant, task["resource_id"])
            if doc["current_version"] != task["config"]["revision"] or doc["processing"] != "ready":
                raise DomainError("document_version_conflict", 409)
            total = await one(
                c,
                "SELECT jsonb_array_length(result) AS total FROM knowledge_tasks WHERE id=:id AND tenant_id=:t"
                + scope_sql,
                id=tid,
                t=tenant,
                **scope_params,
            )
            rows = await many(
                c,
                "SELECT value FROM knowledge_tasks, jsonb_array_elements(result) WITH ORDINALITY AS item(value,n) WHERE id=:id AND tenant_id=:t"
                + scope_sql
                + " AND n>:o AND n<=:end ORDER BY n",
                id=tid,
                t=tenant,
                o=offset,
                end=offset + limit,
                **scope_params,
            )
            return {
                "chunks": [r["value"] for r in rows],
                "total": total["total"],
                "offset": offset,
                "limit": limit,
                "policy": task["config"]["policy"],
                "revision": task["config"]["revision"],
            }

    async def preview(
        self,
        tenant,
        did,
        policy,
        offset=0,
        limit=20,
        revision=None,
        *,
        connection: AsyncConnection | None = None,
    ):
        async with transaction(self.engine, connection) as c:
            doc = await self.document(c, tenant, did)
            if revision is not None and revision != doc["current_version"]:
                raise DomainError("document_version_conflict", 409)
            v = required(
                await one(
                    c,
                    "SELECT * FROM knowledge_versions WHERE document_id=:d AND version=:v",
                    d=did,
                    v=doc["current_version"],
                )
            )
        pages = v["pages"] or [{"page_num": 1, "text": v["content"]}]
        try:
            chunks = await self.generate_chunks(tenant, did, pages, policy, connection=connection)
        except ValueError as exc:
            raise DomainError(str(exc)) from exc
        if len(chunks) > 10000:
            raise DomainError("document_too_many_chunks", 413)
        return {
            "chunks": chunks[offset : offset + limit],
            "total": len(chunks),
            "offset": offset,
            "limit": limit,
            "revision": doc["current_version"],
            "policy": policy.model_dump(),
        }

    async def save_draft(self, tenant, actor, did, body):
        async with self.engine.begin() as c:
            await require_legacy_documents(c, tenant, [did])
            doc = await self.document(c, tenant, did, True)
            if doc["current_version"] != body.revision:
                raise DomainError("document_version_conflict", 409)
            if doc["processing"] in {"queued", "running"}:
                raise DomainError("document_processing", 409)
            v = required(
                await one(
                    c,
                    "SELECT * FROM knowledge_versions WHERE document_id=:d AND version=:v",
                    d=did,
                    v=body.revision,
                )
            )
            pages = v["pages"] or [{"page_num": 1, "text": v["content"]}]
            try:
                chunks = (
                    [ch.model_dump() for ch in body.chunks]
                    if body.chunks is not None
                    else await self.generate_chunks(tenant, did, pages, body.policy, c)
                )
            except ValueError as exc:
                raise DomainError(str(exc)) from exc
            if body.offset is not None:
                if body.chunks is None or not body.replace_count:
                    raise DomainError("invalid_chunk_page", 422)
                if body.regenerate:
                    existing = await self.generate_chunks(tenant, did, pages, body.policy, c)
                else:
                    if body.policy != ChunkingPolicy.model_validate(v["chunking"]):
                        raise DomainError("chunk_policy_requires_preview", 409)
                    existing = await many(
                        c,
                        "SELECT content,source,enabled FROM knowledge_chunks WHERE document_id=:d AND version=:v ORDER BY ordinal",
                        d=did,
                        v=body.revision,
                    )
                if body.offset + body.replace_count > len(existing):
                    raise DomainError("invalid_chunk_page", 422)
                chunks = (
                    existing[: body.offset] + chunks + existing[body.offset + body.replace_count :]
                )
            version = await self.write_version(c, doc, pages, body.policy, chunks)
            await audit(c, tenant, actor, "knowledge.draft_saved", did, version=version)
            return {"id": did, "version": version}

    async def submit_review(self, tenant, actor, kid, did):
        async with self.engine.begin() as c:
            await self.base(c, tenant, kid, True)
            doc = await self.document(c, tenant, did, True)
            if doc["processing"] != "ready" or not doc["enabled"]:
                raise DomainError("document_not_ready", 409)
            link = required(
                await one(
                    c,
                    "SELECT draft_version FROM knowledge_links WHERE kb_id=:k AND document_id=:d AND enabled",
                    k=kid,
                    d=did,
                )
            )
            version = link["draft_version"]
            existing = await one(
                c,
                """SELECT id FROM knowledge_reviews WHERE tenant_id=:t AND kb_id=:k
                AND document_id=:d AND version=:v AND status='pending'""",
                t=tenant,
                k=kid,
                d=did,
                v=version,
            )
            if existing:
                return existing
            quality = await one(
                c,
                """SELECT length(content) AS content_chars,
                (SELECT count(*) FROM knowledge_chunks WHERE document_id=:d AND version=:v AND enabled) AS chunk_count
                FROM knowledge_versions WHERE document_id=:d AND version=:v""",
                d=did,
                v=version,
            )
            review_id = uuid4()
            await execute(
                c,
                """INSERT INTO knowledge_reviews(id,tenant_id,kb_id,document_id,version,source,submitter,quality_report)
                VALUES(:id,:t,:k,:d,:v,'manual',:actor,CAST(:quality AS jsonb))""",
                id=review_id,
                t=tenant,
                k=kid,
                d=did,
                v=version,
                actor=actor,
                quality=json.dumps(dict(quality or {})),
            )
            await audit(
                c,
                tenant,
                actor,
                "knowledge.review_submitted",
                review_id,
                document_id=str(did),
                kb_id=str(kid),
            )
            return {"id": review_id}

    async def link(self, tenant, actor, kid, dids):
        async with self.engine.begin() as c:
            await require_legacy_libraries(c, tenant, [kid])
            await require_legacy_documents(c, tenant, dids)
            await self.base(c, tenant, kid, True)
            linked, skipped = [], []
            for did in sorted(set(dids)):
                doc = await self.document(c, tenant, did, True)
                if doc["processing"] != "ready":
                    skipped.append({"document_id": str(did), "reason": "document_not_ready"})
                    continue
                await execute(
                    c,
                    """INSERT INTO knowledge_links(kb_id,document_id,draft_version)
                    VALUES(:k,:d,:v) ON CONFLICT(kb_id,document_id) DO UPDATE SET draft_version=:v""",
                    k=kid,
                    d=did,
                    v=doc["current_version"],
                )
                await audit(c, tenant, actor, "knowledge.document_linked", did, kb_id=str(kid))
                linked.append({"document_id": str(did), "version": doc["current_version"]})
            if linked:
                await execute(
                    c, "UPDATE knowledge_bases SET revision=revision+1 WHERE id=:k", k=kid
                )
                await self.request_draft_index(c, kid)
            return {"linked": linked, "skipped": skipped}

    async def library_versions(self, tenant, kid):
        scope_sql, scope_params = resource_scope_clause(alias="d")
        async with self.engine.connect() as c:
            await require_legacy_libraries(c, tenant, [kid])
            await self.base(c, tenant, kid)
            return await many(
                c,
                """SELECT v.document_id,d.title,v.version,v.created_at,
                v.version=l.published_version AS published
                FROM knowledge_links l JOIN knowledge_documents d ON d.id=l.document_id
                JOIN knowledge_versions v ON v.document_id=d.id
                WHERE l.kb_id=:k AND l.enabled AND d.tenant_id=:t
                  AND v.version <= GREATEST(l.draft_version,l.published_version)"""
                + scope_sql
                + " ORDER BY v.created_at DESC,v.document_id,v.version DESC LIMIT 200",
                t=tenant,
                k=kid,
                **scope_params,
            )

    async def library_audit(self, tenant, kid):
        scope_sql, scope_params = resource_scope_clause(alias="a")
        async with self.engine.connect() as c:
            await require_legacy_libraries(c, tenant, [kid])
            await self.base(c, tenant, kid)
            return await many(
                c,
                """SELECT a.id,a.actor,a.action,a.created_at FROM audit_records a
                WHERE a.tenant_id=:t AND (a.resource=:kid OR a.details->>'kb_id'=:kid)"""
                + scope_sql
                + " ORDER BY a.created_at DESC,a.id DESC LIMIT 100",
                t=tenant,
                kid=str(kid),
                **scope_params,
            )

    async def library_document_markdown(
        self, tenant: str, kid: UUID, did: UUID, *, connection: AsyncConnection | None = None
    ) -> dict:
        scope_sql, scope_params = resource_scope_clause(alias="d")
        async with transaction(self.engine, connection) as c:
            await self.base(c, tenant, kid)
            return required(
                await one(
                    c,
                    """SELECT v.content,d.filename,d.title,v.version FROM knowledge_links l
                    JOIN knowledge_documents d ON d.id=l.document_id
                    JOIN knowledge_versions v ON v.document_id=d.id
                        AND v.version=COALESCE(l.draft_version,l.published_version)
                    WHERE l.kb_id=:k AND l.document_id=:d AND d.tenant_id=:t
                      AND l.enabled AND d.enabled"""
                    + scope_sql,
                    k=kid,
                    d=did,
                    t=tenant,
                    **scope_params,
                ),
                "document_markdown_unavailable",
            )

    async def request_draft_index(self, c, kid: UUID) -> None:
        await execute(
            c,
            """UPDATE knowledge_bases SET draft_index_requested=true
                WHERE id=:k AND settings->>'mode' IN ('vector','hybrid')
                  AND EXISTS (
                    SELECT 1 FROM knowledge_links l JOIN knowledge_documents d ON d.id=l.document_id
                    WHERE l.kb_id=:k AND l.enabled AND d.enabled AND l.draft_version IS NOT NULL
                  )""",
            k=kid,
        )

    async def edit_library_chunk(
        self, tenant: str, actor: str, kid: UUID, chunk_id: UUID, content: str
    ) -> dict:
        async with self.engine.begin() as c:
            await require_legacy_libraries(c, tenant, [kid])
            await self.base(c, tenant, kid)
            target = await one(
                c,
                """SELECT ch.document_id,ch.version FROM knowledge_links l
                   JOIN knowledge_chunks ch ON ch.document_id=l.document_id
                     AND ch.version=COALESCE(l.draft_version,l.published_version)
                   WHERE l.kb_id=:k AND l.enabled AND ch.id=:chunk AND ch.enabled""",
                k=kid,
                chunk=chunk_id,
            )
            if not target:
                raise DomainError("knowledge_chunk_version_conflict", 409)
            did, version = target["document_id"], target["version"]
            doc = await self.document(c, tenant, did, True)
            if doc["processing"] != "ready" or not doc["enabled"]:
                raise DomainError("document_not_ready", 409)
            await self.base(c, tenant, kid, True)
            link = await one(
                c,
                """
                SELECT COALESCE(draft_version,published_version) AS version
                FROM knowledge_links WHERE kb_id=:k AND document_id=:d AND enabled FOR UPDATE
            """,
                k=kid,
                d=did,
            )
            if not link or link["version"] != version:
                raise DomainError("knowledge_chunk_version_conflict", 409)
            stored = required(
                await one(
                    c,
                    """
                SELECT content,chunking,pages FROM knowledge_versions WHERE document_id=:d AND version=:v
            """,
                    d=did,
                    v=version,
                )
            )
            chunks = await many(
                c,
                """
                SELECT id,content,source,enabled FROM knowledge_chunks
                WHERE document_id=:d AND version=:v ORDER BY ordinal
            """,
                d=did,
                v=version,
            )
            current = next(row for row in chunks if row["id"] == chunk_id)
            if current["content"] == content:
                return {"version": version}
            current["content"] = content
            pages = stored["pages"] or [{"page_num": 1, "text": stored["content"]}]
            revision = await self.write_version(
                c, doc, pages, ChunkingPolicy.model_validate(stored["chunking"]), chunks
            )
            await execute(
                c,
                """
                UPDATE knowledge_links SET draft_version=:v WHERE kb_id=:k AND document_id=:d
            """,
                k=kid,
                d=did,
                v=revision,
            )
            await execute(c, "UPDATE knowledge_bases SET revision=revision+1 WHERE id=:k", k=kid)
            await self.request_draft_index(c, kid)
            await audit(c, tenant, actor, "knowledge.chunk_edited", chunk_id, kb_id=str(kid))
            return {"version": revision}

    async def library_chunks(
        self,
        tenant: str,
        kid: UUID,
        view: Literal["working", "published"],
        document_id: UUID | None,
        query: str,
        limit: int,
        offset: int,
    ) -> dict:
        scope_sql, scope_params = resource_scope_clause(alias="d")
        # The working view uses the same linked version as the library summary.
        rows = (
            """
            FROM knowledge_links l
            JOIN knowledge_documents d ON d.id=l.document_id
            JOIN knowledge_chunks ch ON ch.document_id=d.id AND ch.version=
                CASE WHEN :published THEN l.published_version
                ELSE COALESCE(l.draft_version,l.published_version) END
            WHERE l.kb_id=:k AND d.tenant_id=:t AND l.enabled AND d.enabled AND ch.enabled
              AND (CAST(:document AS uuid) IS NULL OR d.id=CAST(:document AS uuid))
              AND (CAST(:query AS text)='' OR strpos(lower(ch.content),lower(:query))>0)
        """
            + scope_sql
        )
        params = {
            "k": kid,
            "t": tenant,
            "published": view == "published",
            "document": document_id,
            "query": query.strip(),
            **scope_params,
        }
        async with self.engine.connect() as c:
            await require_legacy_libraries(c, tenant, [kid])
            await self.base(c, tenant, kid)
            total = await one(c, "SELECT count(*) AS total " + rows, **params)
            items = await many(
                c,
                """SELECT ch.id,ch.ordinal,ch.content,ch.source,d.id AS document_id,
                          d.title,ch.version,COALESCE(ch.version=l.published_version,false) AS published """
                + rows
                + " ORDER BY d.title,d.id,ch.ordinal,ch.id LIMIT :limit OFFSET :offset",
                **params,
                limit=limit,
                offset=offset,
            )
        return {"items": items, "total": total["total"]}

    async def assign_default_embedding(self, c, tenant: str, base: dict) -> dict:
        # A missing field identifies legacy settings. A deliberate keyword-only
        # choice has an explicit null, which must survive reads and imports.
        if "embedding" in base["settings"]:
            return base
        profiles = await many(
            c,
            """SELECT id,published_version FROM gateway_profiles
            WHERE tenant_id=:t AND enabled AND NOT archived
              AND published_version IS NOT NULL AND spec->>'operation'='embed'
            ORDER BY created_at,id LIMIT 200""",
            t=tenant,
        )
        for profile in profiles:
            try:
                version = profile["published_version"]
                catalog = self.gateway.catalog
                snapshot = await catalog.resolve(tenant, profile["id"], version, c)
                if snapshot["spec"]["operation"] != "embed" or not snapshot["routes"]:
                    continue
                route = snapshot["routes"][0]
                if route["connection"]["protocol"] != "demo":
                    await catalog.credential_for(
                        tenant, route["connection_id"], route["connection"]
                    )
            except DomainError:
                continue
            settings = {
                **base["settings"],
                "mode": "hybrid"
                if base["settings"].get("mode", "keyword") == "keyword"
                else base["settings"]["mode"],
                "embedding": {"id": str(profile["id"]), "version": version},
            }
            changed = await one(
                c,
                """UPDATE knowledge_bases SET settings=CAST(:settings AS jsonb),revision=revision+1
                WHERE id=:k AND revision=:revision AND NOT (settings ? 'embedding')
                RETURNING *""",
                k=base["id"],
                revision=base["revision"],
                settings=json.dumps(settings),
            )
            if changed:
                await self.request_draft_index(c, base["id"])
                return await self.base(c, tenant, base["id"])
            return await self.base(c, tenant, base["id"])
        return base

    async def library(self, tenant, kid):
        base_scope_sql, base_scope_params = resource_scope_clause(alias="k")
        document_scope_sql, document_scope_params = resource_scope_clause(alias="d")
        task_scope_sql, task_scope_params = resource_scope_clause()
        index_scope_sql, index_scope_params = resource_scope_clause(alias="i")
        document_params = {**base_scope_params, **document_scope_params}
        readiness_params = {
            **index_scope_params,
            **base_scope_params,
            **document_scope_params,
        }
        async with self.engine.begin() as c:
            await require_legacy_libraries(c, tenant, [kid])
            base = await self.assign_default_embedding(c, tenant, await self.base(c, tenant, kid))
            documents = await many(
                c,
                """SELECT l.*,d.title,d.current_version,d.processing,d.enabled document_enabled,
                d.original IS NOT NULL AS has_original,
                v.chunking AS document_chunking,v.chunking->>'strategy' AS chunking_strategy,
                (SELECT count(*) FROM knowledge_chunks ch WHERE ch.document_id=d.id AND ch.version=COALESCE(l.draft_version,l.published_version) AND ch.enabled) chunk_count
                 FROM knowledge_links l
                 JOIN knowledge_documents d ON d.id=l.document_id
                 LEFT JOIN knowledge_versions v ON v.document_id=d.id
                    AND v.version=COALESCE(l.draft_version,l.published_version)
                 JOIN knowledge_bases k ON k.id=l.kb_id
                 WHERE l.kb_id=:k AND k.tenant_id=:t"""
                + base_scope_sql
                + document_scope_sql
                + " ORDER BY d.title",
                k=kid,
                t=tenant,
                **document_params,
            )
            tasks = await many(
                c,
                "SELECT id,status,error_code,created_at,updated_at,progress FROM knowledge_tasks WHERE tenant_id=:t"
                + task_scope_sql
                + " AND kind='index' AND resource_id=:k ORDER BY created_at DESC LIMIT 10",
                t=tenant,
                k=kid,
                **task_scope_params,
            )
            readiness = await one(
                c,
                """SELECT
                EXISTS(
                    SELECT 1 FROM knowledge_vector_indexes i
                    WHERE i.kb_id=:k AND i.tenant_id=:t"""
                + index_scope_sql
                + """
                ) vector_ready,
                (SELECT count(*) FROM knowledge_links l
                 JOIN knowledge_documents d ON d.id=l.document_id
                 JOIN knowledge_bases k ON k.id=l.kb_id
                 WHERE l.kb_id=:k AND k.tenant_id=:t"""
                + base_scope_sql
                + document_scope_sql
                + """ AND l.enabled AND d.enabled AND l.published_version IS NOT NULL
                ) published_document_count""",
                k=kid,
                t=tenant,
                **readiness_params,
            )
            active = next((task for task in tasks if task["status"] in {"queued", "running"}), None)
            for doc in documents:
                doc["embedded_chunk_count"] = 0
                doc["embedding_count_source"] = "none"
                if (
                    not doc["enabled"]
                    or not doc["document_enabled"]
                    or base["settings"].get("mode", "keyword") == "keyword"
                ):
                    continue
                if active or base["draft_index_requested"]:
                    progress = (active or {}).get("progress") or {}
                    item = progress.get("documents", {}).get(str(doc["document_id"]), {})
                    doc["embedding_count_source"] = "building"
                    if (
                        progress.get("revision") == base["revision"]
                        and item.get("version") == doc["draft_version"]
                    ):
                        doc["embedded_chunk_count"] = min(item["completed"], doc["chunk_count"])
                    elif active and active["status"] == "running" and not progress:
                        doc["embedded_chunk_count"] = None
                elif (base["draft_vector_index"] or {}).get("revision") == base["revision"] and (
                    base["draft_vector_index"] or {}
                ).get("backend") == self.vector.backend.name:
                    doc["embedded_chunk_count"] = doc["chunk_count"]
                    doc["embedding_count_source"] = "draft"
                elif (
                    readiness["vector_ready"]
                    and doc["published_version"] == doc["draft_version"]
                    and base["published_settings"].get("embedding")
                    == base["settings"].get("embedding")
                    and base["published_settings"].get("mode", "keyword") != "keyword"
                ):
                    doc["embedded_chunk_count"] = doc["chunk_count"]
                    doc["embedding_count_source"] = "published"
            base.pop("draft_vector_index", None)
            return {**base, "documents": documents, "tasks": tasks, **readiness}

    async def publish(self, tenant, actor, kid, connection=None):
        async with transaction(self.engine, connection) as c:
            base = await self.base(c, tenant, kid, True)
            links = await many(
                c,
                "SELECT document_id,draft_version FROM knowledge_links WHERE kb_id=:k AND enabled ORDER BY document_id",
                k=kid,
            )
            if not links:
                raise DomainError("knowledge_base_empty")
            task = await self.enqueue(
                c,
                tenant,
                "index",
                kid,
                {
                    "revision": base["revision"],
                    "settings": base["settings"],
                    "manifest": {str(l["document_id"]): l["draft_version"] for l in links},
                },
            )
            await audit(c, tenant, actor, "knowledge.publish_requested", kid)
            return {"task_id": task["id"], "status": task["status"]}

    async def mutate_document(
        self,
        tenant,
        actor,
        did,
        folder=None,
        enabled=None,
        delete=False,
        *,
        only_unreferenced=False,
    ):
        folder_scope_sql, folder_scope_params = resource_scope_clause(alias="f")
        async with self.engine.begin() as c:
            await self.document(c, tenant, did, True)
            if folder:
                required(
                    await one(
                        c,
                        "SELECT id FROM knowledge_folders f WHERE id=:id AND tenant_id=:t"
                        + folder_scope_sql,
                        id=folder,
                        t=tenant,
                        **folder_scope_params,
                    )
                )
            if delete:
                if only_unreferenced and await one(
                    c,
                    "SELECT 1 FROM knowledge_links WHERE document_id=:d AND enabled LIMIT 1",
                    d=did,
                ):
                    raise DomainError("document_has_library_references", 409)
                # Logical deletion immediately hides every published association and preserves history.
                await execute(
                    c,
                    "UPDATE knowledge_documents SET enabled=false,processing='deleted',original=NULL,updated_at=now() WHERE id=:d",
                    d=did,
                )
                await execute(
                    c, "UPDATE knowledge_links SET enabled=false WHERE document_id=:d", d=did
                )
                await execute(
                    c,
                    "UPDATE knowledge_tasks SET cancel_requested=true,updated_at=now(),status=CASE WHEN status='queued' THEN 'cancelled' ELSE status END WHERE resource_id=:d AND kind IN ('parse','preview') AND status IN ('queued','running')",
                    d=did,
                )
            elif enabled is not None:
                await execute(
                    c,
                    "UPDATE knowledge_documents SET enabled=:enabled,updated_at=now() WHERE id=:d AND processing<>'deleted'",
                    d=did,
                    enabled=enabled,
                )
            else:
                await execute(
                    c,
                    "UPDATE knowledge_documents SET folder_id=:f,updated_at=now() WHERE id=:d",
                    f=folder,
                    d=did,
                )
            await audit(c, tenant, actor, "knowledge.document_changed", did, deleted=delete)
            return {"ok": True}

    async def tasks(self, tenant, document_id=None, library_id=None):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.connect() as c:
            if document_id is not None:
                await require_legacy_documents(c, tenant, [document_id])
            if library_id is not None:
                await require_legacy_libraries(c, tenant, [library_id])
                await self.base(c, tenant, library_id)
            return await many(
                c,
                "SELECT id,kind,resource_id,status,attempts,error_code,cancel_requested,progress,updated_at "
                "FROM knowledge_tasks task WHERE tenant_id=:t"
                + scope_sql
                + LEGACY_TASK
                + """
                AND (CAST(:d AS uuid) IS NULL OR resource_id=CAST(:d AS uuid))
                AND (CAST(:k AS uuid) IS NULL OR
                    (kind='index' AND resource_id=CAST(:k AS uuid)) OR
                    (kind IN ('parse','preview') AND (
                        config->>'kb_id'=CAST(:k AS text) OR resource_id IN (
                            SELECT document_id FROM knowledge_links WHERE kb_id=CAST(:k AS uuid) AND enabled
                        )
                    ))
                ) ORDER BY created_at DESC,id LIMIT 100""",
                t=tenant,
                d=document_id,
                k=str(library_id) if library_id is not None else None,
                **scope_params,
            )

    async def task_action(self, tenant, actor, tid, action):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            task = required(
                await one(
                    c,
                    "SELECT task.* FROM knowledge_tasks task WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + LEGACY_TASK
                    + " FOR UPDATE",
                    id=tid,
                    t=tenant,
                    **scope_params,
                )
            )
            if action == "retry":
                if task["status"] not in {"failed", "cancelled"}:
                    raise DomainError("job_not_retryable", 409)
                if task["kind"] == "parse":
                    doc = await self.document(c, tenant, task["resource_id"])
                    if doc["processing"] == "deleted":
                        raise DomainError("document_deleted", 409)
                    await execute(
                        c,
                        "UPDATE knowledge_documents SET processing='queued',error_code=NULL WHERE id=:d"
                        + scope_sql,
                        d=doc["id"],
                        **scope_params,
                    )
                return await self.enqueue(
                    c, tenant, task["kind"], task["resource_id"], task["config"]
                )
            await execute(
                c,
                "UPDATE knowledge_tasks SET cancel_requested=true,updated_at=now(),status=CASE WHEN status='queued' THEN 'cancelled' ELSE status END WHERE id=:id"
                + scope_sql
                + " AND status IN ('queued','running')",
                id=tid,
                **scope_params,
            )
            if task["kind"] == "parse" and task["status"] == "queued":
                await execute(
                    c,
                    "UPDATE knowledge_documents SET processing='cancelled' WHERE id=:d"
                    + scope_sql
                    + " AND processing<>'deleted'",
                    d=task["resource_id"],
                    **scope_params,
                )
            await audit(c, tenant, actor, "knowledge.task_cancelled", tid)
            return {"ok": True}

    async def run_next(self, tenant):
        owner = uuid4()
        async with self.engine.begin() as c:
            pending = await many(
                c,
                """SELECT id,business_id,workspace_id,draft_index_requested FROM knowledge_bases k
                WHERE tenant_id=:t AND (index_requested OR draft_index_requested) AND enabled
                  AND NOT EXISTS(
                    SELECT 1 FROM knowledge_tasks j
                    WHERE j.resource_id=k.id AND j.kind='index'
                      AND j.status IN ('queued','running')
                  ) FOR UPDATE SKIP LOCKED""",
                t=tenant,
            )
            for base in pending:
                await self.enqueue(
                    c,
                    tenant,
                    "index",
                    base["id"],
                    {"draft_only": base["draft_index_requested"]},
                    BusinessScope(
                        tenant_id=tenant,
                        business_id=base["business_id"],
                        workspace_id=base["workspace_id"],
                    ),
                )
                await execute(
                    c,
                    """UPDATE knowledge_bases SET draft_index_requested=false,
                       index_requested=CASE WHEN :draft THEN index_requested ELSE false END
                       WHERE id=:k""",
                    k=base["id"],
                    draft=base["draft_index_requested"],
                )
            recovered = await many(
                c,
                """UPDATE knowledge_tasks SET status=CASE WHEN cancel_requested THEN 'cancelled' WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,
                owner=NULL,error_code='worker_lease_expired' WHERE tenant_id=:t AND status='running' AND lease_until<now() RETURNING resource_id,kind,status""",
                t=tenant,
            )
            for recovered_task in recovered:
                if recovered_task["kind"] == "parse":
                    await execute(
                        c,
                        "UPDATE knowledge_documents SET processing=:status,error_code='worker_lease_expired' WHERE id=:id AND processing<>'deleted'",
                        status=recovered_task["status"],
                        id=recovered_task["resource_id"],
                    )
            task = await one(
                c,
                """UPDATE knowledge_tasks SET status='running',owner=:o,attempts=attempts+1,lease_until=now()+interval '120 seconds',updated_at=now()
                WHERE id=(SELECT id FROM knowledge_tasks WHERE tenant_id=:t AND status='queued' ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *""",
                o=owner,
                t=tenant,
            )
        if not task:
            await self.vector.cleanup(tenant)
            return False

        scope_token = bind_scope(
            BusinessScope(
                tenant_id=tenant,
                business_id=task["business_id"],
                workspace_id=task["workspace_id"],
            )
        )

        async def heartbeat():
            while True:
                await asyncio.sleep(20)
                async with self.engine.begin() as c:
                    live = await one(
                        c,
                        "UPDATE knowledge_tasks SET lease_until=now()+interval '120 seconds' WHERE id=:id AND owner=:o AND status='running' AND lease_until>now() AND NOT cancel_requested RETURNING id",
                        id=task["id"],
                        o=owner,
                    )
                if not live:
                    return

        heart = asyncio.create_task(heartbeat())
        try:
            async with asyncio.timeout(600):
                if task["kind"] == "parse":
                    await self.parse_task(tenant, task)
                elif task["kind"] == "preview":
                    await self.preview_task(tenant, task)
                else:
                    await self.vector.publish_workspace(tenant, task, self)
        except Exception as exc:  # noqa: BLE001 -- task errors are persisted without provider payloads
            async with self.engine.begin() as c:
                changed = await one(
                    c,
                    "UPDATE knowledge_tasks SET status=CASE WHEN cancel_requested THEN 'cancelled' ELSE 'failed' END,error_code=:error,updated_at=now() WHERE id=:id AND owner=:o AND status='running' RETURNING status",
                    id=task["id"],
                    o=owner,
                    error=getattr(exc, "code", "knowledge_processing_failed"),
                )
                if changed and task["kind"] == "parse":
                    await execute(
                        c,
                        "UPDATE knowledge_documents SET processing=:status,error_code=:e WHERE id=:d AND processing<>'deleted'",
                        status=changed["status"],
                        e=getattr(exc, "code", "knowledge_processing_failed"),
                        d=task["resource_id"],
                    )
        finally:
            heart.cancel()
            await asyncio.gather(heart, return_exceptions=True)
            reset_scope(scope_token)
        return True

    async def live_task(self, c, task):
        live = required(
            await one(
                c,
                "SELECT * FROM knowledge_tasks WHERE id=:id AND owner=:o AND status='running' AND lease_until>now() FOR UPDATE",
                id=task["id"],
                o=task["owner"],
            ),
            "knowledge_task_ownership_lost",
        )
        if live["cancel_requested"]:
            raise DomainError("knowledge_task_cancelled", 409)

    async def finish(self, c, task):
        await execute(
            c,
            "UPDATE knowledge_tasks SET status='completed',lease_until=NULL,updated_at=now(),error_code=NULL WHERE id=:id",
            id=task["id"],
        )

    async def parse_task(self, tenant, task):
        async with self.engine.begin() as c:
            await self.live_task(c, task)
            doc = await self.document(c, tenant, task["resource_id"], True)
            if doc["processing"] == "deleted":
                raise DomainError("document_deleted", 409)
            await execute(
                c,
                "UPDATE knowledge_documents SET processing='running',error_code=NULL WHERE id=:id",
                id=doc["id"],
            )
        if self.settings.knowledge_s3_bucket:
            from agent_platform.core_platform.platform_services.storage.objects import S3Archive

            await S3Archive(self.settings).put(
                "knowledge/"
                + tenant
                + "/"
                + str(doc["id"])
                + "/"
                + (doc["content_hash"] or "original"),
                bytes(doc["original"]),
            )
        await self.progress(task, "parsing")
        from .ingestion import ParsedPage

        parsed = await extract_pages(
            self.settings, self.client, doc["filename"], bytes(doc["original"])
        )
        pages = [ParsedPage.model_validate(page).model_dump(exclude_none=True) for page in parsed]
        if not pages or sorted(p["page_num"] for p in pages) != list(range(1, len(pages) + 1)):
            raise DomainError("invalid_parser_page_numbers")
        pages.sort(key=lambda p: p["page_num"])
        if (
            len(pages) > 10000
            or sum(len(p["text"]) for p in pages) > self.settings.knowledge_extracted_chars
        ):
            raise DomainError("extracted_text_too_large", 413)
        policy = ChunkingPolicy.model_validate(task["config"]["policy"])

        async def report(stage, completed=None, total=None):
            await self.progress(task, stage, completed, total)

        await report("chunking")
        chunks = await self.generate_chunks(tenant, doc["id"], pages, policy, progress=report)
        await report("saving_preview", len(chunks), len(chunks))
        async with self.engine.begin() as c:
            await self.live_task(c, task)
            doc = await self.document(c, tenant, doc["id"], True)
            version = await self.write_version(c, doc, pages, policy, chunks)
            kid = task["config"].get("kb_id")
            if kid:
                await self.base(c, tenant, kid, True)
                await execute(
                    c,
                    "INSERT INTO knowledge_links(kb_id,document_id,draft_version) VALUES(:k,:d,:v) ON CONFLICT(kb_id,document_id) DO UPDATE SET draft_version=:v",
                    k=kid,
                    d=doc["id"],
                    v=version,
                )
                await execute(
                    c, "UPDATE knowledge_bases SET revision=revision+1 WHERE id=:k", k=kid
                )
            if kid and task["config"]["mode"] == "automatic":
                await execute(
                    c, "UPDATE knowledge_bases SET index_requested=true WHERE id=:k", k=kid
                )
            elif kid:
                await self.request_draft_index(c, kid)
            await self.finish(c, task)
