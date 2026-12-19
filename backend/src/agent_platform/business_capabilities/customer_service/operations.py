"""Customer cohorts use the same visibility boundary as the workbench."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.business_capabilities.conversation.customer_scope import customer_scope
from agent_platform.core_platform.authorization.bindings import RunIdentity
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resolve_scope,
    scope_predicate,
)
from agent_platform.extension_contracts import BusinessScope


def visible(tenant: str, scope: BusinessScope, identity: RunIdentity | None) -> tuple[str, dict]:
    clause, params = scope_predicate(resolve_scope(tenant, scope), "v")
    return "v.tenant_id=:tenant AND " + clause + " AND " + customer_scope("v"), dict(
        tenant=tenant,
        **params,
        bound_owner=identity.principal_id if identity else None,
        bound_workspace=identity.workspace_id if identity else None,
    )


async def outcome(
    engine: AsyncEngine,
    tenant: str,
    scope: BusinessScope,
    identity: RunIdentity | None,
    cid: UUID,
    actor: str,
    resolved: bool,
    reason: str,
    rating: int | None,
) -> dict:
    clause, params = visible(tenant, scope, identity)
    if not resolved and not reason.strip():
        raise DomainError("unresolved_reason_required", 422)
    async with engine.begin() as conn:
        row = required(
            await one(
                conn,
                "SELECT v.* FROM runtime_conversations v WHERE v.id=:cid AND "
                + clause
                + " FOR UPDATE",
                cid=cid,
                **params,
            )
        )
        if row["mode"] != "closed":
            raise DomainError("service_not_closed", 409)
        record = await one(
            conn,
            """INSERT INTO customer_service_outcomes(
            conversation_id,tenant_id,business_id,workspace_id,resolved,reason,rating,actor)
            VALUES(:cid,:tenant,:business,:workspace,:resolved,:reason,:rating,:actor)
            ON CONFLICT (conversation_id) WHERE archived_at IS NULL DO NOTHING RETURNING resolved,reason,rating""",
            cid=cid,
            tenant=tenant,
            business=row["business_id"],
            workspace=row["workspace_id"],
            actor=actor,
            resolved=resolved,
            reason=reason.strip(),
            rating=rating,
        )
        if not record:
            raise DomainError("service_result_already_recorded", 409)
        await audit(
            conn, tenant, actor, "service.result_recorded", cid, resolved=resolved, rating=rating
        )
        return record


async def analytics(
    engine: AsyncEngine, tenant: str, scope: BusinessScope, identity: RunIdentity | None, days: int
) -> dict:
    clause, params = visible(tenant, scope, identity)
    async with engine.connect() as conn:
        return required(
            await one(
                conn,
                """WITH cohort AS (
          SELECT v.id,v.channel,v.mode,v.created_at,v.application_id,v.application_version,
            v.tenant_id,v.business_id,v.workspace_id FROM runtime_conversations v
          WHERE v.created_at>=now()-make_interval(days => :days) AND """
                + clause
                + """
        ), records AS (
          SELECT c.*,o.resolved,o.rating,
            EXISTS(SELECT 1 FROM runtime_runs r WHERE r.conversation_id=c.id
                AND r.tenant_id=c.tenant_id AND r.status='completed') AS ai_answered,
            EXISTS(SELECT 1 FROM audit_records a WHERE a.action='conversation.reopen'
                AND a.resource=c.id::text AND a.tenant_id=c.tenant_id AND a.business_id=c.business_id
                AND a.workspace_id=c.workspace_id) AS reopened,EXISTS(SELECT 1 FROM handoffs h
            WHERE h.conversation_id=c.id AND h.tenant_id=c.tenant_id) AS transferred
          FROM cohort c LEFT JOIN customer_service_outcomes o ON o.conversation_id=c.id
            AND o.tenant_id=c.tenant_id AND o.business_id=c.business_id AND o.workspace_id=c.workspace_id
            AND c.mode='closed' AND o.archived_at IS NULL
        ), jobs AS (
          SELECT r.id,r.status,r.tenant_id,r.business_id,r.workspace_id,r.config->'agent'->>'id' AS employee,
            extract(epoch FROM r.finished_at-r.created_at) AS elapsed
          FROM runtime_runs r JOIN cohort c ON r.conversation_id=c.id AND r.tenant_id=c.tenant_id
            AND r.business_id=c.business_id AND r.workspace_id=c.workspace_id
        ), cases AS (
          SELECT t.* FROM tickets t JOIN cohort c ON t.conversation_id=c.id
          AND t.tenant_id=c.tenant_id AND t.business_id=c.business_id AND t.workspace_id=c.workspace_id
        )
        SELECT count(*) AS total,count(*) FILTER(WHERE transferred) AS transfers,
          count(resolved) AS reviewed,count(*) FILTER(WHERE resolved) AS resolved,
          count(*) FILTER(WHERE resolved AND NOT transferred AND ai_answered) AS autonomous,
          count(*) FILTER(WHERE resolved AND NOT reopened AND NOT transferred) AS first_contact,
          (SELECT round(avg(extract(epoch FROM a.created_at-h.created_at)),1)
            FROM handoffs h JOIN cohort c ON c.id=h.conversation_id AND h.tenant_id=c.tenant_id
            JOIN audit_records a ON a.action='handoff.claim' AND a.resource=h.id::text
              AND a.tenant_id=c.tenant_id AND a.business_id=c.business_id
              AND a.workspace_id=c.workspace_id) AS wait_seconds,
          (SELECT round(sum(cost.amount)::numeric,6) FROM jobs j
            JOIN gateway_calls g ON g.run_id=j.id AND g.tenant_id=j.tenant_id
            JOIN gateway_costs cost ON cost.call_id=g.id AND cost.tenant_id=j.tenant_id) AS cost,
          (SELECT round(avg(extract(epoch FROM coalesce(resolved_at,closed_at)-created_at)),1)
             FROM cases WHERE status IN ('resolved','closed')) AS resolution_seconds,
          round(avg(rating),2) AS rating,count(rating) AS rated,
          (SELECT count(*) FROM cases) AS tickets,
          (SELECT count(*) FROM cases WHERE status IN ('resolved','closed')) AS completed,
          (SELECT count(*) FROM cases WHERE status NOT IN ('closed','resolved') AND due_at<now()) AS overdue,
          (SELECT sum((u.usage->>'total_tokens')::numeric) FROM runtime_usage_ledger u
            JOIN jobs j ON j.id=u.run_id AND j.tenant_id=u.tenant_id
            WHERE u.usage->>'total_tokens' ~ '^[0-9]+([.][0-9]+)?$'
            AND NOT EXISTS(SELECT 1 FROM runtime_usage_ledger s WHERE s.supersedes_id=u.id)) AS tokens,
          (SELECT jsonb_agg(x ORDER BY x.n DESC) FROM (
             SELECT coalesce(channel,'api') AS label,count(*) AS n FROM cohort GROUP BY 1) x) AS channels,
          (SELECT jsonb_agg(x ORDER BY x.n DESC) FROM (
             SELECT coalesce(a.name,j.employee) AS label,count(*) AS n,
              count(*) FILTER(WHERE j.status='failed') AS failed,round(avg(j.elapsed),1) AS seconds
             FROM jobs j LEFT JOIN agents a ON a.id::text=j.employee AND a.tenant_id=j.tenant_id
                AND a.business_id=j.business_id AND a.workspace_id=j.workspace_id
             WHERE j.employee IS NOT NULL GROUP BY j.employee,a.name ORDER BY n DESC,j.employee LIMIT 100) x) AS employees,
          (SELECT jsonb_agg(x ORDER BY x.n DESC) FROM (
             SELECT coalesce(a.name,c.application_id::text) AS label,c.application_version AS version,
              count(*) AS n,count(*) FILTER(WHERE transferred) AS transfers
             FROM records c LEFT JOIN service_applications a ON a.id=c.application_id
               AND a.tenant_id=c.tenant_id AND a.business_id=c.business_id AND a.workspace_id=c.workspace_id
             WHERE c.application_id IS NOT NULL GROUP BY c.application_id,a.name,c.application_version
             ORDER BY n DESC,c.application_id,c.application_version LIMIT 100) x) AS applications
        FROM records""",
                days=days,
                **params,
            )
        )
