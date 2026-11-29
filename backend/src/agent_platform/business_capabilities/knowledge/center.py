"""Knowledge Center: applications, review governance and workspace analytics.

Only the tables introduced by migration 0081 are written here; the retrieval
pipeline is reused unchanged by delegating to ``Retrieval.search``.  Analytics
is aggregated from real tables and never invents hit-rate or latency numbers.
"""

import json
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

# Phase two needs search telemetry; these are reported as pending, not faked.
PENDING_METRICS = ["hit_rate", "avg_latency", "no_result_rate"]


def _json(value):
    return json.dumps(value, default=str)


class KnowledgeCenter:
    def __init__(self, engine):
        self.engine = engine

    # -- knowledge applications ---------------------------------------
    async def applications(self, tenant):
        async with self.engine.connect() as c:
            rows = await many(
                c,
                "SELECT * FROM knowledge_applications WHERE tenant_id=:t"
                " ORDER BY created_at DESC,id LIMIT 200",
                t=tenant,
            )
        return {"items": rows}

    async def application(self, tenant, app_id):
        async with self.engine.connect() as c:
            return required(
                await one(
                    c,
                    "SELECT * FROM knowledge_applications WHERE id=:id AND tenant_id=:t",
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
                    "SELECT revision FROM knowledge_applications"
                    " WHERE id=:id AND tenant_id=:t FOR UPDATE",
                    id=app_id,
                    t=tenant,
                )
            )
            if current["revision"] != body.revision:
                raise DomainError("knowledge_application_conflict", 409)
            duplicate = await one(
                c,
                "SELECT id FROM knowledge_applications"
                " WHERE tenant_id=:t AND name=:n AND id<>:id",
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
                    "DELETE FROM knowledge_applications"
                    " WHERE id=:id AND tenant_id=:t RETURNING id",
                    id=app_id,
                    t=tenant,
                )
            )
            await audit(c, tenant, actor, "knowledge.application_deleted", deleted["id"])

    # -- knowledge reviews --------------------------------------------
    async def reviews(self, tenant, status=None):
        sql = "SELECT * FROM knowledge_reviews WHERE tenant_id=:t"
        params = {"t": tenant}
        if status:
            sql += " AND status=:s"
            params["s"] = status
        sql += " ORDER BY created_at DESC,id LIMIT 200"
        async with self.engine.connect() as c:
            rows = await many(c, sql, **params)
        for row in rows:
            row["quality_report"] = {}
        return {"items": rows}

    async def decide(self, tenant, actor, review_id, body):
        status = DECISION_STATUS[body.decision]
        async with self.engine.begin() as c:
            required(
                await one(
                    c,
                    "SELECT id FROM knowledge_reviews WHERE id=:id AND tenant_id=:t FOR UPDATE",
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
        row["quality_report"] = {}
        return row

    async def diff(self, tenant, review_id):
        async with self.engine.connect() as c:
            review = required(
                await one(
                    c,
                    "SELECT document_id,version FROM knowledge_reviews"
                    " WHERE id=:id AND tenant_id=:t",
                    id=review_id,
                    t=tenant,
                )
            )
            after_version = int(review["version"] or 0)
            before_version = after_version - 1
            before = await one(
                c,
                "SELECT content FROM knowledge_versions WHERE document_id=:d AND version=:v",
                d=review["document_id"],
                v=before_version,
            )
            after = await one(
                c,
                "SELECT content FROM knowledge_versions WHERE document_id=:d AND version=:v",
                d=review["document_id"],
                v=after_version,
            )
        return {
            "before": (before or {}).get("content") or "",
            "after": (after or {}).get("content") or "",
            "before_version": before_version,
            "after_version": after_version,
        }

    # -- knowledge analytics ------------------------------------------
    async def overview(self, tenant):
        async with self.engine.connect() as c:
            documents = await one(
                c,
                "SELECT count(*) AS n FROM knowledge_documents"
                " WHERE tenant_id=:t AND processing<>'deleted'",
                t=tenant,
            )
            chunks = await one(
                c,
                """SELECT count(*) AS n FROM knowledge_chunks ch
                JOIN knowledge_documents d ON d.id=ch.document_id
                WHERE d.tenant_id=:t AND d.processing<>'deleted'""",
                t=tenant,
            )
            tasks = await one(
                c,
                """SELECT count(*) FILTER (WHERE status='completed') AS completed,
                    count(*) FILTER (WHERE status IN ('completed','failed','cancelled')) AS settled
                FROM knowledge_tasks WHERE tenant_id=:t""",
                t=tenant,
            )
            usage = await many(
                c,
                """SELECT k.id AS kb_id,k.name,count(l.document_id) AS document_count
                FROM knowledge_bases k
                LEFT JOIN knowledge_links l ON l.kb_id=k.id AND l.enabled
                WHERE k.tenant_id=:t GROUP BY k.id,k.name
                ORDER BY document_count DESC,k.name""",
                t=tenant,
            )
        settled = tasks["settled"]
        return {
            "document_total": documents["n"],
            "chunk_total": chunks["n"],
            "task_success_rate": round(tasks["completed"] / settled, 4) if settled else None,
            "library_usage": usage,
            "pending_metrics": list(PENDING_METRICS),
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
