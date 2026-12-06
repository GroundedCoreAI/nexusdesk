"""Trusted directory binding for explicitly scoped Knowledge ACL decisions."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.platform_services.identity.directory import (
    DirectoryRepository,
    MembershipProof,
    ScopedDirectoryBinding,
)
from agent_platform.core_platform.platform_services.persistence.store import one
from agent_platform.extension_contracts import BusinessScope


class AclDirectory:
    def __init__(self, engine: AsyncEngine, activation: ScopedDirectoryBinding) -> None:
        self.scope = BusinessScope(
            tenant_id=activation.tenant,
            business_id=activation.business_id,
            workspace_id=activation.workspace_id,
        )
        self.binding = activation.binding()
        self.repository = DirectoryRepository(
            engine, max_age=timedelta(seconds=activation.max_age_seconds)
        )

    async def _source(self, connection: AsyncConnection) -> dict | None:
        # The sync writer locks the source first, then advances the tenant
        # revision. Keep this lock order when acquiring read protection.
        source = await one(
            connection,
            """SELECT observed_at, quarantined FROM directory_sources
               WHERE tenant_id=:tenant AND namespace=:namespace AND stream=:stream
               AND cursor IS NOT NULL FOR SHARE""",
            **self.binding.model_dump(),
        )
        if source is None or source["quarantined"]:
            return None
        age = self.repository.clock() - source["observed_at"]
        return source if timedelta(0) <= age <= self.repository.max_age else None

    async def proof(self, connection: AsyncConnection, user_id: UUID) -> MembershipProof | None:
        if await self._source(connection) is None:
            return None
        revision = await one(
            connection,
            "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:t FOR SHARE",
            t=self.scope.tenant_id,
        )
        if revision is None:
            return None
        proof = await self.repository.membership_in(connection, self.binding, user_id)
        return proof if proof.reason == "READY" and proof.revision == revision["revision"] else None

    async def subject_available(
        self,
        connection: AsyncConnection,
        subject_type: str,
        subject_id: UUID,
    ) -> bool:
        if await self._source(connection) is None:
            return False
        return (
            await one(
                connection,
                """SELECT 1 FROM directory_nodes WHERE tenant_id=:tenant AND namespace=:namespace
               AND id=:id AND kind=:kind AND active""",
                tenant=self.binding.tenant,
                namespace=self.binding.namespace,
                id=subject_id,
                kind=subject_type,
            )
            is not None
        )
