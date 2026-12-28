from __future__ import annotations

import json
import logging
from uuid import UUID, uuid4

from agent_platform.business_capabilities.conversation.customer_scope import customer_scope
from agent_platform.business_capabilities.customer_service.service_apps.business_conversations import (
    BusinessConversationService,
)
from agent_platform.core_platform.authorization.bindings import RunIdentity, check_row_owner
from agent_platform.core_platform.platform_services.integrations.channels.base import (
    CHANNEL_WORK_CHANNEL,
    chunk_text,
)
from agent_platform.core_platform.platform_services.integrations.channels.registry import (
    chunk_size_for,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
    required,
    transaction,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    resolve_scope,
    scope_predicate,
)
from agent_platform.extension_contracts import BusinessScope

from .messages import transition_text
from .personal_assistant import PREFIX

logger = logging.getLogger(__name__)

# Where a conversation was opened. `source` records why it exists (business /
# playground / debug / open_platform), which is not the same question: a
# workspace employee chat and a real customer chat through a service application
# are both `business`, yet operators must be able to tell them apart.
CONVERSATION_CHANNELS = ("console", "workspace", "application", "api")


def derive_channel(source, application_id, external_id="") -> str:
    """The channel a conversation belongs to when the caller did not state one.

    KEEP IN SYNC with migration 0097: legacy rows (and the runtime's unbound
    insert path) carry no channel, so reads derive the same value the backfill
    wrote instead of rendering a blank cell.
    """
    if source in {"playground", "debug"}:
        return "console"
    if application_id is not None:
        return "application"
    if source == "business" and str(external_id).startswith("workspace-"):
        # Legacy heuristic only: workspace clients now send `channel` explicitly,
        # but rows created before that existed are still recognisable by their id.
        return "workspace"
    return "api"


def resolve_channel(channel, source, application_id, external_id="") -> str:
    value = channel or derive_channel(source, application_id, external_id)
    if value not in CONVERSATION_CHANNELS:
        raise DomainError("invalid_conversation_channel", 422)
    return value


async def add_message(c, cid, role, content, run_id=None):
    result = await execute(
        c,
        """INSERT INTO conversation_messages(id,conversation_id,role,content,run_id)
        VALUES(:id,:cid,:role,:content,:run) RETURNING id""",
        id=uuid4(),
        cid=cid,
        role=role,
        content=content,
        run=run_id,
    )
    message_id = result.scalar_one()
    if role != "user":
        targets = await many(
            c,
            """SELECT cc.channel_id,cc.conversation_id,cc.target,ch.provider
            FROM channel_conversations cc
            JOIN channels ch ON ch.id=cc.channel_id
            WHERE cc.conversation_id=:cid AND ch.enabled
                AND ch.provider <> 'generic_webhook'""",
            cid=cid,
        )
        for target in targets:
            parts = chunk_text(content, chunk_size_for(target["provider"]))
            for seq, part in enumerate(parts):
                await execute(
                    c,
                    """INSERT INTO channel_deliveries(
                        id,channel_id,conversation_id,message_id,role,content,target,seq
                    ) VALUES(
                        :delivery_id,:channel_id,:conversation_id,:message_id,:role,:content,
                        CAST(:target AS jsonb),:seq
                    )
                    ON CONFLICT(channel_id,message_id,seq) DO NOTHING""",
                    delivery_id=uuid4(),
                    channel_id=target["channel_id"],
                    conversation_id=target["conversation_id"],
                    message_id=message_id,
                    role=role,
                    content=part,
                    target=json.dumps(target["target"]),
                    seq=seq,
                )
        if targets:
            # Transactional wakeup for the delivery worker; a spurious notify is harmless.
            await execute(
                c, "SELECT pg_notify(:ch, :kind)", ch=CHANNEL_WORK_CHANNEL, kind="delivery"
            )
    await execute(c, "UPDATE runtime_conversations SET updated_at=now() WHERE id=:id", id=cid)
    return message_id


