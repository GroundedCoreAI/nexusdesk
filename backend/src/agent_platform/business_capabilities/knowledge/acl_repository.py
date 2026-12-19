"""Scoped, transactional administration of Knowledge ACL bindings."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.role_subjects import canonical_role_id
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.extension_contracts import BusinessScope

from .acl import ORGANIZATION_SUBJECTS, AclBindingKey
from .acl_directory import AclDirectory

SCOPE = "tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id"
KEY = """target_kind=:target_kind AND target_id=:target_id AND action=:action
    AND subject_type=:subject_type AND subject_id=:subject_id AND effect=:effect"""


def user_identifier(principal: Principal) -> UUID | None:
    if principal.auth_source not in {"local", "sso"} or principal.user_id is None:
        return None
    try:
        return UUID(principal.user_id)
    except ValueError:
        return None


async def live_role(connection: AsyncConnection, scope: BusinessScope, user_id: UUID) -> str | None:
    row = await one(
        connection,
        """SELECT projected_role(id,:business_id,:workspace_id) AS role
           FROM enterprise_users WHERE tenant_id=:tenant_id AND id=:id AND enabled FOR SHARE""",
        **scope.model_dump(),
        id=user_id,
    )
    return row["role"] if row else None


class AclRepository:
    def __init__(self, engine: AsyncEngine, directory: AclDirectory | None = None) -> None:
        self.engine = engine
        self.directory = directory

    @staticmethod
    def _scope(actor: Principal) -> BusinessScope:
        return BusinessScope(
            tenant_id=actor.tenant, business_id=actor.business_id, workspace_id=actor.workspace_id
        )

    @staticmethod
    async def _lock_revision(connection: AsyncConnection, scope: BusinessScope) -> int:
        params = scope.model_dump()
        await execute(
            connection,
            """INSERT INTO knowledge_acl_revisions (tenant_id,business_id,workspace_id)
               VALUES (:tenant_id,:business_id,:workspace_id) ON CONFLICT DO NOTHING""",
            **params,
        )
        row = await one(
            connection,
            f"SELECT revision FROM knowledge_acl_revisions WHERE {SCOPE} FOR UPDATE",
            **params,
        )
        return row["revision"]

    @staticmethod
    async def _advance(connection: AsyncConnection, scope: BusinessScope) -> int:
        row = await one(
            connection,
            f"""UPDATE knowledge_acl_revisions SET revision=revision+1 WHERE {SCOPE}
                RETURNING revision""",
            **scope.model_dump(),
        )
        if await one(
            connection,
            f"""SELECT 1 FROM knowledge_acl_bindings WHERE {SCOPE}
                AND subject_type IN ('ORGANIZATION','DEPARTMENT') LIMIT 1""",
            **scope.model_dump(),
        ):
            await execute(
                connection,
                """INSERT INTO tenant_authorization_revisions (tenant_id, revision)
                   VALUES (:tenant, 1) ON CONFLICT (tenant_id) DO UPDATE
                   SET revision=tenant_authorization_revisions.revision+1""",
                tenant=scope.tenant_id,
            )
        return row["revision"]

    @staticmethod
    async def _require_admin(
        connection: AsyncConnection, scope: BusinessScope, actor: Principal
    ) -> UUID:
        if scope.business_id is None or scope.workspace_id is None:
            raise DomainError("ACL_SCOPE_MISSING", 403)
        actor_id = user_identifier(actor)
        if actor_id is None or await live_role(connection, scope, actor_id) != "admin":
            raise DomainError("ADMIN_REQUIRED", 403)
        return actor_id

    @staticmethod
    async def _audit(
        connection: AsyncConnection,
        scope: BusinessScope,
        actor: Principal,
        action: str,
        resource: UUID,
        operation: UUID,
        outcome: str,
        revision: int | None,
        binding_id: UUID | None,
    ) -> None:
        token = bind_scope(scope)
        try:
            actor_id = user_identifier(actor)
            await audit(
                connection,
                scope.tenant_id,
                f"enterprise:{actor_id}" if actor_id else "unbound",
                action,
                resource,
                correlation_id=operation,
                outcome=outcome,
                acl_revision=revision,
                binding_id=binding_id,
                requested_business_id=scope.business_id,
                requested_workspace_id=scope.workspace_id,
            )
        finally:
            reset_scope(token)

    @staticmethod
    async def _canonical_key(
        connection: AsyncConnection, scope: BusinessScope, key: AclBindingKey
    ) -> AclBindingKey:
        if key.subject_type not in ("ROLE", "BUSINESS_ROLE"):
            return key
        identifier = await canonical_role_id(connection, scope, key.subject_id)
        if not identifier:
            raise DomainError("INVALID_ACL_SUBJECT", 400)
        return key.model_copy(update={"subject_type": "ROLE", "subject_id": identifier})

    async def _validate_key(
        self, connection: AsyncConnection, scope: BusinessScope, key: AclBindingKey
    ) -> None:
        if key.subject_type == "USER" and not await live_role(
            connection, scope, UUID(key.subject_id)
        ):
            raise DomainError("ACL_SUBJECT_INVALID", 400)
        await self._canonical_key(connection, scope, key)
        if key.subject_type in ORGANIZATION_SUBJECTS:
            if self.directory is None or self.directory.scope != scope:
                raise DomainError("SUBJECT_TYPE_UNSUPPORTED", 422)
            if not await self.directory.subject_available(
                connection, key.subject_type, UUID(key.subject_id)
            ):
                raise DomainError("MEMBERSHIP_NOT_READY", 409)
        table = "knowledge_bases" if key.target_kind == "KB" else "knowledge_documents"
        target = await one(
            connection,
            f"SELECT id FROM {table} WHERE {SCOPE} AND id=:id AND enabled FOR SHARE",
            id=key.target_id,
            **scope.model_dump(),
        )
        if target is None:
            raise DomainError("ACL_TARGET_UNAVAILABLE", 404)

    async def create(
        self,
        actor: Principal,
        key: AclBindingKey,
        operation: UUID,
        expires_at: datetime | None = None,
    ) -> UUID:
        scope = self._scope(actor)
        binding_id, error, revision = None, None, None
        async with self.engine.begin() as connection:
            try:
                actor_id = await self._require_admin(connection, scope, actor)
                # A savepoint rolls back any state changes on a domain rejection,
                # while the outer transaction still commits the rejection audit.
                async with connection.begin_nested():
                    revision = await self._lock_revision(connection, scope)
                    binding_id, changed = await self._create_binding(
                        connection, scope, actor_id, key, operation, expires_at
                    )
                    if changed:
                        revision = await self._advance(connection, scope)
            except DomainError as exc:
                error = exc
                revision = None
            await self._audit(
                connection,
                scope,
                actor,
                "knowledge.acl.create",
                key.target_id,
                operation,
                error.code if error else "accepted",
                revision,
                binding_id,
            )
        if error:
            raise error
        assert binding_id is not None
        return binding_id

    async def _create_binding(
        self,
        connection: AsyncConnection,
        scope: BusinessScope,
        actor_id: UUID,
        key: AclBindingKey,
        operation: UUID,
        expires_at: datetime | None,
    ) -> tuple[UUID, bool]:
        key = await self._canonical_key(connection, scope, key)
        params = {
            **scope.model_dump(),
            **key.model_dump(),
            "actor_id": actor_id,
            "operation_id": operation,
            "expiry": expires_at,
        }
        retry = await one(
            connection,
            f"""SELECT b.*,
                    o.requested_expiry IS NOT DISTINCT FROM CAST(:expiry AS timestamptz) AS same_expiry
                FROM (SELECT * FROM knowledge_acl_create_operations WHERE {SCOPE}
                    AND actor_id=:actor_id AND operation_id=:operation_id) o
                JOIN knowledge_acl_bindings b ON b.id=o.binding_id""",
            **params,
        )
        if retry:
            if not retry["same_expiry"] or any(
                retry[field] != value for field, value in key.model_dump().items()
            ):
                raise DomainError("ACL_IDEMPOTENCY_CONFLICT", 409)
            return retry["id"], False
        await self._validate_key(connection, scope, key)
        if (
            expires_at is not None
            and not (
                await one(
                    connection,
                    "SELECT CAST(:expiry AS timestamptz) > clock_timestamp() AS valid",
                    expiry=expires_at,
                )
            )["valid"]
        ):
            raise DomainError("ACL_EXPIRY_INVALID", 422)
        await execute(
            connection,
            f"""UPDATE knowledge_acl_bindings SET status='EXPIRED', updated_at=now(),
                updated_by=:actor_id WHERE {SCOPE} AND {KEY} AND status='ACTIVE'
                AND expires_at<=clock_timestamp()""",
            **params,
        )
        existing = await one(
            connection,
            f"""SELECT id,expires_at IS NOT DISTINCT FROM CAST(:expiry AS timestamptz) AS same_expiry
                FROM knowledge_acl_bindings WHERE {SCOPE} AND {KEY} AND status='ACTIVE'""",
            **params,
        )
        if existing and not existing["same_expiry"]:
            raise DomainError("ACL_BINDING_CONFLICT", 409)
        binding_id = existing["id"] if existing else uuid4()
        if existing is None:
            await execute(
                connection,
                """INSERT INTO knowledge_acl_bindings (
                    id,tenant_id,business_id,workspace_id,target_kind,target_id,subject_type,
                    subject_id,action,effect,expires_at,created_by,updated_by
                ) VALUES (
                    :binding_id,:tenant_id,:business_id,:workspace_id,:target_kind,:target_id,
                    :subject_type,:subject_id,:action,:effect,:expiry,:actor_id,:actor_id
                )""",
                binding_id=binding_id,
                **params,
            )
        await execute(
            connection,
            """INSERT INTO knowledge_acl_create_operations (
                tenant_id,business_id,workspace_id,actor_id,operation_id,binding_id,requested_expiry
            ) VALUES (:tenant_id,:business_id,:workspace_id,:actor_id,:operation_id,:binding_id,:expiry)""",
            binding_id=binding_id,
            **params,
        )
        return binding_id, existing is None

    @staticmethod
    async def revoke_binding(
        connection: AsyncConnection,
        scope: BusinessScope,
        actor_id: UUID,
        binding_id: UUID,
    ) -> bool:
        params = {**scope.model_dump(), "id": binding_id, "actor_id": actor_id}
        row = await one(
            connection,
            f"SELECT status FROM knowledge_acl_bindings WHERE {SCOPE} AND id=:id",
            **params,
        )
        if row is None:
            raise DomainError("ACL_BINDING_UNAVAILABLE", 404)
        if row["status"] != "ACTIVE":
            return False
        await execute(
            connection,
            f"""UPDATE knowledge_acl_bindings SET status='REVOKED',
                updated_by=:actor_id,updated_at=now(),revoked_at=now()
                WHERE {SCOPE} AND id=:id""",
            **params,
        )
        return True

    async def revoke(self, actor: Principal, binding_id: UUID) -> None:
        scope = self._scope(actor)
        error, revision = None, None
        async with self.engine.begin() as connection:
            try:
                actor_id = await self._require_admin(connection, scope, actor)
                async with connection.begin_nested():
                    revision = await self._lock_revision(connection, scope)
                    if await self.revoke_binding(connection, scope, actor_id, binding_id):
                        revision = await self._advance(connection, scope)
            except DomainError as exc:
                error = exc
                revision = None
            await self._audit(
                connection,
                scope,
                actor,
                "knowledge.acl.revoke",
                binding_id,
                uuid4(),
                error.code if error else "accepted",
                revision,
                binding_id,
            )
        if error:
            raise error
