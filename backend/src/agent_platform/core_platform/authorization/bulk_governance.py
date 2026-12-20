"""Atomic preview and commit coordination for one scope and one owning store."""

import hashlib
import json
from datetime import datetime
from typing import Annotated, Generic, Literal, Protocol, TypeVar
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.governance import audit_operation, require_operator
from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
from agent_platform.core_platform.authorization.role_subjects import affects_actor
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.extension_contracts import BusinessScope

_UNAVAILABLE = "BATCH_NOT_AVAILABLE"
_SCOPE = """
    tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
    AND user_id=:user AND store=:store
"""


class RevokeOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["revoke"]
    id: UUID


class CreateGrantOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["create"]
    grant: GrantInput


GrantOperation = Annotated[CreateGrantOperation | RevokeOperation, Field(discriminator="operation")]
Operation = TypeVar("Operation")
OperationIn_contra = TypeVar("OperationIn_contra", contravariant=True)


class BatchInput(BaseModel, Generic[Operation]):
    model_config = ConfigDict(extra="forbid")

    operations: list[Operation] = Field(min_length=1, max_length=50)


class BatchPreview(BaseModel):
    id: UUID
    revision: int
    creates: int
    revokes: int
    expires_at: datetime


class BatchResult(BaseModel):
    ids: list[UUID]
    changed: list[bool]
    revision: int


class BatchStore(Protocol[OperationIn_contra]):
    name: Literal["grants", "knowledge"]
    locks_before_validation: bool

    async def validate(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        operation: OperationIn_contra,
        user: UUID,
        role: str,
    ) -> None: ...

    async def read_revision(self, conn: AsyncConnection, scope: BusinessScope) -> int: ...

    async def lock_revision(self, conn: AsyncConnection, scope: BusinessScope) -> int: ...

    async def advance_revision(self, conn: AsyncConnection, scope: BusinessScope) -> None: ...

    async def mutate(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        actor: UUID,
        operation: OperationIn_contra,
        version: int,
    ) -> tuple[UUID, bool]: ...


