"""Protect restored Runs before replay reaches any model or Tool handler."""

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.business_capabilities.knowledge.acl_directory import AclDirectory
from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


class KnowledgeRunGuard:
    def __init__(self, engine: AsyncEngine, settings: Settings) -> None:
        self.engine, self.settings = engine, settings

    async def __call__(self, row: Mapping, binding: RunBinding | None) -> None:
        activation = self.settings.knowledge_directory_scope
        if activation is None:
            return
        directory = AclDirectory(self.engine, activation)
        scope = directory.scope.model_dump()
        if any(row.get(key) != value for key, value in scope.items()):
            return
        agent = row["config"].get("agent") or {}
        settings = agent.get("config") or {}
        libraries = [UUID(str(item)) for item in settings.get("knowledge_base_ids", ())]
        if not libraries:
            return
        try:
            async with self.engine.begin() as connection:
                enrollment = await one(
                    connection,
                    """SELECT 1 FROM knowledge_acl_enrollments
                       WHERE tenant_id=:tenant_id AND business_id=:business_id
                           AND workspace_id=:workspace_id AND kb_id=ANY(CAST(:ids AS uuid[]))
                       LIMIT 1""",
                    ids=libraries,
                    **scope,
                )
                if enrollment is None:
                    return
                if self.settings.knowledge_acl_mode != "enforce" or binding is None:
                    raise DomainError("MEMBERSHIP_NOT_READY", 403)
                try:
                    user = UUID(binding.principal_id)
                except ValueError:
                    raise DomainError("MEMBERSHIP_NOT_READY", 403) from None
                proof = await directory.proof(connection, user)
                if proof is None or not proof.subjects:
                    raise DomainError("MEMBERSHIP_NOT_READY", 403)
                if proof.revision != binding.authorization_revision:
                    raise DomainError("AUTHORIZATION_REVISION_CHANGED", 403)
                # Runtime history lacks durable protected-content provenance.
                # Refuse the protected run before model or Tool dispatch.
                raise DomainError("PROTECTED_KNOWLEDGE_RUNTIME_UNAVAILABLE", 403)
        except SQLAlchemyError:
            raise DomainError("ACL_DECISION_UNAVAILABLE", 503) from None
