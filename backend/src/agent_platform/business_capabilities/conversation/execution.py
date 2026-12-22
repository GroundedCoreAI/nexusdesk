from dataclasses import dataclass

from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.agent_runtime.lineage import RunOrigin
from agent_platform.core_platform.agent_runtime.repository import RunRepository
from agent_platform.core_platform.agent_runtime.schemas import RunRequest
from agent_platform.core_platform.authorization.bindings import RunIdentity
from agent_platform.core_platform.platform_services.persistence.store import audit
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope


class WorkspaceRunRequest(RunRequest):
    """Internal request for validated workspace messages including reference text."""

    message: str = Field(min_length=1, max_length=200_000)


@dataclass(frozen=True)
class RunSubmission:
    repository: RunRepository
    settings: Settings
    snapshot: dict

    async def submit(
        self,
        conn: AsyncConnection,
        conv: dict,
        snapshot: dict,
        message: str,
        actor: str,
        run_identity: RunIdentity | None,
        *,
        origin: RunOrigin | None = None,
    ) -> dict:
        tenant = conv["tenant_id"]
        internal = origin is not None and origin.invocation in {
            "delegation",
            "team_member",
            "team_summary",
        }
        request_type = (
            WorkspaceRunRequest if internal or conv.get("channel") == "workspace" else RunRequest
        )
        row = await self.repository.submit(
            tenant,
            request_type(conversation_id=conv["external_id"], message=message),
            snapshot,
            self.settings.queue_capacity,
            self.settings.tenant_capacity,
            self.settings.queue_timeout_seconds,
            scope=BusinessScope(
                tenant_id=conv["tenant_id"],
                business_id=conv["business_id"],
                workspace_id=conv["workspace_id"],
            ),
            connection=conn,
            identity=run_identity,
            origin=origin,
        )
        await audit(conn, tenant, actor, "run.submitted", row["id"])
        return row
