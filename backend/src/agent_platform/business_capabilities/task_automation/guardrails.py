"""Admission thresholds and restrictions on already authorized resources."""

from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import DomainError, one


def check_resources(policy: dict, config: dict) -> None:
    # Fail closed rather than silently changing a published agent's capabilities.
    if not any(k.startswith("allowed_") for k in policy):
        return
    if config.get("resource_mode") == "global":
        raise DomainError("task_plan_dynamic_resources", 403)
    for key, values in (
        ("allowed_tools", config.get("tool_names", [])),
        ("allowed_knowledge_base_ids", config.get("knowledge_base_ids", [])),
        ("allowed_skill_ids", [ref["id"] for ref in config.get("skill_refs", [])]),
    ):
        if key in policy and not set(values) <= set(policy[key]):
            raise DomainError("task_plan_resource_denied", 403)


def next_check(policy: dict, now: datetime) -> datetime | None:
    deadline = datetime.fromisoformat(policy["ends_at"]) if policy.get("ends_at") else None
    if any(
        key in policy for key in ("token_budget", "cost_budget_cny", "max_consecutive_failures")
    ):
        check = now + timedelta(seconds=30)
        return min(check, deadline) if deadline else check
    return deadline


async def usage(c: AsyncConnection, plan: dict) -> dict:
    """Account once per scoped run, including contributors and the lead."""
    return await one(
        c,
        """
        WITH admitted AS (
            SELECT coalesce(a.direct_run_id,t.run_id) AS rid,t.plan AS steps,t.pending
            FROM task_plan_runs a LEFT JOIN ai_team_tasks t
              ON t.team_id=:team AND t.created_by=:actor AND t.id=a.task_id
            WHERE a.plan_id=:pid AND a.status='admitted'
        ), ids AS (
            SELECT rid FROM admitted WHERE rid IS NOT NULL OR steps IS NULL
            UNION SELECT (step->>'run_id')::uuid FROM admitted,
                jsonb_array_elements(steps->'steps') step WHERE step->>'run_id' IS NOT NULL
        ), observed AS (
            SELECT r.id,r.status,u.tokens,u.unknown,g.amount,g.unpriced
            FROM ids LEFT JOIN runtime_runs r ON r.id=ids.rid AND r.tenant_id=:tenant
             AND r.business_id=:business AND r.workspace_id=:workspace
             AND r.authorization_owner_id=:owner
            LEFT JOIN LATERAL (
                SELECT sum(CASE WHEN l.usage->>'total_tokens' ~ '^[0-9]+([.][0-9]+)?$'
                    THEN (l.usage->>'total_tokens')::numeric END) AS tokens,
                    bool_or(l.usage->>'status'='unknown' OR
                       coalesce(l.usage->>'total_tokens','') !~ '^[0-9]+([.][0-9]+)?$') AS unknown
                FROM runtime_usage_ledger l WHERE l.run_id=r.id AND l.tenant_id=:tenant
                    AND NOT EXISTS(SELECT 1 FROM runtime_usage_ledger s WHERE s.supersedes_id=l.id)
            ) u ON true
            LEFT JOIN LATERAL (
                SELECT sum(cost.amount) FILTER(WHERE cost.currency='CNY') AS amount,
                    bool_or(cost.amount IS NULL OR cost.currency<>'CNY') AS unpriced
                FROM gateway_calls call JOIN gateway_attempts attempt ON attempt.call_id=call.id
                LEFT JOIN gateway_costs cost ON cost.attempt_id=attempt.id AND cost.tenant_id=:tenant
                WHERE call.run_id=r.id AND call.tenant_id=:tenant
            ) g ON true
        )
        SELECT ceil(coalesce(sum(tokens),0)) AS tokens,coalesce(sum(amount),0) AS cost_cny,
            coalesce(bool_or(id IS NULL OR (status IN ('completed','failed','cancelled')
                AND (tokens IS NULL OR unknown))),false) AS missing_tokens,
            coalesce(bool_or(id IS NULL OR (status IN ('completed','failed','cancelled')
                AND (amount IS NULL OR unpriced))),false) AS missing_cost
        FROM observed""",
        pid=plan["id"],
        team=plan["team_id"],
        actor=plan["actor"],
        tenant=plan["tenant_id"],
        business=plan["business_id"],
        workspace=plan["workspace_id"],
        owner=str(plan["owner_id"]),
    )


async def limit(c: AsyncConnection, plan: dict, now: datetime) -> str | None:
    policy = plan["guardrails"]
    if policy.get("ends_at") and now >= datetime.fromisoformat(policy["ends_at"]):
        return "end_reached"
    if "max_runs" in policy and await one(
        c,
        """SELECT 1 FROM task_plan_runs WHERE plan_id=:pid AND status='admitted'
           LIMIT 1 OFFSET :offset""",
        pid=plan["id"],
        offset=policy["max_runs"] - 1,
    ):
        return "max_runs"
    if n := policy.get("max_consecutive_failures"):
        record = await one(
            c,
            """SELECT count(*) FILTER (WHERE status='failed' OR
            failure IS NOT NULL OR stop_reason='timeout' OR execution='failed') AS failures FROM (
            SELECT a.status,t.plan->>'failure' AS failure,t.stop_reason,r.status AS execution
            FROM task_plan_runs a LEFT JOIN ai_team_tasks t
              ON t.team_id=:team AND t.created_by=:actor AND t.id=a.task_id
            LEFT JOIN runtime_runs r ON r.id=coalesce(a.direct_run_id,t.run_id)
              AND r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
              AND r.authorization_owner_id=:owner
            WHERE a.plan_id=:pid AND a.revision=:revision AND a.status IN ('admitted','failed')
            ORDER BY a.queue_order DESC LIMIT :n) latest""",
            pid=plan["id"],
            revision=plan["revision"],
            team=plan["team_id"],
            actor=plan["actor"],
            tenant=plan["tenant_id"],
            business=plan["business_id"],
            workspace=plan["workspace_id"],
            owner=str(plan["owner_id"]),
            n=n,
        )
        if record["failures"] == n:
            return "failure_limit"
    if "token_budget" in policy or "cost_budget_cny" in policy:
        totals = await usage(c, plan)
        if "token_budget" in policy:
            if totals["missing_tokens"]:
                return "usage_unknown"
            if totals["tokens"] >= policy["token_budget"]:
                return "token_budget"
        if "cost_budget_cny" in policy:
            if totals["missing_cost"]:
                return "cost_unknown"
            if totals["cost_cny"] >= Decimal(policy["cost_budget_cny"]):
                return "cost_budget"
    return None
