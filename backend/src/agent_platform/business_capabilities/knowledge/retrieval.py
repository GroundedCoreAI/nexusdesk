import asyncio
import logging
import time
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.business_capabilities.evaluation.scoring import ProfileRef
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.model_gateway.contracts import RerankRequest
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    many,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resource_scope_clause,
)
from agent_platform.extension_contracts import BusinessScope

from .acl_legacy import LEGACY_LIBRARY
from .acl_reads import AclReads, ReadPermit
from .chunking import ChunkingPolicy
from .service import tokens

logger = logging.getLogger(__name__)


class LibrarySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["keyword", "vector", "hybrid"] = "keyword"
    embedding: ProfileRef | None = None
    rerank: ProfileRef | None = None
    candidates: int = Field(default=20, ge=5, le=100)
    top_k: int = Field(default=5, ge=1, le=20)
    context_chars: int = Field(default=12000, ge=1000, le=80000)
    chunking: ChunkingPolicy = Field(default_factory=ChunkingPolicy)


class SearchInput(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    kb_ids: list[UUID] = Field(min_length=1, max_length=20)
    mode: Literal["keyword", "vector", "hybrid"] | None = None
    candidates: int | None = Field(default=None, ge=5, le=100)
    top_k: int | None = Field(default=None, ge=1, le=20)
    rerank: bool = True
    min_vector_score: float | None = Field(default=None, ge=-1, le=1, allow_inf_nan=False)
    min_rerank_score: float | None = Field(default=None, allow_inf_nan=False)


def fuse(rankings):
    found = {}
    for channel, rows in rankings:
        for rank, row in enumerate(rows, 1):
            key = str(row["chunk_id"])
            hit = found.setdefault(key, {**row, "score": 0.0, "channels": [], "scores": {}})
            if channel in hit["channels"]:
                continue
            hit["score"] += 1 / (60 + rank)
            hit["channels"].append(channel)
            hit["scores"][channel] = row.get("score")
    return sorted(found.values(), key=lambda row: (-row["score"], str(row["chunk_id"])))


class Retrieval:
    def __init__(self, engine, knowledge, vector, gateway):
        self.engine, self.knowledge, self.vector, self.gateway = engine, knowledge, vector, gateway

    async def search(self, tenant, body, *, agent_id: str | None = None):
        start = time.monotonic()
        scope_sql, scope_params = resource_scope_clause(alias="k")
        async with self.engine.connect() as c:
            bases = await many(
                c,
                "SELECT id,published_settings FROM knowledge_bases k WHERE tenant_id=:t"
                + scope_sql
                + LEGACY_LIBRARY
                + " AND enabled AND id=ANY(CAST(:ids AS uuid[]))",
                t=tenant,
                ids=body.kb_ids,
                **scope_params,
            )
        if {b["id"] for b in bases} != set(body.kb_ids):
            raise DomainError("knowledge_base_not_found", 404)
        result = None
        try:
            result = await self._search(tenant, body, bases, start)
            return result
        finally:
            try:
                async with self.engine.begin() as connection:
                    await audit(
                        connection,
                        tenant,
                        "knowledge-retrieval",
                        "knowledge.search",
                        "retrieval",
                        library_ids=[str(base["id"]) for base in bases],
                        matched_library_ids=sorted(
                            {
                                library_id
                                for hit in (result or {}).get("items", [])
                                for library_id in hit["knowledge_base_ids"]
                            }
                        ),
                        agent_id=agent_id,
                        success=result is not None,
                        hit=bool(result and result["items"]),
                    )
            except SQLAlchemyError:
                logger.warning("Could not persist knowledge search metrics")

    async def search_for_principal(
        self, principal: Principal, body: SearchInput, reads: AclReads
    ) -> dict:
        directory = reads.directory
        if directory is None or (
            principal.tenant,
            principal.business_id,
            principal.workspace_id,
        ) != (directory.scope.tenant_id, directory.scope.business_id, directory.scope.workspace_id):
            if not principal.can("knowledge.browse"):
                raise DomainError("knowledge_base_not_found", 404)
            return await self.search(principal.tenant, body)
        scope = directory.scope.model_dump()
        async with self.engine.connect() as connection:
            bases = await many(
                connection,
                """SELECT k.id,k.published_settings FROM knowledge_acl_enrollments e
                   JOIN knowledge_bases k ON k.id=e.kb_id AND k.tenant_id=e.tenant_id
                       AND k.business_id=e.business_id AND k.workspace_id=e.workspace_id
                   WHERE e.tenant_id=:tenant_id AND e.business_id=:business_id
                       AND e.workspace_id=:workspace_id AND k.enabled
                       AND k.id=ANY(CAST(:ids AS uuid[])) ORDER BY k.id""",
                ids=body.kb_ids,
                **scope,
            )
        if not bases:
            if not principal.can("knowledge.browse"):
                raise DomainError("knowledge_base_not_found", 404)
            return await self.search(principal.tenant, body)
        if {base["id"] for base in bases} != set(body.kb_ids):
            raise DomainError("knowledge_base_not_found", 404)
        profiles = {
            base["id"]: LibrarySettings.model_validate(base["published_settings"]) for base in bases
        }
        for profile in profiles.values():
            mode = body.mode or profile.mode
            if body.min_vector_score is not None and mode == "keyword":
                raise DomainError("vector_threshold_requires_vector_search", 422)
            if body.min_rerank_score is not None and (not profile.rerank or not body.rerank):
                raise DomainError("rerank_threshold_requires_rerank", 422)
        return await self._protected_search(principal, body, reads, profiles, directory.scope)

    async def _protected_search(
        self,
        principal: Principal,
        body: SearchInput,
        reads: AclReads,
        profiles: dict[UUID, LibrarySettings],
        scope: BusinessScope,
    ) -> dict[str, Any]:
        start = time.monotonic()
        tsquery = " | ".join(tokens(body.query)[:24])
        budget = min(profile.context_chars for profile in profiles.values())
        top_k = body.top_k or min(profile.top_k for profile in profiles.values())
        keyword_only = all(
            (body.mode or profile.mode) == "keyword" and not (profile.rerank and body.rerank)
            for profile in profiles.values()
        )
        async with self.engine.connect() as connection:
            paths = await many(
                connection,
                """SELECT l.kb_id,l.document_id FROM knowledge_links l
                   JOIN knowledge_documents d ON d.id=l.document_id
                   WHERE l.kb_id=ANY(CAST(:libraries AS uuid[])) AND l.enabled
                       AND l.published_version IS NOT NULL AND d.enabled
                       AND d.tenant_id=:tenant_id AND d.business_id=:business_id
                       AND d.workspace_id=:workspace_id
                   ORDER BY l.kb_id,l.document_id LIMIT 101""",
                libraries=body.kb_ids,
                **scope.model_dump(),
            )
        if len(paths) > 100:
            raise DomainError("ACL_SEARCH_BUDGET_EXCEEDED", 422)
        permits: list[ReadPermit] = []
        for path in paths:
            try:
                permit = await reads.require_document(
                    principal, path["document_id"], path["kb_id"], action="SEARCH"
                )
            except DomainError as exc:
                if exc.status != 404:
                    raise
                continue
            if permit is not None:
                permits.append(permit)
        authorized = tuple(permits)
        rankings = []
        async with reads.disclosures(authorized) as connection:
            for kb_id, profile in profiles.items():
                documents = [permit.document_id for permit in authorized if permit.kb_id == kb_id]
                if not documents:
                    continue
                mode = body.mode or profile.mode
                count = body.candidates or (100 if keyword_only else profile.candidates)
                hits_by_channel = []
                if mode in {"vector", "hybrid"}:
                    snapshot = await self.vector.protected_snapshot(connection, scope, kb_id)
                    await self.vector.protected_vectors(
                        connection, scope, kb_id, documents, snapshot
                    )
                    vector = await self.vector.embed_protected_query(
                        scope.tenant_id, body.query, snapshot
                    )
                    hits = await self.vector.rank_protected(
                        connection,
                        scope,
                        kb_id,
                        documents,
                        snapshot,
                        vector,
                        count,
                        budget,
                    )
                    if body.min_vector_score is not None:
                        hits = [hit for hit in hits if hit["score"] >= body.min_vector_score]
                    hits_by_channel.append(("vector", hits))
                if mode in {"keyword", "hybrid"} and tsquery:
                    hits_by_channel.append(
                        (
                            "keyword",
                            await self._protected_keyword_hits(
                                connection,
                                kb_id,
                                documents,
                                tsquery,
                                count,
                                budget,
                            ),
                        )
                    )
                hits = (
                    [
                        {**hit, "channels": ["keyword"], "scores": {"keyword": hit["score"]}}
                        for _, channel in hits_by_channel
                        for hit in channel
                    ]
                    if keyword_only
                    else fuse(hits_by_channel)
                )
                if profile.rerank and body.rerank and hits:
                    candidates = hits[:count]
                    await reads.revalidate_disclosures(connection, authorized)
                    result = await self.gateway.invoke(
                        scope.tenant_id,
                        profile.rerank.id,
                        profile.rerank.version,
                        RerankRequest(
                            query=body.query,
                            candidates=[
                                {"id": str(hit["chunk_id"]), "text": hit["excerpt"]}
                                for hit in candidates
                            ],
                            top_n=min(top_k, len(candidates)),
                        ),
                    )
                    by_id = {str(hit["chunk_id"]): hit for hit in candidates}
                    hits = [
                        {**by_id[item["id"]], "rerank_score": item["score"]}
                        for item in result["payload"]["results"]
                        if item["id"] in by_id
                        and (
                            body.min_rerank_score is None or item["score"] >= body.min_rerank_score
                        )
                    ]
                rankings.append((str(kb_id), hits))
            await reads.revalidate_disclosures(connection, authorized)
            matches = self._merge_protected_rankings(rankings, keyword_only, body.candidates or 100)
            items = []
            seen = set()
            used = 0
            for hit in matches:
                if hit["chunk_id"] in seen or used + len(hit["excerpt"]) > budget:
                    continue
                seen.add(hit["chunk_id"])
                used += len(hit["excerpt"])
                items.append(hit)
                if len(items) >= top_k:
                    break
        return {
            "items": items,
            "timings": {},
            "context_chars": used,
            "total_ms": round((time.monotonic() - start) * 1000, 1),
        }

    @staticmethod
    def _merge_protected_rankings(
        rankings: list[tuple[str, list[dict[str, Any]]]], keyword_only: bool, limit: int
    ) -> list[dict[str, Any]]:
        if keyword_only:
            rows = [
                {**hit, "knowledge_base_ids": [kb_id]} for kb_id, hits in rankings for hit in hits
            ]
            return sorted(
                rows, key=lambda hit: (-hit["score"], hit["chunk_id"], hit["knowledge_base_id"])
            )[:limit]
        per_library = {kb_id: {hit["chunk_id"]: hit for hit in hits} for kb_id, hits in rankings}
        return [
            {
                **per_library[hit["channels"][0]][hit["chunk_id"]],
                "knowledge_base_ids": hit["channels"],
            }
            for hit in fuse(rankings)
        ]

    @staticmethod
    async def _protected_keyword_hits(
        connection: AsyncConnection,
        kb_id: UUID,
        documents: list[UUID],
        tsquery: str,
        limit: int,
        budget: int,
    ) -> list[dict[str, Any]]:
        return await many(
            connection,
            """SELECT ch.id AS chunk_id,d.id AS document_id,d.title,ch.version,
                      ch.content AS excerpt,ch.source,l.kb_id AS knowledge_base_id,
                      ts_rank_cd(ch.terms,to_tsquery('simple',:q)) AS score
               FROM knowledge_links l JOIN knowledge_documents d ON d.id=l.document_id
               JOIN knowledge_chunks ch ON ch.document_id=d.id AND ch.version=l.published_version
               WHERE l.kb_id=:kb AND l.enabled AND ch.enabled
                   AND l.document_id=ANY(CAST(:documents AS uuid[]))
                   AND ch.terms @@ to_tsquery('simple',:q) AND length(ch.content)<=:budget
               ORDER BY score DESC,ch.id LIMIT :limit""",
            kb=kb_id,
            documents=documents,
            q=tsquery,
            limit=limit,
            budget=budget,
        )

    async def _search(self, tenant, body, bases, start):
        timings, all_hits = {}, []
        budget = min(
            (LibrarySettings.model_validate(b["published_settings"]).context_chars for b in bases),
            default=12000,
        )
        top_k = body.top_k or min(
            (LibrarySettings.model_validate(b["published_settings"]).top_k for b in bases),
            default=5,
        )
        for base in bases:
            settings = LibrarySettings.model_validate(base["published_settings"])
            mode, count = body.mode or settings.mode, body.candidates or settings.candidates
            if body.min_vector_score is not None and mode == "keyword":
                raise DomainError("vector_threshold_requires_vector_search", 422)
            if body.min_rerank_score is not None and (not settings.rerank or not body.rerank):
                raise DomainError("rerank_threshold_requires_rerank", 422)
            tick = time.monotonic()
            calls, channels = [], []
            if mode in {"keyword", "hybrid"}:
                channels.append("keyword")
                calls.append(self.knowledge.search(tenant, body.query, [base["id"]], count))
            if mode in {"vector", "hybrid"}:
                channels.append("vector")
                calls.append(self.vector.search(tenant, base["id"], body.query, count))
            rankings = await asyncio.gather(*calls)
            if body.min_vector_score is not None:
                index = channels.index("vector")
                rankings[index] = [
                    hit
                    for hit in rankings[index]
                    if hit.get("score") is not None and hit["score"] >= body.min_vector_score
                ]
            hits = fuse(zip(channels, rankings, strict=True))
            timings[str(base["id"])] = {"retrieval_ms": round((time.monotonic() - tick) * 1000, 1)}
            if settings.rerank and hits and body.rerank:
                tick = time.monotonic()
                candidates = hits[: min(100, count)]
                result = await self.gateway.invoke(
                    tenant,
                    settings.rerank.id,
                    settings.rerank.version,
                    RerankRequest(
                        query=body.query,
                        candidates=[
                            {"id": str(h["chunk_id"]), "text": h["excerpt"]} for h in candidates
                        ],
                        top_n=min(top_k, len(candidates)),
                    ),
                )
                by_id = {str(h["chunk_id"]): h for h in candidates}
                hits = [
                    {**by_id[r["id"]], "rerank_score": r["score"]}
                    for r in result["payload"]["results"]
                    if body.min_rerank_score is None or r["score"] >= body.min_rerank_score
                ]
                timings[str(base["id"])]["rerank_ms"] = round((time.monotonic() - tick) * 1000, 1)
            all_hits.append((str(base["id"]), hits))
        # Across libraries rank fusion avoids comparing scores from different embedding spaces.
        combined = {}
        for library_id, rows in all_hits:
            for rank, hit in enumerate(rows, 1):
                key = str(hit["chunk_id"])
                item = combined.setdefault(
                    key, {**hit, "library_fusion_score": 0.0, "knowledge_base_ids": []}
                )
                item["library_fusion_score"] += 1 / (60 + rank)
                item["knowledge_base_ids"].append(library_id)
        merged = sorted(
            combined.values(), key=lambda h: (-h["library_fusion_score"], str(h["chunk_id"]))
        )
        result, used, seen = [], 0, set()
        for hit in merged:
            identity = (str(hit["document_id"]), hit["version"], hit["excerpt"])
            if identity in seen or used + len(hit["excerpt"]) > budget:
                continue
            seen.add(identity)
            result.append(hit)
            used += len(hit["excerpt"])
            if len(result) >= top_k:
                break
        return {
            "items": result,
            "timings": timings,
            "total_ms": round((time.monotonic() - start) * 1000, 1),
            "context_chars": used,
        }

    async def for_agent(self, tenant, query, kb_ids, *, agent_id: str | None = None):
        if not kb_ids:
            return []
        result = await self.search(
            tenant, SearchInput(query=query, kb_ids=kb_ids), agent_id=agent_id
        )
        return result["items"]
