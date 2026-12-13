"""Protect restored Runs before replay reaches any model or Tool handler.

A Run whose scope is ACL-enrolled and whose Agent searches enrolled libraries is
served by the protected knowledge harness, which replays history through a live
per-document decision instead of trusting the stored transcript. Everything about
that harness is a precondition: when any one of them is missing, the Run is
refused with ``PROTECTED_KNOWLEDGE_RUNTIME_UNAVAILABLE`` rather than degraded to
the plain path, because the stored history may contain documents the requester
can no longer read.
"""

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.business_capabilities.knowledge.acl_directory import AclDirectory
from agent_platform.business_capabilities.knowledge.acl_reads import AclReads
from agent_platform.business_capabilities.knowledge.retrieval import Retrieval
from agent_platform.business_capabilities.knowledge.runtime_authorization import (
    PROVENANCE,
    ProtectedKnowledgeRun,
)
from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


class KnowledgeRunGuard:
    def __init__(
        self, engine: AsyncEngine, settings: Settings, retrieval: Retrieval | None = None
    ) -> None:
        self.engine, self.settings = engine, settings
        self.retrieval = retrieval

    async def __call__(self, row: Mapping, binding: RunBinding | None) -> Mapping:
        history = row.get("history") or []
        baseline = row
        if any(PROVENANCE in item for item in history):
            baseline = {**row, "history": [], "_skip_memory": True}
        activation = self.settings.knowledge_directory_scope
        if activation is None:
            return baseline
        directory = AclDirectory(self.engine, activation)
        scope = directory.scope.model_dump()
        if any(row.get(key) != value for key, value in scope.items()):
            return baseline
        agent = row["config"].get("agent") or {}
        settings = agent.get("config") or {}
        libraries = tuple(
            dict.fromkeys(UUID(str(item)) for item in settings.get("knowledge_base_ids", ()))
        )
        if not libraries:
            return baseline
        try:
            async with self.engine.begin() as connection:
                enrollment = await one(
                    connection,
                    """SELECT count(*) AS total FROM knowledge_acl_enrollments
                       WHERE tenant_id=:tenant_id AND business_id=:business_id
                           AND workspace_id=:workspace_id AND kb_id=ANY(CAST(:ids AS uuid[]))""",
                    ids=list(libraries),
                    **scope,
                )
                if not enrollment["total"]:
                    return baseline
                if binding is None:
                    raise DomainError("MEMBERSHIP_NOT_READY", 403)
                try:
                    user = UUID(binding.principal_id)
                except ValueError:
                    raise DomainError("MEMBERSHIP_NOT_READY", 403) from None
                if not self.settings.knowledge_runtime_enabled:
                    proof = await directory.proof(connection, user)
                    if proof is None or not proof.subjects:
                        raise DomainError("MEMBERSHIP_NOT_READY", 403)
                    if proof.revision != binding.authorization_revision:
                        raise DomainError("AUTHORIZATION_REVISION_CHANGED", 403)
                    raise DomainError("PROTECTED_KNOWLEDGE_RUNTIME_UNAVAILABLE", 403)
                state = await one(
                    connection,
                    "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:tenant",
                    tenant=binding.tenant_id,
                )
                if state is None or state["revision"] != binding.authorization_revision:
                    raise DomainError("AUTHORIZATION_REVISION_CHANGED", 403)
            readiness = self.settings.authorization_readiness_id
            execution = settings.get("engine") or {}
            if (
                self.retrieval is None
                or enrollment["total"] != len(libraries)
                or len(libraries) > 20
                or readiness is None
                or row["config"].get("application")
                or "query_skill_version" in row["config"]
                or row.get("customer_id") is not None
                or execution.get("engine_id", "react") != "react"
                or execution.get("protocol_id", "native") != "native"
                or execution.get("adapter_version", "v1") != "v1"
                or "knowledge_search" not in settings.get("tool_names", ())
            ):
                raise DomainError("PROTECTED_KNOWLEDGE_RUNTIME_UNAVAILABLE", 403)
            protected = ProtectedKnowledgeRun(
                binding,
                libraries,
                AclReads(self.engine, "enforce", directory),
                self.retrieval,
                readiness,
                self.settings.authorization_context_ttl_seconds,
            )
            return {
                **row,
                "history": await protected.prepare_history(history),
                "_skip_memory": True,
                "_knowledge_runtime": protected,
                "_protected_knowledge_search": protected.search,
            }
        except SQLAlchemyError:
            raise DomainError("ACL_DECISION_UNAVAILABLE", 503) from None