def batch_digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class BulkGovernance(Generic[Operation]):
    def __init__(self, engine: AsyncEngine, store: BatchStore[Operation]) -> None:
        self.engine = engine
        self.store = store

    async def preview(
        self,
        scope: BusinessScope,
        actor: Principal | None,
        batch: BatchInput[Operation],
        *,
        commit_eligible: bool = True,
    ) -> BatchPreview:
        serialized = batch.model_dump(mode="json")
        batch_id = uuid4()
        try:
            async with self.engine.begin() as conn:
                user = await require_operator(conn, scope, actor, "batch.preview", _UNAVAILABLE)
                await self._validate_batch(conn, scope, user, batch)
                revision = await self.store.read_revision(conn, scope)
                row = await one(
                    conn,
                    """INSERT INTO authorization_bulk_previews
                        (id,tenant_id,business_id,workspace_id,user_id,store,digest,revision,commit_eligible,expires_at)
                        VALUES (:id,:tenant_id,:business_id,:workspace_id,:user,:store,:digest,:revision,:eligible,
                            clock_timestamp()+interval '10 minutes') RETURNING expires_at""",
                    **scope.model_dump(),
                    user=user,
                    id=batch_id,
                    store=self.store.name,
                    digest=batch_digest(serialized),
                    revision=revision,
                    eligible=commit_eligible,
                )
                await audit_operation(
                    conn, scope, user, "authorization.bulk.preview", batch_id, "accepted"
                )
        except SQLAlchemyError:
            raise DomainError("BATCH_STORE_UNAVAILABLE", 503) from None
        creates = sum(operation["operation"] == "create" for operation in serialized["operations"])
        return BatchPreview(
            id=batch_id,
            revision=revision,
            creates=creates,
            revokes=len(batch.operations) - creates,
            expires_at=row["expires_at"],
        )

    async def commit(
        self,
        scope: BusinessScope,
        actor: Principal | None,
        batch: BatchInput[Operation],
        preview_id: UUID,
        replay_key: UUID,
    ) -> BatchResult:
        digest = batch_digest(batch.model_dump(mode="json"))
        error: DomainError | None = None
        try:
            async with self.engine.begin() as conn:
                user = await require_operator(conn, scope, actor, "batch.commit", _UNAVAILABLE)
                args = dict(
                    scope.model_dump(),
                    user=user,
                    store=self.store.name,
                    preview=preview_id,
                    replay=replay_key,
                    digest=digest,
                )
                try:
                    async with conn.begin_nested():
                        result = await self._commit(conn, scope, user, batch, args)
                except DomainError as exc:
                    result = None
                    error = exc
                except SQLAlchemyError:
                    result = None
                    error = DomainError("BATCH_COMMIT_FAILED", 409)
                if result is None:
                    await audit_operation(
                        conn,
                        scope,
                        user,
                        "authorization.bulk.commit",
                        uuid4(),
                        "stale" if error.code == "BATCH_PREVIEW_STALE" else "failed",
                    )
        except SQLAlchemyError:
            raise DomainError("BATCH_STORE_UNAVAILABLE", 503) from None
        if error:
            raise error
        assert result is not None
        return result

    async def _commit(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        user: UUID,
        batch: BatchInput[Operation],
        args: dict,
    ) -> BatchResult:
        replay = await self._replay(conn, args)
        if replay is not None:
            return replay
        # Check linkage before evaluating client-supplied resources. The second
        # read under the shared store revision lock closes the race with commit.
        preview = await self._preview_row(conn, args)
        if preview is None:
            # Another transaction may have consumed the preview since the first
            # replay check. Its commit outcome becomes visible in this read.
            replay = await self._replay(conn, args)
            if replay is not None:
                return replay
            raise DomainError("BATCH_PREVIEW_STALE", 409)
        if not self.store.locks_before_validation:
            await self._validate_batch(conn, scope, user, batch)
        version = await self.store.lock_revision(conn, scope)
        replay = await self._replay(conn, args)
        if replay is not None:
            return replay
        preview = await self._preview_row(conn, args)
        if preview is None or preview["revision"] != version:
            raise DomainError("BATCH_PREVIEW_STALE", 409)

        if self.store.locks_before_validation:
            await self._validate_batch(conn, scope, user, batch)
        changes = [
            await self.store.mutate(conn, scope, user, operation, version + 1)
            for operation in batch.operations
        ]
        if any(changed for _, changed in changes):
            await self.store.advance_revision(conn, scope)
            version += 1
        result = BatchResult(
            ids=[identifier for identifier, _ in changes],
            changed=[changed for _, changed in changes],
            revision=version,
        )
        await execute(
            conn,
            "UPDATE authorization_bulk_previews SET consumed_at=now() WHERE id=:preview",
            **args,
        )
        await execute(
            conn,
            """INSERT INTO authorization_bulk_replays
                (tenant_id,business_id,workspace_id,user_id,store,replay_key,preview_id,digest,result,expires_at)
                VALUES (:tenant_id,:business_id,:workspace_id,:user,:store,:replay,:preview,:digest,
                    CAST(:result AS jsonb),clock_timestamp()+interval '24 hours')
                ON CONFLICT (tenant_id,business_id,workspace_id,user_id,store,replay_key) DO UPDATE
                SET preview_id=EXCLUDED.preview_id, digest=EXCLUDED.digest,
                    result=EXCLUDED.result, expires_at=EXCLUDED.expires_at
                WHERE authorization_bulk_replays.expires_at<=clock_timestamp()""",
            **args,
            result=result.model_dump_json(),
        )
        await audit_operation(conn, scope, user, "authorization.bulk.commit", uuid4(), "accepted")
        return result

    async def _validate_batch(
        self, conn: AsyncConnection, scope: BusinessScope, user: UUID, batch: BatchInput[Operation]
    ) -> None:
        actor = await one(
            conn,
            "SELECT projected_role(id,:business_id,:workspace_id) AS role FROM enterprise_users WHERE id=:user AND tenant_id=:tenant_id AND enabled",
            user=user,
            **scope.model_dump(),
        )
        for operation in batch.operations:
            await self.store.validate(conn, scope, operation, user, actor["role"])

    @staticmethod
    async def _preview_row(conn: AsyncConnection, args: dict) -> dict | None:
        return await one(
            conn,
            f"""SELECT revision FROM authorization_bulk_previews WHERE {_SCOPE}
                AND id=:preview AND digest=:digest AND consumed_at IS NULL AND commit_eligible
                AND expires_at>clock_timestamp()""",
            **args,
        )

    @staticmethod
    async def _replay(conn: AsyncConnection, args: dict) -> BatchResult | None:
        row = await one(
            conn,
            f"""SELECT preview_id,digest,result FROM authorization_bulk_replays WHERE {_SCOPE}
                AND replay_key=:replay AND expires_at>clock_timestamp()""",
            **args,
        )
        if row is None:
            return None
        if row["preview_id"] != args["preview"] or row["digest"] != args["digest"]:
            raise DomainError("BATCH_IDEMPOTENCY_CONFLICT", 409)
        return BatchResult.model_validate(row["result"])


