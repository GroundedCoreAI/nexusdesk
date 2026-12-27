"""Protected ReAct disclosure and provenance for a single restored Run."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.agent_runtime.schemas import RuntimeFault
from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.authorization.resources import KNOWLEDGE_QUERY_RESOURCE
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.extension_contracts import ToolExecutionResult

from .acl_legacy import require_legacy_libraries
from .acl_reads import AclReads, ReadPermit
from .retrieval import Retrieval
from .wiki.runtime import employee_hits, verify_pages

PROVENANCE = "protected_knowledge_sources"
MAX_SOURCES = 100


class KnowledgeSource(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kb_id: UUID
    document_id: UUID
    chunk_id: UUID
    version: int = Field(gt=0)
    page_id: UUID | None = None
    page_version: int | None = Field(default=None, gt=0)


class ProtectedKnowledgeRun:
    def __init__(
        self,
        binding: RunBinding,
        libraries: tuple[UUID, ...],
        reads: AclReads,
        retrieval: Retrieval,
        ttl_seconds: int | None,
        *,
        workspace=None,
        strategies=None,
        legacy=False,
    ) -> None:
        self.workspace = workspace
        self.strategies = strategies or {}
        self.legacy = legacy
        self.binding = binding
        self.libraries = libraries
        self.reads = reads
        self.retrieval = retrieval
        self.ttl_seconds = ttl_seconds
        self.omitted_messages = 0
        self.source_lock = asyncio.Lock()
        self.sources: set[KnowledgeSource] = set()
        self.grants = GrantRepository(reads.engine)
        self.principal = Principal(
            tenant=binding.tenant_id,
            role=binding.role,
            actor=binding.principal_id,
            user_id=binding.principal_id,
            auth_source="local",
            business_id=binding.business_id,
            workspace_id=binding.workspace_id,
        )

    @staticmethod
    def _metadata(sources: set[KnowledgeSource]) -> list[dict]:
        return [
            source.model_dump(mode="json", exclude_none=True)
            for source in sorted(
                sources,
                key=lambda item: (
                    item.kb_id,
                    item.document_id,
                    item.version,
                    item.chunk_id,
                    str(item.page_id),
                    item.page_version or 0,
                ),
            )
        ]

    def history_metadata(self) -> dict[str, object]:
        return {PROVENANCE: self._metadata(self.sources)}

    async def search(
        self, query: str, emit: Callable[[str, dict], Awaitable[None]] | None
    ) -> ToolExecutionResult:
        if emit is None:
            raise DomainError("LEDGER_WRITE_FAILED", 503)
        start = monotonic()
        hits, routes = await employee_hits(self, query)
        sources = set()
        data = []
        for hit in hits:
            item = {
                "title": hit["title"],
                "version": hit["version"],
                "excerpt": hit["excerpt"],
                "document_id": str(hit["document_id"]),
            }
            if hit.get("page_id"):
                item.update(
                    page_id=str(hit["page_id"]),
                    version=hit["page_version"],
                    retrieval="wiki",
                    evidence=[ref.model_dump(mode="json") for ref in hit["evidence"]],
                )
                for ref in hit["evidence"]:
                    sources.add(
                        KnowledgeSource(
                            kb_id=hit["knowledge_base_ids"][0],
                            document_id=ref.document_id,
                            chunk_id=ref.chunk_id,
                            version=ref.published_version,
                            page_id=hit["page_id"],
                            page_version=hit["page_version"],
                        )
                    )
            else:
                for kid in hit["knowledge_base_ids"]:
                    sources.add(
                        KnowledgeSource(
                            kb_id=kid,
                            document_id=hit["document_id"],
                            chunk_id=hit["chunk_id"],
                            version=hit["version"],
                        )
                    )
            data.append(item)
        async with self.source_lock:
            if len(self.sources | sources) > MAX_SOURCES:
                raise DomainError("ACL_REPLAY_BUDGET_EXCEEDED", 403)
            async with self.disclosure(sources):
                event = self._metadata(sources)
                if self.strategies:
                    for src in event:
                        src["strategy"] = self.strategies.get(src["kb_id"], "rag")
                        src["retrieval"] = "wiki" if src.get("page_id") else "rag"
                payload = {"sources": event}
                if routes:
                    payload.update(
                        routes=routes, duration_ms=round(1000 * (monotonic() - start), 1)
                    )
                await emit("knowledge.retrieved", payload)
                self.sources.update(sources)
        if not hits:
            return ToolExecutionResult(status="failed", error_code="ACL_DENY")
        return ToolExecutionResult(
            status="succeeded",
            data=data,
        )

    async def prepare_history(self, history: list[dict]) -> list[dict]:
        retained = []
        for user, assistant in zip(history[::2], history[1::2], strict=False):
            if (user.get("role"), assistant.get("role")) != ("user", "assistant"):
                continue
            refs = assistant.get(PROVENANCE)
            if (
                not isinstance(refs, list)
                or len(refs) > MAX_SOURCES
                or refs != user.get(PROVENANCE)
            ):
                continue
            try:
                sources = {KnowledgeSource.model_validate(item) for item in refs}
                if len(self.sources | sources) > MAX_SOURCES:
                    continue
                async with self.disclosure(sources):
                    retained.extend((user, assistant))
                    self.sources.update(sources)
            except ValidationError:
                continue
            except DomainError as exc:
                if exc.status not in {403, 404}:
                    raise
        self.omitted_messages = len(history) - len(retained)
        return retained

    @asynccontextmanager
    async def disclosure(self, sources: set[KnowledgeSource]) -> AsyncIterator[None]:
        if not sources:
            yield
            return
        permits: dict[tuple[UUID, UUID, str], ReadPermit | None] = {}
        for source in sorted(sources, key=lambda item: (item.kb_id, item.document_id)):
            mode = self.strategies.get(str(source.kb_id), "rag")
            if (
                source.kb_id not in self.libraries
                or bool(source.page_id) != bool(source.page_version)
                or (source.page_id and mode == "rag")
                or (not source.page_id and mode == "wiki")
            ):
                raise DomainError("ACL_REPLAY_UNVERIFIED", 403)
            for action in ("SEARCH", "READ") if source.page_id else ("SEARCH",):
                key = (source.kb_id, source.document_id, action)
                if key not in permits:
                    permit = await self.reads.require_document(
                        self.principal, source.document_id, source.kb_id, action=action
                    )
                    if (permit is None) != self.legacy:
                        raise DomainError("ACL_REPLAY_UNVERIFIED", 403)
                    permits[key] = permit
        async with self.reads.disclosures(
            tuple(p for p in permits.values() if p is not None)
        ) as connection:
            if self.legacy:
                await require_legacy_libraries(connection, self.principal.tenant, self.libraries)
            await verify_pages(connection, sources)
            await self._require_tool_grant(connection)
            for source in sources:
                await self._require_published_source(connection, source)
            yield

    async def _require_tool_grant(self, connection: AsyncConnection) -> None:
        if self.ttl_seconds is not None and (
            self.binding.authorized_at is None
            or datetime.now(UTC) >= self.binding.authorized_at + timedelta(seconds=self.ttl_seconds)
        ):
            raise DomainError("AUTHORIZATION_CONTEXT_EXPIRED", 403)
        decision = await self.grants.evaluate(
            self.binding, KNOWLEDGE_QUERY_RESOURCE, "v1", connection
        )
        if decision.connector is not None and not decision.connector.allowed:
            raise DomainError("CONNECTOR_GRANT_DENY", 403)
        if self.legacy and "knowledge.browse" not in decision.permissions:
            raise DomainError("ACL_REPLAY_UNVERIFIED", 403)
        if not decision.allowed or not {"knowledge.read", self.binding.required_action}.issubset(
            decision.permissions
        ):
            raise DomainError("ACL_REPLAY_UNVERIFIED", 403)

    async def _require_published_source(
        self, connection: AsyncConnection, source: KnowledgeSource
    ) -> None:
        valid = await one(
            connection,
            """SELECT 1 FROM knowledge_links l JOIN knowledge_chunks c
               ON c.document_id=l.document_id AND c.version=l.published_version
               JOIN knowledge_bases k ON k.id=l.kb_id AND k.enabled
               JOIN knowledge_documents d ON d.id=l.document_id AND d.tenant_id=k.tenant_id
                 AND d.business_id=k.business_id AND d.workspace_id=k.workspace_id
               WHERE l.kb_id=:kb AND l.document_id=:document AND l.published_version=:version
                   AND k.tenant_id=:t AND k.business_id=:b AND k.workspace_id=:w
                   AND d.enabled AND d.processing<>'deleted'
                   AND c.id=:chunk AND c.enabled AND l.enabled FOR SHARE OF l,c,d,k""",
            t=self.principal.tenant,
            b=self.principal.business_id,
            w=self.principal.workspace_id,
            kb=source.kb_id,
            document=source.document_id,
            version=source.version,
            chunk=source.chunk_id,
        )
        if not valid:
            raise DomainError("ACL_REPLAY_UNVERIFIED", 403)


class ProtectedKnowledgeModel:
    def __init__(self, model: Any, protected: ProtectedKnowledgeRun) -> None:
        self.model = model
        self.protected = protected

    async def ainvoke(self, messages: list[BaseMessage]) -> AIMessage:
        try:
            async with self.protected.disclosure(set(self.protected.sources)):
                return await self.model.ainvoke(messages)
        except DomainError as exc:
            reason = "ACL_REPLAY_UNVERIFIED" if exc.status == 404 else exc.code
            raise RuntimeFault(reason) from None
