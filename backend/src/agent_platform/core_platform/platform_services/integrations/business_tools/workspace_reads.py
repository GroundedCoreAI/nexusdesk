"""Run-scoped admission for published, read-only workspace connectors."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from agent_platform.core_platform.authorization.assistant import run_allowed
from agent_platform.core_platform.authorization.bindings import restore_binding
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.authorization.repository import connector_allowed
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.core_platform.tool_gateway.registry import PUBLISHED_DATABASE_TOOLS
from agent_platform.core_platform.tool_gateway.service import HttpTool


class WorkspaceRead:
    def __init__(self, row, bindings):
        self.row, self.bindings = row, bindings
        self.ledger = DecisionLedger(bindings.engine, "enforce")
        run = row.get("config") or {}
        agent = run.get("agent") or {}
        config = agent.get("config") or {}
        self.entries = {}
        if (
            config.get("resource_mode") != "global"
            or run.get("application")
            or "query_skill_version" in run
            or (run.get("lineage") or {}).get("entry_point")
            not in {"workspace_employee", "console", "workspace_assistant"}
            and not run.get("assistant_profile")
        ):
            return
        for item in agent.get("tools", []):
            spec = item["spec"]
            if (
                item.get("source") == "database"
                and spec.get("method", "GET") == "GET"
                and spec["name"] in config["tool_names"]
            ):
                self.entries[spec["name"]] = item

    def includes(self, name: str) -> bool:
        return name in self.entries

    async def authorize(self, context, spec):
        binding = restore_binding(self.row)
        entry = self.entries[spec.name]
        ttl = self.bindings.settings.authorization_context_ttl_seconds
        if (
            binding.principal_id != self.row.get("conversation_authorization_owner_id")
            or context.run_id != binding.run_id
            or context.actor_id != binding.principal_id
            or context.tenant_id != binding.tenant_id
            or context.business_id != binding.business_id
            or context.workspace_id != binding.workspace_id
            or binding.authorized_at is None
            or (
                ttl is not None
                and datetime.now(UTC) >= binding.authorized_at + timedelta(seconds=ttl)
            )
        ):
            raise DomainError("RUN_SCOPE_CONFLICT", 403)
        async with self.bindings.engine.begin() as conn:
            found = await one(
                conn,
                "SELECT v.spec "
                + PUBLISHED_DATABASE_TOOLS
                + """
                AND t.tenant_id=:tenant AND t.id=:tid AND t.name=:name AND t.published_version=:version
                AND (g.id IS NULL OR g.tenant_id=:tenant)
                AND EXISTS (SELECT 1 FROM runtime_runs r JOIN enterprise_users u
                  ON u.tenant_id=r.tenant_id AND u.id::text=r.authorization_owner_id
                  LEFT JOIN tenant_authorization_revisions ar ON ar.tenant_id=r.tenant_id
                  WHERE r.id=:rid AND r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
                  AND r.owner=:owner AND r.lease_epoch=:epoch AND r.lease_until>now()
                  AND r.status='running' AND NOT r.cancel_requested AND u.enabled
                  AND r.authorization_owner_id=:principal AND coalesce(ar.revision,0)=:revision
                  AND r.config #>> '{agent,config,resource_mode}'='global'
                  AND EXISTS (SELECT 1 FROM jsonb_array_elements(r.config #> '{agent,tools}') AS pin
                    WHERE pin->>'id'=t.id::text AND pin->>'version'=t.published_version::text
                      AND pin->'spec'=v.spec))""",
                tenant=binding.tenant_id,
                business=binding.business_id,
                workspace=binding.workspace_id,
                tid=UUID(str(entry["id"])),
                name=spec.name,
                version=entry["version"],
                rid=binding.run_id,
                owner=self.row.get("owner"),
                epoch=self.row.get("lease_epoch"),
                principal=binding.principal_id,
                revision=binding.authorization_revision,
            )
            ok = bool(
                found
                and await run_allowed(conn, binding, self.row)
                and await connector_allowed(conn, binding, UUID(str(entry["id"])), entry["version"])
                and found["spec"] == entry["spec"]
                and HttpTool.model_validate(found["spec"]) == spec
            )
            await self.ledger.record(
                principal_id=binding.principal_id,
                tenant_id=binding.tenant_id,
                business_id=binding.business_id,
                workspace_id=binding.workspace_id,
                resource=f"connector:{entry['id']}",
                correlation_id=uuid4(),
                reason_code="AUTHORIZED" if ok else "RESOURCE_UNAVAILABLE",
                allowed=ok,
                policy_version="workspace-read-v1",
                connection=conn,
            )
        if not ok:
            raise DomainError("RESOURCE_UNAVAILABLE", 403)
