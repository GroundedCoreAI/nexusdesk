"""Knowledge Center: applications, review governance and workspace analytics.

Only the tables introduced by migration 0081 are written here; the retrieval
pipeline is reused unchanged by delegating to ``Retrieval.search``.  Analytics
is aggregated from real tables and never invents hit-rate or latency numbers.
"""

import json
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    many,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resource_scope_clause,
)

from .acl_legacy import (
    LEGACY_DOCUMENT,
    LEGACY_LIBRARY,
    LEGACY_REVIEW,
    LEGACY_TASK,
    PROTECTED_LIBRARY,
    require_legacy_libraries,
)
from .retrieval import SearchInput


class ApplicationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    knowledge_base_ids: list[str] = Field(default_factory=list)
    agent_ids: list[str] = Field(default_factory=list)
    retrieval: dict = Field(default_factory=dict)
    filters: dict = Field(default_factory=dict)
    citation_required: bool = False
    access: dict = Field(default_factory=dict)
    enabled: bool = True


class ApplicationUpdateInput(ApplicationInput):
    revision: int = Field(ge=1)


class ApplicationTestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=500)
    mode: Literal["keyword", "vector", "hybrid"] | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "return", "stage", "publish", "withdraw"]
    comment: str | None = None


DECISION_STATUS = {
    "approve": "approved",
    "reject": "rejected",
    "return": "pending",
    "stage": "staged",
    "publish": "published",
    "withdraw": "withdrawn",
}

PENDING_METRICS = ["semantic_conflicts", "quality_scoring", "low_document_usage"]


def _json(value):
    return json.dumps(value, default=str)


LEGACY_APPLICATION = f"""
    AND NOT EXISTS (
        SELECT 1 FROM knowledge_bases k
        WHERE k.tenant_id=app.tenant_id
          AND jsonb_exists(app.knowledge_base_ids, k.id::text)
          AND {PROTECTED_LIBRARY})
"""

LEGACY_SEARCH_EVENT = f"""
    AND NOT EXISTS (
        SELECT 1 FROM knowledge_bases k
        WHERE k.tenant_id=a.tenant_id
          AND (jsonb_exists(a.details->'library_ids', k.id::text)
            OR jsonb_exists(a.details->'matched_library_ids', k.id::text))
          AND {PROTECTED_LIBRARY})
"""