class ConversationService:
    def __init__(self, engine, history_turns=10, memory=None):
        self.engine = engine
        self.history_limit = history_turns * 2
        self.memory = memory

    async def list(self, tenant, limit=50, offset=0, scope: BusinessScope | None = None):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.connect() as c:
            return await many(
                c,
                """SELECT id,external_id,mode,agent_id,agent_version,application_id,
                application_version,deleted_agent,assigned_to,created_at,updated_at
                FROM runtime_conversations
                WHERE tenant_id=:t AND """
                + scope_sql
                + """
                  AND COALESCE(source,'business') <> 'debug'
                ORDER BY updated_at DESC LIMIT :lim OFFSET :off""",
                t=tenant,
                **scope_params,
                lim=limit,
                off=offset,
            )

    async def list_paginated(
        self,
        tenant,
        page=1,
        page_size=10,
        agent_id: str | None = None,
        status: str = "all",
        scope: BusinessScope | None = None,
        *,
        run_identity: RunIdentity | None = None,
        workspace_actor: str | None = None,
        customer_only: bool = False,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        page = max(page, 1)
        page_size = max(1, min(page_size, 100))
        # Preview/debug sessions live in the service-app drawer history, never
        # in the customer conversation workbench or its counts.
        where = "tenant_id=:t AND " + scope_sql + " AND COALESCE(source,'business') <> 'debug'"
        params = {
            "t": tenant,
            **scope_params,
            "lim": page_size,
            "off": (page - 1) * page_size,
        }
        extra = ""
        if customer_only and workspace_actor is None:
            where += " AND " + customer_scope("runtime_conversations")
        if workspace_actor is not None:
            where += """ AND channel='workspace' AND agent_id IS NOT NULL AND EXISTS (
                SELECT 1 FROM audit_records ar WHERE ar.tenant_id=runtime_conversations.tenant_id
                AND ar.workspace_id=runtime_conversations.workspace_id
                AND ar.business_id=runtime_conversations.business_id
                AND ar.action='conversation.created' AND ar.actor=:actor
                AND ar.resource=CAST(runtime_conversations.id AS text))"""
            params["actor"] = workspace_actor
            extra = """, (SELECT a.name FROM agents a WHERE a.id=runtime_conversations.agent_id
                AND a.tenant_id=runtime_conversations.tenant_id) AS agent_name,
                (SELECT left(m.content,100) FROM conversation_messages m
                WHERE m.conversation_id=runtime_conversations.id AND m.role='user'
                ORDER BY m.seq LIMIT 1) AS title,
                (SELECT left(m.content,100) FROM conversation_messages m
                WHERE m.conversation_id=runtime_conversations.id
                ORDER BY m.created_at DESC,m.id DESC LIMIT 1) AS preview"""
        if agent_id:
            where += " AND agent_id=:aid"
            params["aid"] = agent_id
        if status and status != "all":
            where += " AND mode=:status"
            params["status"] = status
        where += (
            " AND ((authorization_owner_id IS NULL AND source <> 'playground') OR "
            "(authorization_owner_id=:bound_owner AND workspace_id=:bound_workspace))"
        )
        params.update(
            bound_owner=run_identity.principal_id if run_identity else None,
            bound_workspace=run_identity.workspace_id if run_identity else None,
        )
        async with self.engine.connect() as c:
            total = await one(
                c,
                "SELECT count(*) AS total FROM runtime_conversations WHERE " + where,
                **{k: v for k, v in params.items() if k not in ("lim", "off")},
            )
            items = await many(
                c,
                """SELECT id,external_id,mode,agent_id,agent_version,application_id,
                application_version,deleted_agent,assigned_to,created_at,updated_at,channel,source"""
                + extra
                + " FROM runtime_conversations WHERE "
                + where
                + " ORDER BY updated_at DESC,id DESC LIMIT :lim OFFSET :off",
                **params,
            )
            return {
                "items": items,
                "total": total["total"],
                "page": page,
                "page_size": page_size,
            }

    async def workspace_links(
        self,
        tenant: str,
        actor: str,
        scope: BusinessScope | None,
        identity: RunIdentity | None,
        *,
        role: str,
        page: int = 1,
        cid: UUID | None = None,
        save: UUID | None = None,
    ) -> list[dict]:
        """Keep a reference only. Recheck ownership and conversation visibility on every read."""
        clause, params = scope_predicate(resolve_scope(tenant, scope), "c")
        params.update(
            tenant=tenant,
            actor=actor,
            role=role,
            owner=identity.principal_id if identity else None,
            workspace=identity.workspace_id if identity else None,
        )
        visible = (
            """
            JOIN runtime_conversations c ON c.id=m.conversation_id
            WHERE c.tenant_id=:tenant AND c.channel='workspace' AND c.source='business'
            AND c.agent_id IS NOT NULL AND m.role=:role AND m.role IN ('user','assistant')
            AND (c.authorization_owner_id IS NULL OR
                 (c.authorization_owner_id=:owner AND c.workspace_id=:workspace))
            AND EXISTS (SELECT 1 FROM audit_records a WHERE a.actor=:actor
                AND a.tenant_id=c.tenant_id AND a.business_id=c.business_id
                AND a.workspace_id=c.workspace_id AND a.action='conversation.created'
                AND a.resource=CAST(c.id AS text))
            AND """
            + clause
        )
        if cid is not None:
            visible += " AND c.id=:cid"
            params["cid"] = cid
        async with self.engine.begin() as conn:
            if save is not None:
                required(
                    await one(
                        conn,
                        "SELECT m.id FROM conversation_messages m "
                        + visible
                        + " AND m.id=:mid FOR KEY SHARE OF m",
                        mid=save,
                        **params,
                    )
                )
                await execute(
                    conn,
                    """INSERT INTO workspace_chat_links(actor,message_id)
                    VALUES (:actor,:mid) ON CONFLICT DO NOTHING""",
                    actor=actor,
                    mid=save,
                )
                return []
            return await many(
                conn,
                """SELECT m.id,m.content,m.run_id,c.id AS conversation_id,c.agent_id,l.saved_at,
                (SELECT name FROM agents WHERE id=c.agent_id AND tenant_id=c.tenant_id) AS agent_name,
                (SELECT status FROM runtime_runs WHERE id=m.run_id AND conversation_id=c.id) AS status
                FROM workspace_chat_links l JOIN conversation_messages m ON m.id=l.message_id """
                + visible
                + """ AND l.actor=:actor
                ORDER BY l.saved_at DESC,m.id DESC LIMIT 13 OFFSET :offset""",
                offset=(page - 1) * 12,
                **params,
            )

    async def workspace_steps(
        self, tenant: str, cid: UUID, scope: BusinessScope | None, run_id: UUID | None = None
    ) -> list[dict]:
        """Called after conversation access verification. Exclude tool inputs and outputs."""
        clause, params = scope_predicate(resolve_scope(tenant, scope), "r")
        async with self.engine.connect() as conn:
            return await many(
                conn,
                """
                SELECT e.run_id,e.seq,e.type,e.created_at,e.data->>'name' AS name,
                    e.data->'duration_ms' AS duration_ms,e.data->'ok' AS ok,
                    e.data->'result_chars' AS result_chars,
                    e.data->'progress' AS progress,
                    e.data->'context_budget' AS context_budget,
                    e.data->'usage'->'total_tokens' AS total_tokens
                FROM runtime_events e JOIN runtime_runs r ON r.id=e.run_id
                WHERE r.conversation_id=:cid AND r.tenant_id=:tenant AND """
                + clause
                + """
                AND (CAST(:run_id AS uuid) IS NULL OR r.id=:run_id)
                AND (e.type IN ('tool.started','tool.completed','model.started','run.started',
                    'run.completed','run.failed','run.cancelled','run.queued','run.cancel_requested')
                     OR (e.type='model.completed' AND e.data->'context_budget' IS NOT NULL))
                ORDER BY r.created_at DESC,e.seq DESC LIMIT 100""",
                run_id=run_id,
                cid=cid,
                tenant=tenant,
                **params,
            )

    async def agent_counts(
        self, tenant, agent_id: str | None = None, scope: BusinessScope | None = None
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        where = "tenant_id=:t AND " + scope_sql + " AND COALESCE(source,'business') <> 'debug'"
        params = {
            "t": tenant,
            **scope_params,
        }
        if agent_id:
            where += " AND agent_id=:aid"
            params["aid"] = agent_id
        async with self.engine.connect() as c:
            row = await one(
                c,
                """SELECT
                    count(*)::int AS total,
                    count(*) FILTER (WHERE mode='bot')::int AS bot,
                    count(*) FILTER (WHERE mode='waiting')::int AS waiting,
                    count(*) FILTER (WHERE mode='human')::int AS human,
                    count(*) FILTER (WHERE mode='closed')::int AS closed
                FROM runtime_conversations WHERE """
                + where,
                **params,
            )
            return row

    async def customer_overview(
        self,
        tenant: str,
        scope: BusinessScope,
        identity: RunIdentity | None,
        days: int,
        offset: int,
    ) -> dict:
        clause, params = scope_predicate(resolve_scope(tenant, scope), "v")
        # Calendar buckets use the requesting operator's UTC offset.
        async with self.engine.connect() as c:
            return required(
                await one(
                    c,
                    """
                WITH visible AS (
                  SELECT v.id,v.mode,v.created_at,v.business_id,v.workspace_id,v.tenant_id
                  FROM runtime_conversations v WHERE v.tenant_id=:tenant AND """
                    + clause
                    + " AND "
                    + customer_scope("v")
                    + """
                ), clock AS (
                  SELECT (now() AT TIME ZONE 'UTC' + make_interval(mins => :offset))::date AS today
                ), calendar AS (
                  SELECT today - i AS day FROM clock,generate_series(0,CAST(:days AS integer)-1) i
                ), cases AS (
                  SELECT t.status,t.created_at,t.id,t.conversation_id FROM tickets t JOIN visible v
                  ON (t.conversation_id,t.tenant_id,t.business_id,t.workspace_id)
                   = (v.id,v.tenant_id,v.business_id,v.workspace_id)
                ), incoming AS (
                  SELECT (created_at AT TIME ZONE 'UTC' + make_interval(mins => :offset))::date AS day,
                         count(*) AS chats FROM visible GROUP BY 1
                ), opened AS (
                  SELECT (created_at AT TIME ZONE 'UTC' + make_interval(mins => :offset))::date AS day,
                         count(*) AS tickets FROM cases GROUP BY 1
                ), approvals AS (
                  SELECT a.conversation_id FROM pending_actions a JOIN visible v
                  ON (a.conversation_id,a.tenant_id,a.business_id,a.workspace_id)
                   = (v.id,v.tenant_id,v.business_id,v.workspace_id)
                  WHERE a.status='pending' AND a.expires_at>now() ORDER BY a.expires_at
                )
                SELECT count(*) FILTER(WHERE mode='bot') AS bot,
                       count(*) FILTER(WHERE mode='waiting') AS waiting,
                       count(*) FILTER(WHERE mode='human') AS human,
                       count(*) FILTER(WHERE mode='closed') AS closed,
                       (SELECT count(*) FROM cases WHERE status='open') AS pending,
                       (SELECT count(*) FROM approvals) AS approvals,
                       (SELECT conversation_id FROM approvals LIMIT 1) AS approval_id,
                       (SELECT jsonb_agg(jsonb_build_object('day',day,'chats',coalesce(chats,0),
                           'tickets',coalesce(tickets,0)) ORDER BY day)
                         FROM calendar LEFT JOIN incoming USING(day) LEFT JOIN opened USING(day)) AS trend
                FROM visible""",
                    tenant=tenant,
                    days=days,
                    offset=offset,
                    bound_owner=identity.principal_id if identity else None,
                    bound_workspace=identity.workspace_id if identity else None,
                    **params,
                )
            )

    async def counts_by_agent(
        self, tenant, scope: BusinessScope | None = None, *, customer_only=False, run_identity=None
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved, "r")
        scope_sql = scope_sql + " AND COALESCE(r.source,'business') <> 'debug'"
        if customer_only:
            scope_sql += " AND " + customer_scope("r")
            scope_params.update(
                bound_owner=run_identity.principal_id if run_identity else None,
                bound_workspace=run_identity.workspace_id if run_identity else None,
            )
        async with self.engine.connect() as c:
            rows = await many(
                c,
                """SELECT
                    r.agent_id,
                    COALESCE(a.name, r.agent_id::text) AS name,
                    count(*)::int AS total,
                    count(*) FILTER (WHERE r.mode='bot')::int AS bot,
                    count(*) FILTER (WHERE r.mode='waiting')::int AS waiting,
                    count(*) FILTER (WHERE r.mode='human')::int AS human,
                    count(*) FILTER (WHERE r.mode='closed')::int AS closed
                FROM runtime_conversations r
                LEFT JOIN agents a ON a.id = r.agent_id AND a.tenant_id = r.tenant_id
                    AND a.business_id=r.business_id AND a.workspace_id=r.workspace_id
                WHERE r.tenant_id=:t AND """
                + scope_sql
                + """
                GROUP BY r.agent_id, a.name
                ORDER BY total DESC, r.agent_id""",
                t=tenant,
                **scope_params,
            )
            return {"items": rows, "total": len(rows)}

    async def agent_records(
        self,
        tenant,
        aid,
        source="all",
        q="",
        page=1,
        page_size=20,
        status="all",
        scope: BusinessScope | None = None,
        *,
        run_identity: RunIdentity | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        where = (
            """tenant_id=:t AND """
            + scope_sql
            + """ AND agent_id=:aid
                   AND (:source='all' OR source=:source)
                   AND (:q='' OR external_id ILIKE :pattern
                        OR EXISTS (SELECT 1 FROM conversation_messages cm
                                   WHERE cm.conversation_id=runtime_conversations.id
                                     AND cm.content ILIKE :pattern))"""
        )
        params = {
            "t": tenant,
            **scope_params,
            "aid": aid,
            "source": source,
            "q": q,
            "pattern": "%" + q + "%",
            "status": status,
        }
        where += (
            " AND ((authorization_owner_id IS NULL AND source <> 'playground') OR "
            "(authorization_owner_id=:bound_owner AND workspace_id=:bound_workspace))"
        )
        params.update(
            bound_owner=run_identity.principal_id if run_identity else None,
            bound_workspace=run_identity.workspace_id if run_identity else None,
        )
        # "Only failed" is raised from run level to conversation level: a session
        # qualifies when any of its runs failed, so the row still shows the whole
        # session and the expanded runs show which attempt actually broke.
        where += (
            " AND (:status='all' OR EXISTS (SELECT 1 FROM runtime_runs rr"
            " WHERE rr.conversation_id=runtime_conversations.id AND rr.tenant_id=:t"
            " AND rr.status='failed'))"
        )
        async with self.engine.connect() as c:
            required(
                await one(
                    c,
                    """SELECT id FROM agents
                    WHERE id=:aid AND tenant_id=:t AND """
                    + scope_sql,
                    t=tenant,
                    aid=aid,
                    **scope_params,
                ),
                "agent_not_found",
            )
            total = await one(
                c, "SELECT count(*) AS total FROM runtime_conversations WHERE " + where, **params
            )
            items = await many(
                c,
                """SELECT id,external_id,mode,agent_id,agent_version,application_id,
                application_version,source,created_at,updated_at,
                COALESCE(channel, CASE
                    WHEN source IN ('playground','debug') THEN 'console'
                    WHEN application_id IS NOT NULL THEN 'application'
                    WHEN source='business' AND left(external_id,10)='workspace-' THEN 'workspace'
                    ELSE 'api' END) AS channel,
                (SELECT content FROM conversation_messages WHERE conversation_id=runtime_conversations.id
                 ORDER BY seq DESC LIMIT 1) AS last_message,
                (SELECT count(*) FROM runtime_runs r
                 WHERE r.conversation_id=runtime_conversations.id AND r.tenant_id=:t) AS run_count,
                (SELECT count(*) FROM runtime_runs r
                 WHERE r.conversation_id=runtime_conversations.id AND r.tenant_id=:t
                   AND r.status='failed') AS failed_count,
                latest.last_run_status,
                COALESCE(latest.engine, session_execution_config -> 'engine')
                    ->> 'engine_id' AS last_engine_id,
                COALESCE(latest.engine, session_execution_config -> 'engine')
                    ->> 'protocol_id' AS last_engine_protocol,
                session_mode
                FROM runtime_conversations
                LEFT JOIN LATERAL (
                    SELECT r.status AS last_run_status, r.config #> '{agent,config,engine}' AS engine
                    FROM runtime_runs r
                    WHERE r.conversation_id=runtime_conversations.id AND r.tenant_id=:t
                    ORDER BY r.created_at DESC, r.id DESC LIMIT 1
                ) latest ON true WHERE """
                + where
                + " ORDER BY updated_at DESC,id DESC LIMIT :lim OFFSET :off",
                **params,
                lim=page_size,
                off=(page - 1) * page_size,
            )
            return {"items": items, "total": total["total"], "page": page, "page_size": page_size}

    async def history(
        self,
        tenant,
        cid,
        before=None,
        limit=50,
        scope: BusinessScope | None = None,
        *,
        run_identity: RunIdentity | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.connect() as c:
            conversation = required(
                await one(
                    c,
                    """SELECT authorization_owner_id,tenant_id,business_id,workspace_id,channel FROM runtime_conversations
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql,
                    id=cid,
                    t=tenant,
                    **scope_params,
                )
            )
            if conversation["authorization_owner_id"] is not None:
                check_row_owner(run_identity, conversation)
            rows = await many(
                c,
                """SELECT * FROM conversation_messages WHERE conversation_id=:id
                AND (:before=0 OR seq<:before) ORDER BY seq DESC LIMIT :lim""",
                id=cid,
                before=before or 0,
                lim=limit + 1,
            )
            from agent_platform.business_capabilities.attachments.service import history_files

            await history_files(c, run_identity, rows[:limit])
            result = {"items": list(reversed(rows[:limit])), "has_more": len(rows) > limit}
            if not before and run_identity and conversation["channel"] == "workspace":
                from agent_platform.business_capabilities.attachments.conversation import context

                result["attachment_context"] = await context(c, run_identity, cid)
            return result

    async def create(
        self,
        tenant,
        actor,
        external_id,
        agent_id=None,
        connection=None,
        source="business",
        identity=None,
        scope: BusinessScope | None = None,
        application_id=None,
        application_version=None,
        agent_version=None,
        authorization_owner_id: str | None = None,
        channel: str | None = None,
        personal_assistant: bool = False,
    ):
        if str(external_id).startswith(PREFIX) != personal_assistant:
            raise DomainError("reserved_conversation_id", 422)
        query_scope = resolve_scope(tenant, scope)
        resolved = persisted_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(query_scope)
        if source not in {"business", "playground", "debug", "open_platform"}:
            raise DomainError("invalid_conversation_source", 422)
        if source == "playground" and not agent_id:
            raise DomainError("playground_agent_required", 422)
        # Playground rows are read through the ownership gate, and that gate has
        # no "unowned means shared" fallback for this source: a playground row
        # whose owner stays NULL can be created but never reopened. Service
        # tokens and service credentials resolve no principal, so refuse the
        # creation instead of leaving an orphaned conversation behind.
        if source == "playground" and not authorization_owner_id:
            raise DomainError("playground_owner_required", 403)
        if application_id is not None and (
            application_version is None or agent_id is None or agent_version is None
        ):
            raise DomainError("conversation_application_context_incomplete", 422)
        async with transaction(self.engine, connection) as c:
            example_agent = False
            session_mode = "ephemeral"
            session_execution_config = None
            if source == "playground":
                agent = required(
                    await one(
                        c,
                        """SELECT published_version,archived FROM agents
                        WHERE id=:id AND tenant_id=:t AND """
                        + scope_sql
                        + " FOR SHARE",
                        id=agent_id,
                        t=tenant,
                        **scope_params,
                    ),
                    "agent_not_found",
                )
                if agent["archived"] or agent["published_version"] is None:
                    raise DomainError("agent_not_available", 409)
            if agent_id:
                agent = required(
                    await one(
                        c,
                        """SELECT id,is_example,published_version FROM agents
                        WHERE id=:id AND tenant_id=:t AND """
                        + scope_sql
                        + " FOR KEY SHARE",
                        id=agent_id,
                        t=tenant,
                        **scope_params,
                    ),
                    "agent_not_found",
                )
                example_agent = agent["is_example"]
                selected_version = agent_version or agent["published_version"]
                if selected_version is not None:
                    version_row = await one(
                        c,
                        """SELECT config FROM agent_versions
                        WHERE agent_id=:id AND version=:version""",
                        id=agent_id,
                        version=selected_version,
                    )
                    if version_row:
                        config = version_row["config"]
                        engine = config.get("engine") or {}
                        codex = config.get("codex") or {}
                        if (
                            engine.get("engine_id") == "codex"
                            and engine.get("protocol_id") in ("cli_exec", "app_server")
                            and codex.get("session_mode") == "persistent"
                        ):
                            if authorization_owner_id is None:
                                raise DomainError("persistent_session_owner_required", 403)
                            agent_version = selected_version
                            session_mode = "persistent"
                            session_execution_config = json.dumps(
                                {
                                    "agent_version": selected_version,
                                    "engine": engine,
                                    "model_profile_id": codex.get("model_profile_id"),
                                    "model_profile_version": codex.get("model_profile_version"),
                                }
                            )
            # Customer identity resolution (Phase 2, FR-1). Conservative by
            # design: playground conversations and example agents never resolve;
            # any failure leaves customer_id NULL and never blocks creation.
            customer_id = None
            if identity and source != "playground" and not example_agent and self.memory:
                try:
                    async with c.begin_nested():
                        customer_id = await self.memory.resolve_customer(
                            c, tenant, identity["source"], identity["external_key"]
                        )
                except Exception:
                    logger.warning(
                        "Customer identity resolution failed for source=%s; "
                        "conversation proceeds without a customer",
                        identity.get("source"),
                        exc_info=True,
                    )
                    customer_id = None
            row = await one(
                c,
                """INSERT INTO runtime_conversations(
                    id,tenant_id,business_id,workspace_id,external_id,agent_id,agent_version,
                    application_id,application_version,source,customer_id,authorization_owner_id,
                    channel,session_mode,session_execution_config
                )
                VALUES(
                    :id,:t,:business,:workspace,:external,:aid,:agent_version,
                    :application_id,:application_version,:source,:customer,:authorization_owner_id,
                    :channel,:session_mode,CAST(:session_execution_config AS jsonb)
                )
                ON CONFLICT(tenant_id,business_id,workspace_id,external_id)
                DO NOTHING RETURNING *""",
                id=uuid4(),
                t=tenant,
                business=resolved.business_id,
                workspace=resolved.workspace_id,
                external=external_id,
                aid=agent_id,
                agent_version=agent_version,
                application_id=application_id,
                application_version=application_version,
                source=source,
                customer=customer_id,
                authorization_owner_id=authorization_owner_id,
                channel=resolve_channel(channel, source, application_id, external_id),
                session_mode=session_mode,
                session_execution_config=session_execution_config,
            )
            if not row:
                raise DomainError("conversation_exists", 409)
            await audit(c, tenant, actor, "conversation.created", row["id"])
            row.pop("authorization_owner_id", None)
            row.pop("session_execution_config", None)
            return row

    async def detail(
        self,
        tenant,
        cid,
        after=0,
        scope: BusinessScope | None = None,
        *,
        run_identity: RunIdentity | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.connect() as c:
            row = required(
                await one(
                    c,
                    """SELECT * FROM runtime_conversations
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql,
                    id=cid,
                    t=tenant,
                    **scope_params,
                )
            )
            if row["authorization_owner_id"] is not None:
                check_row_owner(run_identity, row)
            row.pop("authorization_owner_id")
            row["channel"] = row.get("channel") or derive_channel(
                row["source"], row.get("application_id"), row["external_id"]
            )
            if row["mode"] == "closed":
                row["outcome"] = await one(
                    c,
                    """SELECT resolved,reason,rating FROM customer_service_outcomes
                     WHERE archived_at IS NULL AND conversation_id=:cid AND tenant_id=:tenant AND business_id=:b AND workspace_id=:w""",
                    cid=cid,
                    tenant=tenant,
                    b=row["business_id"],
                    w=row["workspace_id"],
                )
            row["messages"] = await many(
                c,
                (
                    """SELECT * FROM (SELECT * FROM conversation_messages
                WHERE conversation_id=:id AND seq>:after ORDER BY seq DESC LIMIT 200) recent ORDER BY seq"""
                    if after == 0
                    else """SELECT * FROM conversation_messages
                WHERE conversation_id=:id AND seq>:after ORDER BY seq LIMIT 200"""
                ),
                id=cid,
                after=after,
            )
            row["runs"] = await self._runs(c, cid, tenant, scope_sql, scope_params)
            row["actions"] = await many(
                c,
                """SELECT * FROM pending_actions WHERE conversation_id=:id
                AND tenant_id=:t AND """
                + scope_sql
                + """
                ORDER BY created_at DESC LIMIT 30""",
                id=cid,
                t=tenant,
                **scope_params,
            )
            return row

    async def _runs(self, c, cid, tenant, scope_sql, scope_params, limit=20):
        """Runs of one conversation — shared by `detail` and the light `runs` view."""
        return await many(
            c,
            """SELECT id,status,output,error_code,created_at,cancel_requested,
            extract(epoch FROM finished_at - started_at)::float8 AS duration FROM runtime_runs
            WHERE conversation_id=:id AND tenant_id=:t AND """
            + scope_sql
            + """
            ORDER BY created_at DESC LIMIT :lim""",
            id=cid,
            t=tenant,
            lim=limit,
            **scope_params,
        )

    async def runs(
        self,
        tenant,
        cid,
        scope: BusinessScope | None = None,
        *,
        run_identity: RunIdentity | None = None,
        limit=20,
    ):
        """Lightweight runs feed: no messages, no actions, no conversation row."""
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.connect() as c:
            conversation = required(
                await one(
                    c,
                    """SELECT authorization_owner_id,tenant_id,business_id,workspace_id
                    FROM runtime_conversations
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql,
                    id=cid,
                    t=tenant,
                    **scope_params,
                )
            )
            if conversation["authorization_owner_id"] is not None:
                check_row_owner(run_identity, conversation)
            return await self._runs(c, cid, tenant, scope_sql, scope_params, limit)

    async def human_reply(
        self,
        tenant,
        actor,
        cid,
        content,
        administrator=False,
        scope: BusinessScope | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.begin() as c:
            row = required(
                await one(
                    c,
                    """SELECT * FROM runtime_conversations
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql
                    + " FOR UPDATE",
                    id=cid,
                    t=tenant,
                    **scope_params,
                )
            )
            if row["mode"] != "human":
                raise DomainError("conversation_not_claimed", 409)
            if not administrator and row["assigned_to"] != actor:
                raise DomainError("conversation_assignee_required", 403)
            runtime_message_id = await add_message(c, cid, "human", content)
            await BusinessConversationService.append_runtime_message(
                c,
                tenant_id=tenant,
                runtime_conversation_id=cid,
                role="human",
                content=content,
                runtime_message_id=runtime_message_id,
                scope=BusinessScope(
                    tenant_id=tenant,
                    business_id=row["business_id"],
                    workspace_id=row["workspace_id"],
                ),
            )
            await execute(
                c,
                """UPDATE runtime_conversations SET history=CAST(:msg AS jsonb)
                WHERE id=:id""",
                id=cid,
                msg=json.dumps(
                    (
                        [*row["history"], {"role": "assistant", "content": content}][
                            -self.history_limit :
                        ]
                    )
                    if self.history_limit
                    else []
                ),
            )
            await audit(c, tenant, actor, "conversation.human_reply", cid)
            return {"sent": True}

    async def transition(
        self,
        tenant,
        actor,
        cid,
        operation,
        revision,
        scope: BusinessScope | None = None,
        *,
        customer_locale: str | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.begin() as c:
            row = required(
                await one(
                    c,
                    """SELECT * FROM runtime_conversations
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql
                    + " FOR UPDATE",
                    id=cid,
                    t=tenant,
                    **scope_params,
                )
            )
            if row.get("deleted_agent"):
                raise DomainError("conversation_agent_deleted", 409)
            if row["revision"] != revision:
                raise DomainError("conversation_revision_conflict", 409)
            if (
                operation == "close"
                and row["mode"] != "bot"
                or operation == "reopen"
                and row["mode"] != "closed"
            ):
                raise DomainError("invalid_conversation_transition", 409)
            if await one(
                c,
                """SELECT id FROM runtime_runs
                WHERE conversation_id=:id AND tenant_id=:t AND """
                + scope_sql
                + """
                  AND status IN ('queued','running')""",
                id=cid,
                t=tenant,
                **scope_params,
            ):
                raise DomainError("conversation_busy", 409)
            updated = await one(
                c,
                """UPDATE runtime_conversations
                SET mode=:mode,updated_at=now()
                WHERE id=:id AND tenant_id=:t AND """
                + scope_sql
                + """
                RETURNING *""",
                id=cid,
                t=tenant,
                **scope_params,
                mode="closed" if operation == "close" else "bot",
            )
            language = customer_locale
            if not language and row.get("agent_id"):
                version = await one(
                    c,
                    """SELECT v.config->>'reply_language' AS language
                    FROM agents a JOIN agent_versions v ON v.agent_id=a.id
                    AND v.version=COALESCE(:version, a.published_version)
                    WHERE a.id=:aid AND a.tenant_id=:tenant""",
                    version=row.get("agent_version"),
                    aid=row["agent_id"],
                    tenant=tenant,
                )
                language = version and version["language"]
            recent = None
            if not language or language == "auto":
                recent = await one(
                    c,
                    """SELECT left(content, 1000) AS text FROM conversation_messages
                    WHERE conversation_id=:cid AND role='user'
                    ORDER BY created_at DESC,id DESC LIMIT 1""",
                    cid=cid,
                )
            system_content = transition_text(operation, language, recent["text"] if recent else "")
            runtime_message_id = await add_message(c, cid, "system", system_content)
            await BusinessConversationService.append_runtime_message(
                c,
                tenant_id=tenant,
                runtime_conversation_id=cid,
                role="system",
                content=system_content,
                runtime_message_id=runtime_message_id,
                scope=BusinessScope(
                    tenant_id=tenant,
                    business_id=updated["business_id"],
                    workspace_id=updated["workspace_id"],
                ),
            )
            await BusinessConversationService.set_status_for_runtime(
                c,
                tenant=tenant,
                runtime_conversation_id=cid,
                status="closed" if operation == "close" else "open",
                assigned_to=updated.get("assigned_to"),
                scope=BusinessScope(
                    tenant_id=tenant,
                    business_id=updated["business_id"],
                    workspace_id=updated["workspace_id"],
                ),
            )
            if operation == "reopen":
                await one(
                    c,
                    """UPDATE customer_service_outcomes SET archived_at=now()
                    WHERE conversation_id=:cid AND tenant_id=:tenant AND archived_at IS NULL
                    RETURNING id""",
                    cid=cid,
                    tenant=tenant,
                )
            await audit(c, tenant, actor, "conversation." + operation, cid)
            updated.pop("authorization_owner_id", None)
            return updated