class GrantBatchStore:
    name: Literal["grants"] = "grants"
    locks_before_validation = False

    def __init__(self, repository: GrantRepository) -> None:
        self.repository = repository

    async def validate(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        operation: GrantOperation,
        user: UUID,
        role: str,
    ) -> None:
        if isinstance(operation, CreateGrantOperation):
            if operation.grant.resource_type == "MENU" and role != "admin":
                raise DomainError("BATCH_NOT_AVAILABLE", 404)
            grant = operation.grant.model_dump()
            expands = grant["effect"] == "ALLOW"
        else:
            grant = await self._get_grant(conn, scope, operation.id)
            if grant is None:
                raise DomainError("GRANT_NOT_FOUND", 404)
            if grant["resource_type"] == "MENU" and role != "admin":
                raise DomainError("BATCH_NOT_AVAILABLE", 404)
            expands = grant["effect"] == "DENY"
        if role != "admin" and expands and await affects_actor(conn, scope, user, grant):
            raise DomainError("BATCH_NOT_AVAILABLE", 404)
        # Reject self-escalation before a conflict could reveal an existing grant.
        if isinstance(operation, CreateGrantOperation):
            await self.repository.validate_batch_create(conn, scope, operation.grant)

    async def read_revision(self, conn: AsyncConnection, scope: BusinessScope) -> int:
        row = await one(
            conn,
            "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:tenant",
            tenant=scope.tenant_id,
        )
        return row["revision"] if row else 0

    async def lock_revision(self, conn: AsyncConnection, scope: BusinessScope) -> int:
        return await self.repository.lock_revision(conn, scope)

    async def advance_revision(self, conn: AsyncConnection, scope: BusinessScope) -> None:
        await self.repository.advance_revision(conn, scope)

    async def mutate(
        self,
        conn: AsyncConnection,
        scope: BusinessScope,
        actor: UUID,
        operation: GrantOperation,
        version: int,
    ) -> tuple[UUID, bool]:
        if isinstance(operation, CreateGrantOperation):
            return await self.repository._insert(
                conn,
                scope,
                str(actor),
                await self.repository.validate_grant(conn, scope, operation.grant),
                batch_version=version,
            )
        row = await one(
            conn,
            """UPDATE resource_grants SET status='REVOKED', revoked_at=now(), updated_at=now(),
                revoked_by=:actor, updated_by=:actor, policy_version=:revision
                WHERE tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
                    AND id=:id AND status='ACTIVE' RETURNING id""",
            **scope.model_dump(),
            id=operation.id,
            actor=str(actor),
            revision=version,
        )
        return operation.id, row is not None

    @staticmethod
    async def _get_grant(
        conn: AsyncConnection, scope: BusinessScope, grant_id: UUID
    ) -> dict | None:
        return await one(
            conn,
            """SELECT subject_type, subject_id, effect, resource_type FROM resource_grants WHERE tenant_id=:tenant_id
                AND business_id=:business_id AND workspace_id=:workspace_id AND id=:id""",
            **scope.model_dump(),
            id=grant_id,
        )