class KnowledgeCenter:
    def __init__(self, engine):
        self.engine = engine

    # -- knowledge applications ---------------------------------------
    async def applications(self, tenant):
        async with self.engine.connect() as c:
            rows = await many(
                c,
                "SELECT app.* FROM knowledge_applications app WHERE tenant_id=:t"
                + LEGACY_APPLICATION
                + " ORDER BY created_at DESC,id LIMIT 200",
                t=tenant,
            )
        return {"items": rows}

    async def application(self, tenant, app_id):
        async with self.engine.connect() as c:
            return required(
                await one(
                    c,
                    "SELECT app.* FROM knowledge_applications app WHERE id=:id AND tenant_id=:t"
                    + LEGACY_APPLICATION,
                    id=app_id,
                    t=tenant,
                )
            )

    async def create_application(self, tenant, actor, body):
        async with self.engine.begin() as c:
            duplicate = await one(
                c,
                "SELECT id FROM knowledge_applications WHERE tenant_id=:t AND name=:n",
                t=tenant,
                n=body.name,
            )
            if duplicate:
                raise DomainError("knowledge_application_name_exists", 409)
            row = required(
                await one(
                    c,
                    """INSERT INTO knowledge_applications(
                        id,tenant_id,name,description,knowledge_base_ids,agent_ids,
                        retrieval,filters,citation_required,access,enabled,revision
                    ) VALUES(
                        :id,:t,:name,:description,
                        CAST(:kb_ids AS jsonb),CAST(:agent_ids AS jsonb),
                        CAST(:retrieval AS jsonb),CAST(:filters AS jsonb),
                        :citation_required,CAST(:access AS jsonb),:enabled,1
                    ) RETURNING *""",
                    id=uuid4(),
                    t=tenant,
                    name=body.name,
                    description=body.description,
                    kb_ids=_json(body.knowledge_base_ids),
                    agent_ids=_json(body.agent_ids),
                    retrieval=_json(body.retrieval),
                    filters=_json(body.filters),
                    citation_required=body.citation_required,
                    access=_json(body.access),
                    enabled=body.enabled,
                )
            )
            await audit(c, tenant, actor, "knowledge.application_created", row["id"])
        return row

    async def update_application(self, tenant, actor, app_id, body):
        async with self.engine.begin() as c:
            current = required(
                await one(
                    c,
                    "SELECT revision FROM knowledge_applications app WHERE id=:id AND tenant_id=:t"
                    + LEGACY_APPLICATION
                    + " FOR UPDATE",
                    id=app_id,
                    t=tenant,
                )
            )
            if current["revision"] != body.revision:
                raise DomainError("knowledge_application_conflict", 409)
            duplicate = await one(
                c,
                "SELECT id FROM knowledge_applications WHERE tenant_id=:t AND name=:n AND id<>:id",
                t=tenant,
                n=body.name,
                id=app_id,
            )
            if duplicate:
                raise DomainError("knowledge_application_name_exists", 409)
            row = required(
                await one(
                    c,
                    """UPDATE knowledge_applications SET
                        name=:name,description=:description,
                        knowledge_base_ids=CAST(:kb_ids AS jsonb),
                        agent_ids=CAST(:agent_ids AS jsonb),
                        retrieval=CAST(:retrieval AS jsonb),
                        filters=CAST(:filters AS jsonb),
                        citation_required=:citation_required,
                        access=CAST(:access AS jsonb),enabled=:enabled,
                        revision=revision+1,updated_at=now()
                    WHERE id=:id AND tenant_id=:t RETURNING *""",
                    id=app_id,
                    t=tenant,
                    name=body.name,
                    description=body.description,
                    kb_ids=_json(body.knowledge_base_ids),
                    agent_ids=_json(body.agent_ids),
                    retrieval=_json(body.retrieval),
                    filters=_json(body.filters),
                    citation_required=body.citation_required,
                    access=_json(body.access),
                    enabled=body.enabled,
                )
            )
            await audit(
                c,
                tenant,
                actor,
                "knowledge.application_updated",
                app_id,
                revision=body.revision + 1,
            )
        return row

    async def delete_application(self, tenant, actor, app_id):
        async with self.engine.begin() as c:
            deleted = required(
                await one(
                    c,
                    "DELETE FROM knowledge_applications WHERE id=:id AND tenant_id=:t RETURNING id",
                    id=app_id,
                    t=tenant,
                )
            )
            await audit(c, tenant, actor, "knowledge.application_deleted", deleted["id"])

    # -- knowledge reviews --------------------------------------------
    async def reviews(self, tenant, status=None):
        sql = "SELECT r.* FROM knowledge_reviews r WHERE r.tenant_id=:t" + LEGACY_REVIEW
        params = {"t": tenant}
        if status:
            sql += " AND status=:s"
            params["s"] = status
        sql += " ORDER BY created_at DESC,id LIMIT 200"
        async with self.engine.connect() as c:
            rows = await many(c, sql, **params)
        return {"items": rows}

    async def decide(self, tenant, actor, review_id, body):
        status = DECISION_STATUS[body.decision]
        async with self.engine.begin() as c:
            required(
                await one(
                    c,
                    "SELECT r.id FROM knowledge_reviews r WHERE r.id=:id AND r.tenant_id=:t"
                    + LEGACY_REVIEW
                    + " FOR UPDATE",
                    id=review_id,
                    t=tenant,
                )
            )
            row = required(
                await one(
                    c,
                    """UPDATE knowledge_reviews SET status=:s,reviewer=:actor,
                        comment=:comment,updated_at=now()
                    WHERE id=:id AND tenant_id=:t RETURNING *""",
                    id=review_id,
                    t=tenant,
                    s=status,
                    actor=actor,
                    comment=body.comment,
                )
            )
            await audit(
                c,
                tenant,
                actor,
                "knowledge.review_" + body.decision,
                review_id,
                status=status,
                comment=body.comment,
            )
        return row

    async def diff(self, tenant, review_id):
        async with self.engine.connect() as c:
            row = required(
                await one(
                    c,
                    """SELECT COALESCE(prior.content,'') AS before,
                              COALESCE(current.content,'') AS after,
                              COALESCE(r.version,0)-1 AS before_version,
                              COALESCE(r.version,0) AS after_version
                       FROM knowledge_reviews r
                       LEFT JOIN knowledge_versions prior
                         ON prior.document_id=r.document_id AND prior.version=COALESCE(r.version,0)-1
                       LEFT JOIN knowledge_versions current
                         ON current.document_id=r.document_id AND current.version=COALESCE(r.version,0)
                       WHERE r.id=:id AND r.tenant_id=:t"""
                    + LEGACY_REVIEW,
                    id=review_id,
                    t=tenant,
                )
            )
        return row

    # -- knowledge analytics ------------------------------------------
    async def overview(
        self,
        tenant: str,
        start: date | None = None,
        end: date | None = None,
        library_id: UUID | None = None,
    ) -> dict:
        end = end or datetime.now(UTC).date()
        start = start or end - timedelta(days=29)
        if end < start or (end - start).days > 365:
            raise DomainError("invalid_analytics_range", 422)
        doc_scope, params = resource_scope_clause("d")
        base_scope, _ = resource_scope_clause("k")
        audit_scope, _ = resource_scope_clause("a")
        async with self.engine.connect() as c:
            if library_id is not None:
                await require_legacy_libraries(c, tenant, [library_id])
            inventory = await one(
                c,
                """SELECT count(*) AS document_total,
                    count(*) FILTER (WHERE d.processing='failed') AS failed_document_total,
                    count(*) FILTER (WHERE d.processing='ready' AND d.updated_at < now() - interval '180 days') AS stale_document_total,
                    count(*) FILTER (WHERE d.enabled AND d.processing='ready' AND EXISTS (
                        SELECT 1 FROM knowledge_links l JOIN knowledge_bases k ON k.id=l.kb_id
                        WHERE l.document_id=d.id AND k.tenant_id=d.tenant_id AND k.enabled
                        AND l.enabled AND l.published_version IS NOT NULL"""
                + base_scope
                + LEGACY_LIBRARY
                + """ )) AS published_document_total
                FROM knowledge_documents d WHERE d.tenant_id=:t AND d.processing<>'deleted'"""
                + doc_scope
                + LEGACY_DOCUMENT,
                t=tenant,
                **params,
            )
            chunks = await one(
                c,
                """SELECT count(*) AS n FROM knowledge_chunks ch
                JOIN knowledge_documents d ON d.id=ch.document_id
                WHERE d.tenant_id=:t AND d.processing<>'deleted'"""
                + doc_scope
                + LEGACY_DOCUMENT,
                t=tenant,
                **params,
            )
            task_scope, _ = resource_scope_clause()
            tasks = await one(
                c,
                """SELECT count(*) FILTER (WHERE status='completed') AS completed,
                    count(*) FILTER (WHERE status IN ('completed','failed','cancelled')) AS settled
                FROM knowledge_tasks task WHERE tenant_id=:t"""
                + task_scope
                + LEGACY_TASK,
                t=tenant,
                **params,
            )
            events_sql = (
                """SELECT a.created_at, a.details FROM audit_records a
                WHERE a.tenant_id=:t AND a.action='knowledge.search'
                AND a.created_at>=CAST(:start AS date) AND a.created_at<CAST(:end AS date)+1"""
                + audit_scope
                + LEGACY_SEARCH_EVENT
            )
            event_params = dict(t=tenant, start=start, end=end, **params)
            if library_id:
                events_sql += " AND jsonb_exists(a.details->'library_ids', :library_id)"
                event_params["library_id"] = str(library_id)
            hit_sql = "details->>'hit'='true'"
            if library_id:
                hit_sql = "jsonb_exists(details->'matched_library_ids', :library_id)"
            full_hit_sql = (
                "jsonb_array_length(details->'library_ids')="
                "jsonb_array_length(details->'matched_library_ids') AND details->>'hit'='true'"
            )
            if library_id:
                full_hit_sql = hit_sql
            trend = await many(
                c,
                """SELECT CAST(created_at AS date) AS day, count(*) AS calls,
                    count(*) FILTER (WHERE details->>'success'='true') AS successes,
                    count(*) FILTER (WHERE """
                + hit_sql
                + """) AS hits,
                    count(*) FILTER (WHERE """
                + full_hit_sql
                + """) AS full_hits
                    FROM ("""
                + events_sql
                + """) events GROUP BY 1 ORDER BY 1""",
                **event_params,
            )
            usage = await many(
                c,
                """WITH events AS ("""
                + events_sql
                + """),
                per_library AS (
                    SELECT library.id, count(*) AS calls,
                           count(*) FILTER (WHERE e.details->>'success'='true') AS successes,
                           count(*) FILTER (WHERE jsonb_exists(e.details->'matched_library_ids',library.id)) AS hits
                    FROM events e CROSS JOIN LATERAL jsonb_array_elements_text(e.details->'library_ids') library(id)
                    GROUP BY library.id
                )
                SELECT k.id AS kb_id,k.name,
                       (SELECT count(*) FROM knowledge_links l WHERE l.kb_id=k.id AND l.enabled) AS document_count,
                       COALESCE(p.calls,0) AS calls,COALESCE(p.hits,0) AS hits,COALESCE(p.successes,0) AS successes
                FROM knowledge_bases k LEFT JOIN per_library p ON p.id=CAST(k.id AS text)
                WHERE k.tenant_id=:t AND k.enabled"""
                + base_scope
                + LEGACY_LIBRARY
                + " ORDER BY calls DESC,document_count DESC,k.name",
                **event_params,
            )
            agents = await many(
                c,
                """SELECT k.id,k.name,count(*) AS calls,
                    count(*) FILTER (WHERE events.details->>'success'='true') AS successes,
                    count(*) FILTER (WHERE events.details->>'hit'='true') AS hits
                    FROM ("""
                + events_sql
                + """) events JOIN agents k ON CAST(k.id AS text)=events.details->>'agent_id'
                    WHERE k.tenant_id=:t GROUP BY k.id,k.name ORDER BY calls DESC,k.name LIMIT 10""",
                **event_params,
            )
        settled = tasks["settled"]
        return {
            **inventory,
            "chunk_total": chunks["n"],
            "task_success_rate": round(tasks["completed"] / settled, 4) if settled else None,
            "library_usage": usage,
            "trend": trend,
            "search_total": sum(day["calls"] for day in trend),
            "search_success_total": sum(day["successes"] for day in trend),
            "search_hit_total": sum(day["hits"] for day in trend),
            "search_full_hit_total": sum(day["full_hits"] for day in trend),
            "agent_usage": agents,
            "pending_metrics": PENDING_METRICS,
        }

    # -- application test: delegate to the existing Retrieval.search ----
    async def test(self, tenant, app_id, body, retrieval):
        async with self.engine.connect() as c:
            app = required(
                await one(
                    c,
                    "SELECT knowledge_base_ids,retrieval FROM knowledge_applications"
                    " WHERE id=:id AND tenant_id=:t",
                    id=app_id,
                    t=tenant,
                )
            )
        kb_ids = app["knowledge_base_ids"] or []
        if not kb_ids:
            return {"items": [], "total_ms": 0, "timings": {}, "context_chars": 0}
        try:
            uuids = [UUID(str(value)) for value in kb_ids]
        except (ValueError, TypeError, AttributeError) as exc:
            raise DomainError("invalid_knowledge_base_id", 422) from exc
        config = app["retrieval"] or {}
        kwargs = {"query": body.query, "kb_ids": uuids}
        mode = body.mode or config.get("mode")
        if mode is not None:
            kwargs["mode"] = mode
        top_k = body.top_k if body.top_k is not None else config.get("top_k")
        if top_k is not None:
            kwargs["top_k"] = top_k
        if config.get("candidates") is not None:
            kwargs["candidates"] = config["candidates"]
        if config.get("rerank") is not None:
            kwargs["rerank"] = bool(config["rerank"])
        if config.get("min_vector_score") is not None:
            kwargs["min_vector_score"] = config["min_vector_score"]
        if config.get("min_rerank_score") is not None:
            kwargs["min_rerank_score"] = config["min_rerank_score"]
        try:
            search_input = SearchInput(**kwargs)
        except ValidationError as exc:
            raise DomainError("invalid_application_retrieval_config", 422) from exc
        return await retrieval.search(tenant, search_input)
