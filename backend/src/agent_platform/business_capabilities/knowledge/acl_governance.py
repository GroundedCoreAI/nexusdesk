"""Knowledge-owned transaction adapter for scoped governance batches."""

from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.bulk_governance import RevokeOperation
from agent_platform.core_platform.authorization.role_subjects import affects_actor
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.extension_contracts import BusinessScope

from .acl import ORGANIZATION_SUBJECTS, AclBindingKey
from .acl_repository import SCOPE, AclRepository


class CreateKnowledgeOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["create"]
    binding: AclBindingKey
    expires_at: AwareDatetime | None = None


KnowledgeOperation = Annotated[
    CreateKnowledgeOperation | RevokeOperation, Field(discriminator="operation")
]


class KnowledgeBatchStore:
    name: Literal["knowledge"] = "knowledge"
    locks_before_validation = True

    def __init__(self, repository: AclRepository) -> None:
        self.repository = repository

    async def validate(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        operation: KnowledgeOperation,
        user: UUID,
        role: str,
    ) -> None:
        if isinstance(operation, CreateKnowledgeOperation):
            await self.repository._validate_key(conn, scope, operation.binding)
            if (
                operation.expires_at is not None
                and not (
                    await one(
                        conn,
                        "SELECT CAST(:expiry AS timestamptz)>clock_timestamp() AS valid",
                        expiry=operation.expires_at,
                    )
                )["valid"]
            ):
                raise DomainError("ACL_EXPIRY_INVALID", 422)
            binding = operation.binding.model_dump()
            expands = binding["effect"] == "ALLOW"
        else:
            binding = await one(
                conn,
                f"SELECT subject_type,subject_id,effect FROM knowledge_acl_bindings WHERE {SCOPE} AND id=:id",
                **scope.model_dump(),
                id=operation.id,
            )
            if binding is None:
                raise DomainError("ACL_BINDING_UNAVAILABLE", 404)
            expands = binding["effect"] == "DENY"
        if role != "admin" and (
            binding["subject_type"] in ORGANIZATION_SUBJECTS
            or (expands and await affects_actor(conn, scope, user, binding))
        ):
            raise DomainError("BATCH_NOT_AVAILABLE", 404)

    async def read_revision(self, conn: AsyncConnection, scope: BusinessScope) -> int:
        row = await one(
            conn,
            f"SELECT revision FROM knowledge_acl_revisions WHERE {SCOPE}",
            **scope.model_dump(),
        )
        return row["revision"] if row else 0

    async def lock_revision(self, conn: AsyncConnection, scope: BusinessScope) -> int:
        return await self.repository._lock_revision(conn, scope)

    async def advance_revision(self, conn: AsyncConnection, scope: BusinessScope) -> None:
        await self.repository._advance(conn, scope)

    async def mutate(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        actor: UUID,
        operation: KnowledgeOperation,
        version: int,
    ) -> tuple[UUID, bool]:
        if isinstance(operation, CreateKnowledgeOperation):
            return await self.repository._create_binding(
                conn, scope, actor, operation.binding, uuid4(), operation.expires_at
            )
        changed = await self.repository.revoke_binding(conn, scope, actor, operation.id)
        return operation.id, changed
