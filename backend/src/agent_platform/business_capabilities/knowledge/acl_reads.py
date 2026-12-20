"""Authorize Knowledge document reads and record the decision before disclosure."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.ledger import complete_decision_payload
from agent_platform.core_platform.authorization.role_subjects import member_role_ids
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resource_scope_clause,
)
from agent_platform.extension_contracts import BusinessScope

from .acl import (
    ORGANIZATION_SUBJECTS,
    AclAction,
    AclBinding,
    AclBindingKey,
    AclDecision,
    evaluate_acl,
)
from .acl_directory import AclDirectory
from .acl_repository import SCOPE, live_role, user_identifier

AclMode = Literal["off", "shadow", "enforce"]


@dataclass(frozen=True, slots=True)
class ReadPermit:
    scope: BusinessScope
    user_id: UUID
    role: str
    kb_id: UUID
    document_id: UUID
    revision: int
    expires_at: datetime | None
    directory_revision: int | None = None
    directory_subjects: frozenset[tuple[str, UUID]] | None = None
    role_ids: frozenset[UUID] = frozenset()


class AclReads:
    def __init__(
        self, engine: AsyncEngine, mode: AclMode, directory: AclDirectory | None = None
    ) -> None:
        self.engine, self.mode, self.directory = engine, mode, directory

    async def search_library_choices(self, principal: Principal) -> list[dict]:
        """Disclose library metadata only when the library itself is searchable."""
        scope = BusinessScope(
            tenant_id=principal.tenant,
            business_id=principal.business_id,
            workspace_id=principal.workspace_id,
        )
        if scope.business_id is None or scope.workspace_id is None:
            return []
        async with self.engine.begin() as connection:
            return await self.visible_libraries(
                connection, scope, user_identifier(principal), principal.can("knowledge.browse")
            )

    async def visible_libraries(
        self,
        connection: AsyncConnection,
        scope: BusinessScope,
        user_id: UUID | None,
        can_browse: bool,
    ) -> list[dict]:
        params = scope.model_dump()
        libraries = await many(
            connection,
            """SELECT k.id,k.name,e.kb_id IS NOT NULL AS protected
               FROM knowledge_bases k LEFT JOIN knowledge_acl_enrollments e
                 ON e.kb_id=k.id AND e.tenant_id=k.tenant_id AND e.business_id=k.business_id
                 AND e.workspace_id=k.workspace_id
               WHERE k.tenant_id=:tenant_id AND k.business_id=:business_id
                 AND k.workspace_id=:workspace_id AND k.enabled
               ORDER BY lower(k.name),k.id LIMIT 200""",
            **params,
        )
        visible = [
            {"id": row["id"], "name": row["name"]}
            for row in libraries
            if not row["protected"] and can_browse
        ]
        if (
            self.mode != "enforce"
            or self.directory is None
            or self.directory.scope != scope
            or user_id is None
            or not any(row["protected"] for row in libraries)
        ):
            return visible
        role = await live_role(connection, scope, user_id)
        if role is None:
            return visible
        state = await one(
            connection,
            f"""SELECT clock_timestamp() AS evaluated_at
                FROM knowledge_acl_revisions WHERE {SCOPE} FOR SHARE""",
            **params,
        )
        if state is None:
            return visible
        member_roles = await member_role_ids(connection, scope, user_id)
        for library in libraries:
            if not library["protected"]:
                continue
            kb_id = library["id"]
            rules = await self._bindings(
                connection, scope, kb_id, None, user_id, member_roles, "SEARCH"
            )
            proof = (
                await self.directory.proof(connection, user_id)
                if any(rule.key.subject_type in ORGANIZATION_SUBJECTS for rule in rules)
                else None
            )
            decision = evaluate_acl(
                rules,
                scope=scope,
                kb_id=kb_id,
                document_id=None,
                linked=True,
                user_id=user_id,
                role=role,
                action="SEARCH",
                now=state["evaluated_at"],
                business_roles=member_roles,
                organization_enabled=True,
                organization_subjects=proof.subjects if proof else None,
            )
            if decision.allowed:
                visible.append({"id": kb_id, "name": library["name"]})
        return sorted(visible, key=lambda row: (row["name"].casefold(), row["id"]))

    async def require_preview_result(
        self, principal: Principal, task_id: UUID, kb_id: UUID | None
    ) -> ReadPermit | None:
        scope_sql, params = resource_scope_clause()
        async with self.engine.connect() as connection:
            task = required(
                await one(
                    connection,
                    """SELECT resource_id FROM knowledge_tasks
                       WHERE id=:id AND tenant_id=:tenant AND kind='preview'"""
                    + scope_sql,
                    id=task_id,
                    tenant=principal.tenant,
                    **params,
                )
            )
        return await self.require_document(principal, task["resource_id"], kb_id)

    async def require_document(
        self,
        principal: Principal,
        document_id: UUID,
        kb_id: UUID | None = None,
        *,
        action: AclAction = "READ",
    ) -> ReadPermit | None:
        started = monotonic()
        user_id = user_identifier(principal)
        scope_sql, params = resource_scope_clause(alias="d")
        writing_decision = False
        permit = None
        proof = None
        try:
            async with self.engine.begin() as connection:
                doc = required(
                    await one(
                        connection,
                        """SELECT d.tenant_id, d.business_id, d.workspace_id,
                                  d.enabled, d.processing, d.current_version
                           FROM knowledge_documents d WHERE d.id=:doc AND d.tenant_id=:tenant"""
                        + scope_sql,
                        doc=document_id,
                        tenant=principal.tenant,
                        **params,
                    )
                )
                scope = BusinessScope(
                    tenant_id=doc["tenant_id"],
                    business_id=doc["business_id"],
                    workspace_id=doc["workspace_id"],
                )
                paths = await many(
                    connection,
                    """SELECT k.id, (k.enabled AND l.enabled) AS linked,
                              e.kb_id IS NOT NULL AS protected
                       FROM knowledge_links l
                       JOIN knowledge_bases k ON k.id=l.kb_id
                       LEFT JOIN knowledge_acl_enrollments e ON e.kb_id=k.id
                           AND e.tenant_id=k.tenant_id AND e.business_id=k.business_id
                           AND e.workspace_id=k.workspace_id
                       WHERE l.document_id=:doc AND k.tenant_id=:tenant_id
                         AND k.business_id=:business_id AND k.workspace_id=:workspace_id""",
                    doc=document_id,
                    **scope.model_dump(),
                )
                selected = next((path for path in paths if path["id"] == kb_id), None)
                if not any(path["protected"] for path in paths):
                    if not principal.can("knowledge.browse") or (
                        kb_id is not None and (not selected or not selected["linked"])
                    ):
                        raise DomainError("not_found", 404)
                    return None

                role = await live_role(connection, scope, user_id) if user_id else None
                state = await one(
                    connection,
                    f"""SELECT revision, clock_timestamp() AS evaluated_at
                        FROM knowledge_acl_revisions WHERE {SCOPE} FOR SHARE""",
                    **scope.model_dump(),
                )
                if not state or self.mode == "off":
                    decision = AclDecision(False, "ACL_ENFORCE_NOT_READY")
                elif (
                    principal.business_id != scope.business_id
                    or principal.workspace_id != scope.workspace_id
                ):
                    decision = AclDecision(False, "ACL_SCOPE_MISSING")
                elif user_id is None or role is None:
                    decision = AclDecision(False, "ACL_PRINCIPAL_UNSUPPORTED")
                elif (
                    selected is None
                    or not selected["protected"]
                    or not selected["linked"]
                    or not doc["enabled"]
                    or doc["processing"] == "deleted"
                ):
                    decision = AclDecision(False, "ACL_DENY")
                else:
                    selected_id = selected["id"]
                    member_roles = await member_role_ids(connection, scope, user_id)
                    rules = await self._bindings(
                        connection, scope, selected_id, document_id, user_id, member_roles, action
                    )
                    directory = (
                        self.directory if self.directory and scope == self.directory.scope else None
                    )
                    if directory and any(
                        rule.key.subject_type in ORGANIZATION_SUBJECTS for rule in rules
                    ):
                        proof = await directory.proof(connection, user_id)
                    decision = evaluate_acl(
                        rules,
                        scope=scope,
                        kb_id=selected_id,
                        document_id=document_id,
                        linked=True,
                        user_id=user_id,
                        role=role,
                        action=action,
                        business_roles=member_roles,
                        organization_enabled=directory is not None,
                        organization_subjects=proof.subjects if proof else None,
                        now=state["evaluated_at"],
                    )
                    if decision.allowed and self.mode == "enforce":
                        expiry = min(
                            (
                                rule.expires_at
                                for rule in rules
                                if rule.expires_at is not None and rule.id in decision.matched_ids
                            ),
                            default=None,
                        )
                        permit = ReadPermit(
                            scope,
                            user_id,
                            role,
                            selected_id,
                            document_id,
                            state["revision"],
                            expiry,
                            proof.revision if proof else None,
                            proof.subjects if proof else None,
                            member_roles,
                        )
                candidate = decision if self.mode == "shadow" else None
                if candidate is not None:
                    decision = AclDecision(False, "ACL_ENFORCE_NOT_READY", candidate.matched_ids)
                writing_decision = True
                correlation = uuid4()
                payload = {
                    **scope.model_dump(),
                    "principal_id": str(user_id) if user_id else None,
                    "principal_type": "USER" if user_id else None,
                    "assistant_id": None,
                    "assistant_version": None,
                    "conversation_id": None,
                    "run_id": None,
                    "resource_type": "DOCUMENT",
                    "resource": f"knowledge:document:{document_id}",
                    "resource_version": str(doc["current_version"]),
                    "library_id": str(kb_id) if selected else None,
                    "action": action,
                    "directory_revision": proof.revision if proof else None,
                    "decision": "allow" if decision.allowed else "deny",
                    "reason_code": decision.reason,
                    "matched_acl_ids": [str(identifier) for identifier in decision.matched_ids],
                    "matched_grant_ids": [],
                    "live_revision": state["revision"] if state else None,
                    "baseline_revision": None,
                    "policy_version": "knowledge-acl-2a-v1",
                    "mode": self.mode,
                    "correlation_id": str(correlation),
                    "latency_ms": (monotonic() - started) * 1000,
                    "cache_hit": False,
                }
                if candidate is not None:
                    payload.update(
                        baseline_decision="deny",
                        baseline_reason_code=decision.reason,
                        candidate_decision="allow" if candidate.allowed else "deny",
                        candidate_reason_code=candidate.reason,
                        comparison="UNEXPLAINED_NEW_ALLOW" if candidate.allowed else "MATCH",
                    )
                await execute(
                    connection,
                    """INSERT INTO authorization_decision_records (tenant_id,correlation_id,decision)
                       VALUES (:tenant,:correlation,CAST(:decision AS jsonb))""",
                    tenant=scope.tenant_id,
                    correlation=correlation,
                    decision=json.dumps(complete_decision_payload(payload)),
                )
        except SQLAlchemyError:
            reason = "LEDGER_WRITE_FAILED" if writing_decision else "ACL_DECISION_UNAVAILABLE"
            raise DomainError(reason, 503) from None
        if permit is None:
            raise DomainError("not_found", 404)
        return permit

    @asynccontextmanager
    async def disclosure(self, permit: ReadPermit | None) -> AsyncIterator[AsyncConnection]:
        """Hold the verified ACL revision while materializing the response."""
        async with self.disclosures((permit,) if permit is not None else ()) as connection:
            yield connection

    @asynccontextmanager
    async def disclosures(self, permits: tuple[ReadPermit, ...]) -> AsyncIterator[AsyncConnection]:
        async with self.engine.begin() as connection:
            await self.revalidate_disclosures(connection, permits)
            yield connection
            for permit in permits:
                await self._check_expiry(connection, permit.expires_at)
                await self._check_directory(connection, permit)

    async def revalidate_disclosures(
        self, connection: AsyncConnection, permits: tuple[ReadPermit, ...]
    ) -> None:
        for permit in permits:
            await self._check_disclosure(connection, permit)

    @staticmethod
    async def _check_expiry(connection: AsyncConnection, expiry: datetime | None) -> None:
        if expiry is not None:
            row = await one(
                connection,
                "SELECT clock_timestamp() < CAST(:expiry AS timestamptz) AS active",
                expiry=expiry,
            )
            if not row["active"]:
                raise DomainError("not_found", 404)

    async def _check_disclosure(self, connection: AsyncConnection, permit: ReadPermit) -> None:
        scope = permit.scope
        role = await live_role(connection, scope, permit.user_id)
        if (
            role != permit.role
            or await member_role_ids(connection, scope, permit.user_id) != permit.role_ids
        ):
            raise DomainError("not_found", 404)
        state = await one(
            connection,
            f"SELECT revision FROM knowledge_acl_revisions WHERE {SCOPE} FOR SHARE",
            **scope.model_dump(),
        )
        if state is None or state["revision"] != permit.revision:
            raise DomainError("not_found", 404)
        path = await one(
            connection,
            """SELECT 1 FROM knowledge_acl_enrollments e
               JOIN knowledge_bases k ON k.id=e.kb_id AND k.tenant_id=e.tenant_id
                 AND k.business_id=e.business_id AND k.workspace_id=e.workspace_id
               JOIN knowledge_links l ON l.kb_id=k.id
               JOIN knowledge_documents d ON d.id=l.document_id AND d.tenant_id=e.tenant_id
                 AND d.business_id=e.business_id AND d.workspace_id=e.workspace_id
               WHERE e.kb_id=:kb AND e.tenant_id=:tenant_id AND e.business_id=:business_id
                 AND e.workspace_id=:workspace_id AND d.id=:doc
                 AND k.enabled AND l.enabled AND d.enabled AND d.processing<>'deleted'
               FOR SHARE OF e,k,l,d""",
            kb=permit.kb_id,
            doc=permit.document_id,
            **scope.model_dump(),
        )
        if path is None:
            raise DomainError("not_found", 404)
        await self._check_directory(connection, permit)
        await self._check_expiry(connection, permit.expires_at)

    async def _check_directory(self, connection: AsyncConnection, permit: ReadPermit) -> None:
        if permit.directory_subjects is None:
            return
        if self.directory is None or self.directory.scope != permit.scope:
            raise DomainError("not_found", 404)
        proof = await self.directory.proof(connection, permit.user_id)
        if (
            proof is None
            or proof.revision != permit.directory_revision
            or proof.subjects != permit.directory_subjects
        ):
            raise DomainError("not_found", 404)

    @staticmethod
    async def _bindings(
        connection: AsyncConnection,
        scope: BusinessScope,
        kb_id: UUID,
        doc_id: UUID | None,
        user_id: UUID,
        role_ids: frozenset[UUID],
        action: AclAction,
    ) -> list[AclBinding]:
        rows = await many(
            connection,
            f"""SELECT id,target_kind,target_id,subject_type,subject_id,action,effect,expires_at
                FROM knowledge_acl_bindings WHERE {SCOPE} AND status='ACTIVE' AND action=:action
                  AND ((target_kind='KB' AND target_id=:kb)
                    OR (target_kind='DOCUMENT' AND target_id=:doc))
                  AND ((subject_type='USER' AND subject_id=:user_id)
                    OR (subject_type='ROLE' AND subject_id=ANY(CAST(:roles AS text[])))
                    OR subject_type IN ('ORGANIZATION', 'DEPARTMENT'))""",
            kb=kb_id,
            doc=doc_id,
            user_id=str(user_id),
            roles=[str(identifier) for identifier in role_ids],
            action=action,
            **scope.model_dump(),
        )
        return [
            AclBinding(
                id=row.pop("id"),
                expires_at=row.pop("expires_at"),
                scope=scope,
                key=AclBindingKey.model_validate(row),
            )
            for row in rows
        ]
