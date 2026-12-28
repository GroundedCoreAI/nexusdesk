from uuid import UUID, uuid4

from agent_platform.business_capabilities.conversation.customer_scope import customer_scope
from agent_platform.business_capabilities.conversation.messages import conversation_language
from agent_platform.business_capabilities.conversation.service import add_message
from agent_platform.business_capabilities.customer_service.service_apps.business_conversations import (
    BusinessConversationService,
)
from agent_platform.business_capabilities.service_messages import service_text
from agent_platform.core_platform.authorization.bindings import RunIdentity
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
    resolve_scope,
    scope_predicate,
)
from agent_platform.extension_contracts import BusinessScope

from .context import build_handoff_context


class HandoffService:
    def __init__(self, engine, repository):
        self.engine, self.repository = engine, repository

    async def list(
        self,
        tenant,
        scope: BusinessScope | None = None,
        *,
        cid: UUID | None = None,
        waiting_first: bool = False,
        run_identity: RunIdentity | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved, "h")
        async with self.engine.connect() as c:
            return await many(
                c,
                """SELECT h.*,v.external_id FROM handoffs h
                JOIN runtime_conversations v ON (v.id,v.tenant_id,v.business_id,v.workspace_id)
                =(h.conversation_id,h.tenant_id,h.business_id,h.workspace_id)
                WHERE h.tenant_id=:t AND (CAST(:cid AS uuid) IS NULL OR h.conversation_id=:cid) AND """
                + scope_sql
                + " AND "
                + customer_scope("v")
                + """
                ORDER BY CASE WHEN :waiting_first AND h.status='waiting' THEN 0 ELSE 1 END,
                    h.created_at DESC LIMIT 100""",
                waiting_first=waiting_first,
                t=tenant,
                cid=cid,
                **scope_params,
                bound_owner=run_identity.principal_id if run_identity else None,
                bound_workspace=run_identity.workspace_id if run_identity else None,
            )

    async def context(self, tenant, hid, scope: BusinessScope | None = None):
        """Aggregate scenario, object, facts, decisions and execution evidence.

        The handoff row is read with the caller's tenant and business scope, so a
        cross-scope identifier always resolves to 404 instead of partial data.
        """

        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.connect() as c:
            handoff = required(
                await one(
                    c,
                    """SELECT * FROM handoffs
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql,
                    id=hid,
                    t=tenant,
                    **scope_params,
                ),
                "handoff_not_found",
            )
            return await build_handoff_context(c, tenant, resolved, handoff)

    async def request(
        self,
        tenant,
        actor,
        cid,
        reason,
        connection=None,
        scope: BusinessScope | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with transaction(self.engine, connection) as c:
            conv = required(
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
            if conv["mode"] == "closed":
                raise DomainError("conversation_closed", 409)
            existing = await one(
                c,
                "SELECT * FROM handoffs WHERE conversation_id=:id AND status IN ('waiting','active')",
                id=cid,
            )
            if existing:
                return existing
            messages = await many(
                c,
                "SELECT role,content FROM conversation_messages WHERE conversation_id=:id ORDER BY seq DESC LIMIT 10",
                id=cid,
            )
            locale = await conversation_language(c, tenant, conv)
            recent = "\n".join(f"{m['role']}: {m['content'][:300]}" for m in reversed(messages))
            # Rolling summary (when present) plus the recent raw messages; without
            # a summary the handoff text is exactly what it used to be.
            if conv.get("summary"):
                summary = service_text.text("summary", locale).format(
                    summary=conv["summary"], recent=recent
                )
            else:
                summary = recent
            row = await one(
                c,
                """INSERT INTO handoffs(
                    id,tenant_id,business_id,workspace_id,conversation_id,reason,summary
                )
                VALUES(:id,:t,:business,:workspace,:cid,:reason,:summary) RETURNING *""",
                id=uuid4(),
                t=tenant,
                business=conv["business_id"],
                workspace=conv["workspace_id"],
                cid=cid,
                reason=reason,
                summary=summary,
            )
            await execute(
                c,
                "UPDATE runtime_conversations SET mode='waiting',updated_at=now() WHERE id=:id",
                id=cid,
            )
            runs = await many(
                c,
                "SELECT id,status FROM runtime_runs WHERE conversation_id=:id AND status IN ('queued','running') FOR UPDATE",
                id=cid,
            )
            for run in runs:
                if run["status"] == "queued":
                    await execute(
                        c,
                        "UPDATE runtime_runs SET cancel_requested=true,status='cancelled',finished_at=now() WHERE id=:id",
                        id=run["id"],
                    )
                    await BusinessConversationService.finish_turn_from_runtime(
                        c,
                        runtime_run_id=run["id"],
                        tenant_id=tenant,
                        business_id=conv["business_id"],
                        workspace_id=conv["workspace_id"],
                        status="cancelled",
                        error_code=None,
                    )
                    await self.repository._event(
                        c, run["id"], "run.cancelled", {"reason": "human_handoff"}
                    )
                else:
                    await execute(
                        c,
                        "UPDATE runtime_runs SET cancel_requested=true WHERE id=:id",
                        id=run["id"],
                    )
                    await self.repository._event(
                        c, run["id"], "run.cancel_requested", {"reason": "human_handoff"}
                    )
            system_content = service_text.text("paused", locale)
            runtime_message_id = await add_message(c, cid, "system", system_content)
            handoff_scope = BusinessScope(
                tenant_id=tenant,
                business_id=conv["business_id"],
                workspace_id=conv["workspace_id"],
            )
            await BusinessConversationService.set_status_for_runtime(
                c,
                tenant=tenant,
                runtime_conversation_id=cid,
                status="waiting",
                assigned_to=conv.get("assigned_to"),
                scope=handoff_scope,
            )
            await BusinessConversationService.append_runtime_message(
                c,
                tenant_id=tenant,
                runtime_conversation_id=cid,
                role="system",
                content=system_content,
                runtime_message_id=runtime_message_id,
                scope=handoff_scope,
            )
            await audit(c, tenant, actor, "handoff.requested", row["id"])
            return row

    async def transition(
        self,
        tenant,
        actor,
        hid,
        operation,
        assignee=None,
        revision=None,
        administrator=False,
        scope: BusinessScope | None = None,
    ):
        resolved = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved)
        async with self.engine.begin() as c:
            ref = required(
                await one(
                    c,
                    (
                        """SELECT conversation_id FROM handoffs
                        WHERE id=:id AND tenant_id=:t AND """
                        + scope_sql
                    ),
                    id=hid,
                    t=tenant,
                    **scope_params,
                )
            )
            conversation = await one(
                c,
                """SELECT id,agent_id,agent_version FROM runtime_conversations
                WHERE id=:id AND tenant_id=:t AND """
                + scope_sql
                + " FOR UPDATE",
                id=ref["conversation_id"],
                t=tenant,
                **scope_params,
            )
            handoff = required(
                await one(
                    c,
                    """SELECT * FROM handoffs
                    WHERE id=:id AND tenant_id=:t AND """
                    + scope_sql
                    + " FOR UPDATE",
                    id=hid,
                    t=tenant,
                    **scope_params,
                )
            )
            if revision is not None and handoff["revision"] != revision:
                raise DomainError("handoff_revision_conflict", 409)
            if not administrator and (
                (operation == "claim" and assignee not in (None, actor))
                or (operation != "claim" and handoff["assignee"] != actor)
            ):
                raise DomainError("handoff_assignee_required", 403)
            if operation == "claim":
                if handoff["status"] != "waiting":
                    raise DomainError("handoff_not_waiting", 409)
                row = await one(
                    c,
                    "UPDATE handoffs SET status='active',assignee=:who WHERE id=:id RETURNING *",
                    id=hid,
                    who=assignee or actor,
                )
                await execute(
                    c,
                    "UPDATE runtime_conversations SET mode='human',assigned_to=:who,updated_at=now() WHERE id=:id",
                    id=ref["conversation_id"],
                    who=assignee or actor,
                )
                await BusinessConversationService.set_status_for_runtime(
                    c,
                    tenant=tenant,
                    runtime_conversation_id=ref["conversation_id"],
                    status="human",
                    assigned_to=assignee or actor,
                    scope=BusinessScope(
                        tenant_id=tenant,
                        business_id=handoff["business_id"],
                        workspace_id=handoff["workspace_id"],
                    ),
                )
            else:
                if handoff["status"] != "active":
                    raise DomainError("handoff_not_active", 409)
                row = await one(
                    c,
                    "UPDATE handoffs SET status='resolved',closed_at=now() WHERE id=:id RETURNING *",
                    id=hid,
                )
                await execute(
                    c,
                    "UPDATE runtime_conversations SET mode=:mode,assigned_to=NULL,updated_at=now() WHERE id=:id",
                    id=ref["conversation_id"],
                    mode="bot" if operation == "resume" else "closed",
                )
                locale = await conversation_language(c, tenant, conversation)
                system_content = service_text.text(
                    "resumed" if operation == "resume" else "ended", locale
                )
                runtime_message_id = await add_message(
                    c,
                    ref["conversation_id"],
                    "system",
                    system_content,
                )
                handoff_scope = BusinessScope(
                    tenant_id=tenant,
                    business_id=handoff["business_id"],
                    workspace_id=handoff["workspace_id"],
                )
                await BusinessConversationService.set_status_for_runtime(
                    c,
                    tenant=tenant,
                    runtime_conversation_id=ref["conversation_id"],
                    status="open" if operation == "resume" else "closed",
                    assigned_to=None,
                    scope=handoff_scope,
                )
                await BusinessConversationService.append_runtime_message(
                    c,
                    tenant_id=tenant,
                    runtime_conversation_id=ref["conversation_id"],
                    role="system",
                    content=system_content,
                    runtime_message_id=runtime_message_id,
                    scope=handoff_scope,
                )
            await audit(c, tenant, actor, "handoff." + operation, hid)
            return row
