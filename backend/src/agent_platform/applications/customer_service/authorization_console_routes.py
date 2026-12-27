"""Workspace authorization management for authenticated human administrators."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.applications.customer_service.grant_routes import grant_repository
from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
from agent_platform.business_capabilities.skill_library.query_authorization import (
    SkillQueryAuthorization,
)
from agent_platform.core_platform.authorization.business_roles import (
    SCOPE,
    catalog,
    has_workspace_action,
    invalidate_membership,
)
from agent_platform.core_platform.authorization.repository import published_connectors
from agent_platform.core_platform.authorization.resources import (
    CONNECTOR_VERSION,
    QUERY_RESOURCES,
    reviewed_connectors,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.guards import (
    KnowledgeAclManage,
    RoleManage,
    RoleRead,
)
from agent_platform.core_platform.platform_services.identity.memberships import (
    invalidate_account_access,
    lock_memberships,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
)
from agent_platform.extension_contracts import BusinessScope

router = APIRouter(prefix="/authorization/workspace", tags=["workspace-authorization"])


class RoleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


@asynccontextmanager
async def workspace_admin(
    request: Request, user: Principal
) -> AsyncIterator[tuple[AsyncConnection, BusinessScope]]:
    scope = request.state.business_scope
    if scope.business_id is None or scope.workspace_id is None:
        raise DomainError("AUTHORIZATION_WORKSPACE_REQUIRED", 400)
    repository = grant_repository(request)
    async with repository.engine.begin() as conn:
        await repository._require_admin(conn, scope, user)
        yield conn, scope


@router.get("/workspaces")
async def workspaces(request: Request, user: RoleRead) -> dict:
    scope = request.state.business_scope
    if scope.business_id is None:
        raise DomainError("AUTHORIZATION_WORKSPACE_REQUIRED", 400)
    repository = grant_repository(request)
    async with repository.engine.connect() as conn:
        await repository._require_admin(conn, scope, user)
    return {
        "items": await request.app.state.scope_catalog.workspaces(
            scope.tenant_id, scope.business_id
        )
    }


@router.get("/roles")
async def roles(request: Request, user: RoleRead) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        return {"items": await catalog(conn, scope)}


@router.post("/roles", status_code=201)
async def create_role(body: RoleInput, request: Request, user: RoleManage) -> dict:
    try:
        async with workspace_admin(request, user) as (conn, scope):
            await lock_write(request, conn, scope, user)
            role = await one(
                conn,
                """INSERT INTO roles(id,tenant_id,name)
                   VALUES (:id,:tenant_id,:name)
                   RETURNING id,name,retired_at""",
                id=uuid4(),
                name=body.name,
                **scope.model_dump(),
            )
            await invalidate_membership(conn, scope)
            await audit(conn, user.tenant, user.actor, "authorization.role.create", role["id"])
            return role
    except IntegrityError:
        raise DomainError("BUSINESS_ROLE_NAME_UNAVAILABLE", 409) from None


@router.patch("/roles/{role_id}")
async def rename_role(
    role_id: UUID,
    body: RoleInput,
    request: Request,
    user: RoleManage,
    expected_revision: int | None = None,
) -> dict:
    try:
        async with workspace_admin(request, user) as (conn, scope):
            revision = await lock_write(request, conn, scope, user)
            if expected_revision is not None and revision != expected_revision:
                raise DomainError("ROLE_PREVIEW_STALE", 409)
            role = await one(
                conn,
                """UPDATE roles SET name=:name WHERE tenant_id=:tenant_id AND NOT builtin
                    AND id=:id AND retired_at IS NULL RETURNING id,name,retired_at""",
                id=role_id,
                name=body.name,
                **scope.model_dump(),
            )
            if role is None:
                raise DomainError("BUSINESS_ROLE_UNAVAILABLE", 404)
            await invalidate_membership(conn, scope)
            await audit(conn, user.tenant, user.actor, "authorization.role.rename", role_id)
            return role
    except IntegrityError:
        raise DomainError("BUSINESS_ROLE_NAME_UNAVAILABLE", 409) from None


async def require_assignment_authority(
    request: Request, conn: AsyncConnection, scope: BusinessScope, user: Principal
) -> None:
    if not scope.business_id or not scope.workspace_id:
        raise DomainError("AUTHORIZATION_WORKSPACE_REQUIRED", 400)
    if user.can("platform.admin"):
        await grant_repository(request)._require_admin(conn, scope, user)
        return
    if (
        user.user_id
        and user.auth_source in {"local", "sso"}
        and user.tenant == scope.tenant_id
        and user.business_id == scope.business_id
        and user.workspace_id == scope.workspace_id
        and await has_workspace_action(conn, scope, UUID(user.user_id), "role.assign")
    ):
        return
    raise DomainError("ROLE_DELEGATION_DENIED", 403)


async def lock_write(
    request: Request,
    conn: AsyncConnection,
    scope: BusinessScope,
    user: Principal,
    *,
    assignment: bool = False,
) -> int:
    repository = grant_repository(request)
    await lock_memberships(conn, scope.tenant_id)
    revision = await repository.lock_revision(conn, scope)
    await AclRepository._lock_revision(conn, scope)
    await many(
        conn,
        "SELECT id FROM roles WHERE tenant_id=:tenant_id AND retired_at IS NULL ORDER BY id FOR UPDATE",
        **scope.model_dump(),
    )
    if assignment:
        await require_assignment_authority(request, conn, scope, user)
    else:
        await repository._require_admin(conn, scope, user)
    return revision


async def invalidate(
    conn: AsyncConnection, scope: BusinessScope, ids: list[UUID], *, tenant_wide: bool = False
) -> None:
    if tenant_wide:
        await invalidate_account_access(conn, scope.tenant_id)
    else:
        await invalidate_membership(conn, scope)
    if not ids:
        return
    for statement, column in (
        ("UPDATE enterprise_users SET revision=revision+1,auth_version=auth_version+1", "id"),
        ("UPDATE enterprise_sessions SET revoked=true", "user_id"),
        ("DELETE FROM local_admin_sessions", "user_id"),
    ):
        await execute(
            conn,
            statement + f" WHERE tenant_id=:tenant AND {column}=ANY(CAST(:ids AS uuid[]))",
            tenant=scope.tenant_id,
            ids=ids,
        )


@router.delete("/roles/{role_id}", status_code=204)
async def retire_role(
    role_id: UUID,
    request: Request,
    user: RoleManage,
    expected_revision: Annotated[int | None, Query(ge=0)] = None,
) -> None:
    async with workspace_admin(request, user) as (conn, scope):
        revision = await lock_write(request, conn, scope, user)
        await require_role(conn, scope, role_id)
        rows = await many(
            conn,
            "SELECT DISTINCT user_id FROM role_memberships WHERE role_id=:id ORDER BY user_id",
            id=role_id,
        )
        affected = [row["user_id"] for row in rows]
        if str(user.user_id) in {str(mid) for mid in affected}:
            raise DomainError("ROLE_SELF_EXPANSION", 403)
        if (affected or expected_revision is not None) and expected_revision != revision:
            raise DomainError("ROLE_PREVIEW_STALE", 409)
        retired = await one(
            conn,
            """UPDATE roles SET retired_at=now() WHERE tenant_id=:tenant_id AND NOT builtin
                AND id=:id AND retired_at IS NULL RETURNING id""",
            id=role_id,
            **scope.model_dump(),
        )
        if retired is None:
            raise DomainError("BUSINESS_ROLE_UNAVAILABLE", 404)
        await invalidate(conn, scope, affected, tenant_wide=True)
        await audit(
            conn, user.tenant, user.actor, "authorization.role.retire", role_id, member_ids=affected
        )


async def require_role(
    conn: AsyncConnection, scope: BusinessScope, role_id: UUID, *, changing: bool = False
) -> None:
    lock = " FOR UPDATE" if changing else ""
    if not await one(
        conn,
        f"SELECT id FROM roles WHERE tenant_id=:tenant_id AND NOT builtin AND id=:id AND retired_at IS NULL{lock}",
        id=role_id,
        **scope.model_dump(),
    ):
        raise DomainError("BUSINESS_ROLE_UNAVAILABLE", 404)


@router.get("/roles/{role_id}/members")
async def members(role_id: UUID, request: Request, user: RoleRead) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        if not await one(
            conn,
            """SELECT id FROM roles WHERE tenant_id=:tenant_id AND id=:id AND retired_at IS NULL""",
            id=role_id,
            **scope.model_dump(),
        ):
            raise DomainError("BUSINESS_ROLE_UNAVAILABLE", 404)
        return {
            "items": await many(
                conn,
                """SELECT u.id,u.name,projected_role(u.id,:business_id,:workspace_id) AS role,u.enabled FROM effective_role_memberships m
                   JOIN enterprise_users u ON u.id=m.user_id
                   WHERE m.business_id=:business_id AND m.workspace_id=:workspace_id AND m.role_id=:role_id AND u.tenant_id=:tenant_id ORDER BY lower(u.name),u.id""",
                role_id=role_id,
                **scope.model_dump(),
            )
        }


async def check_legacy_assignment(
    request: Request,
    conn: AsyncConnection,
    scope: BusinessScope,
    user: Principal,
    role_id: UUID,
    member_id: UUID,
) -> None:
    """Keep legacy resource-only assignments. Require preview for actions or deny rules."""
    if str(member_id) == user.user_id:
        raise DomainError("ROLE_SELF_EXPANSION", 403)
    await lock_write(request, conn, scope, user)
    await require_role(conn, scope, role_id)
    if await one(
        conn,
        f"""SELECT 1 FROM role_actions WHERE role_id=:id AND business_id=:business_id AND workspace_id=:workspace_id
        UNION ALL SELECT 1 FROM resource_grants WHERE {SCOPE} AND subject_type='ROLE'
        AND subject_id=:subject AND effect='DENY' AND status='ACTIVE'
        UNION ALL SELECT 1 FROM knowledge_acl_bindings WHERE {SCOPE} AND subject_type='ROLE'
        AND subject_id=:subject AND effect='DENY' AND status='ACTIVE' LIMIT 1""",
        id=role_id,
        subject=str(role_id),
        **scope.model_dump(),
    ):
        raise DomainError("ROLE_PREVIEW_REQUIRED", 409)


@router.put("/roles/{role_id}/members/{member_id}", status_code=204)
async def assign_member(role_id: UUID, member_id: UUID, request: Request, user: RoleManage) -> None:
    async with workspace_admin(request, user) as (conn, scope):
        await check_legacy_assignment(request, conn, scope, user, role_id, member_id)
        if not await one(
            conn,
            """SELECT id FROM enterprise_users WHERE id=:id AND tenant_id=:tenant_id
               AND enabled AND projected_role(id,:business_id,:workspace_id) IS NOT NULL FOR SHARE""",
            id=member_id,
            **scope.model_dump(),
        ):
            raise DomainError("BUSINESS_ROLE_MEMBER_UNAVAILABLE", 404)
        if await one(
            conn,
            """INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES (:role_id,:member_id,:business_id,:workspace_id)
               ON CONFLICT DO NOTHING RETURNING role_id""",
            role_id=role_id,
            **scope.model_dump(),
            member_id=member_id,
        ):
            await invalidate(conn, scope, [member_id])
            await audit(
                conn,
                user.tenant,
                user.actor,
                "authorization.role.assign",
                role_id,
                member_id=member_id,
            )


@router.delete("/roles/{role_id}/members/{member_id}", status_code=204)
async def remove_member(role_id: UUID, member_id: UUID, request: Request, user: RoleManage) -> None:
    async with workspace_admin(request, user) as (conn, scope):
        await check_legacy_assignment(request, conn, scope, user, role_id, member_id)
        if await one(
            conn,
            """DELETE FROM role_memberships WHERE role_id=:role_id AND user_id=:member_id AND business_id=:business_id AND workspace_id=:workspace_id
               RETURNING role_id""",
            role_id=role_id,
            **scope.model_dump(),
            member_id=member_id,
        ):
            await invalidate(conn, scope, [member_id])
            await audit(
                conn,
                user.tenant,
                user.actor,
                "authorization.role.unassign",
                role_id,
                member_id=member_id,
            )


@router.get("/member-roles")
async def member_roles(
    request: Request,
    user: RoleRead,
    member_id: Annotated[list[UUID], Query(min_length=1, max_length=100)],
) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        rows = await many(
            conn,
            """SELECT m.user_id AS member_id,r.id,r.name
               FROM effective_role_memberships m JOIN roles r ON r.id=m.role_id
               JOIN enterprise_users u ON u.id=m.user_id AND u.tenant_id=r.tenant_id
               WHERE r.tenant_id=:tenant_id AND m.business_id=:business_id AND m.workspace_id=:workspace_id AND r.retired_at IS NULL
                 AND m.user_id=ANY(CAST(:member_ids AS uuid[]))
               ORDER BY lower(r.name),r.id""",
            member_ids=member_id,
            **scope.model_dump(),
        )
        return {"items": rows}


RuleStatus = Literal["ACTIVE", "SCHEDULED", "EXPIRED", "REVOKED", "DISABLED"]
RuleSubject = Literal["USER", "ROLE", "BUSINESS_ROLE", "ORGANIZATION", "DEPARTMENT"]

_GRANT_STATE = """CASE WHEN g.status <> 'ACTIVE' THEN g.status
    WHEN g.expires_at <= now() THEN 'EXPIRED'
    WHEN g.effective_at > now() THEN 'SCHEDULED' ELSE 'ACTIVE' END"""
_ACL_STATE = """CASE WHEN b.status = 'ACTIVE' AND b.expires_at <= now()
    THEN 'EXPIRED' ELSE b.status END"""


@router.get("/grants")
async def grants(
    request: Request,
    user: RoleRead,
    offset: Annotated[int, Query(ge=0)] = 0,
    resource_type: Literal["TOOL", "SKILL", "CONNECTOR", "MENU"] | None = None,
    include_tools: bool = False,
    resource_id: Annotated[str | None, Query(max_length=255)] = None,
    resource_version: Annotated[str | None, Query(max_length=64)] = None,
    role_id: UUID | None = None,
    subject_type: RuleSubject | None = None,
    subject_id: Annotated[str | None, Query(min_length=1, max_length=128)] = None,
    rule_state: RuleStatus | None = None,
) -> dict:
    if include_tools and resource_type != "CONNECTOR":
        raise DomainError("INVALID_RESOURCE_TYPE", 400)
    # Expand a selected parent before filtering and paging. Independent tools only
    # appear in the overview or when explicitly selected.
    children = [
        tool.resource_id
        for tool in QUERY_RESOURCES.values()
        if include_tools and resource_id and tool.connector_resource == resource_id
    ]
    async with workspace_admin(request, user) as (conn, scope):
        rows = await many(
            conn,
            f"""WITH page AS (
                  SELECT g.*, {_GRANT_STATE} AS rule_state, count(*) OVER () AS total
                  FROM resource_grants g WHERE {SCOPE}
                    AND (CAST(:resource_type AS text) IS NULL OR resource_type=:resource_type
                         OR (:include_tools AND resource_type='TOOL'))
                    AND (((CAST(:resource_id AS text) IS NULL OR resource_id=:resource_id)
                         AND (CAST(:resource_version AS text) IS NULL OR resource_version=:resource_version))
                         OR (resource_type='TOOL' AND resource_id=ANY(CAST(:children AS text[]))))
                    AND (CAST(:role_id AS text) IS NULL
                      OR (subject_type='ROLE' AND subject_id=CAST(:role_id AS text)))
                    AND (CAST(:subject_type AS text) IS NULL OR subject_type=:subject_type)
                    AND (CAST(:subject_id AS text) IS NULL OR subject_id=:subject_id)
                    AND (CAST(:rule_state AS text) IS NULL OR ({_GRANT_STATE})=:rule_state)
                  ORDER BY created_at DESC,id LIMIT 51 OFFSET :offset
                )
                SELECT g.id,g.total,g.subject_type,g.subject_id,g.resource_type,g.resource_id,g.resource_version,
                       g.action,g.effect,g.status,g.rule_state,g.effective_at,g.expires_at,u.name AS subject_name,
                       release.name AS resource_name,release.semver AS version_label,release.current AS is_current_version
                FROM page g
                LEFT JOIN enterprise_users u ON g.subject_type='USER'
                   AND u.tenant_id=g.tenant_id AND CAST(u.id AS text)=g.subject_id
                LEFT JOIN LATERAL (
                    SELECT s.name,v.semver,(s.status <> 'archived' AND s.published_version=v.version) AS current
                    FROM skill_versions v JOIN skills s ON s.id=v.skill_id
                       AND s.tenant_id=v.tenant_id AND s.business_id=v.business_id
                       AND s.workspace_id=v.workspace_id
                    WHERE v.id=CASE WHEN g.resource_type='SKILL' AND g.resource_id='skill:customer.ticket-lookup-query'
                        AND g.resource_version ~ '^[0-9a-f]{{8}}(-[0-9a-f]{{4}}){{3}}-[0-9a-f]{{12}}$'
                      THEN CAST(g.resource_version AS uuid) END
                      AND v.tenant_id=g.tenant_id AND v.business_id=g.business_id
                      AND v.workspace_id=g.workspace_id AND s.skill_key='ticket-lookup-query'
                ) release ON true
                ORDER BY g.created_at DESC,g.id""",
            offset=offset,
            resource_type=resource_type,
            include_tools=include_tools,
            children=children,
            resource_id=resource_id,
            resource_version=resource_version,
            role_id=str(role_id) if role_id else None,
            subject_type="ROLE" if subject_type == "BUSINESS_ROLE" else subject_type,
            subject_id=subject_id,
            rule_state=rule_state,
            **scope.model_dump(),
        )
        total = rows[0]["total"] if rows else 0
        return {
            "items": [{k: v for k, v in row.items() if k != "total"} for row in rows[:50]],
            "has_more": len(rows) > 50,
            "total": total,
        }


@router.get("/resources")
async def resources(request: Request, user: RoleRead) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        settings = request.app.state.settings
        protected_knowledge = (
            settings.knowledge_directory_scope is not None
            and settings.knowledge_directory_scope.scope == scope
        )
        items = [
            {
                "resource_type": "TOOL",
                "tool_name": name,
                "connector_resource": tool.connector_resource,
                "resource_id": tool.resource_id,
                "resource_version": tool.version,
                "action": "INVOKE",
            }
            for (_, name), tool in QUERY_RESOURCES.items()
            if tool.enabled and (not tool.enforce_only or protected_knowledge)
        ]
        items.extend(
            {
                "resource_type": "CONNECTOR",
                "resource_id": connector,
                "resource_version": CONNECTOR_VERSION,
                "action": "INVOKE",
            }
            for connector in sorted(reviewed_connectors())
        )
        items.extend(await published_connectors(conn, scope.tenant_id))
        try:
            authorization = SkillQueryAuthorization(conn.engine, settings)
            release = await authorization._resolve_release(conn, scope, None)
        except DomainError as error:
            if error.status != 404:
                raise
        else:
            items.append(
                {
                    "resource_type": "SKILL",
                    "resource_id": "skill:customer.ticket-lookup-query",
                    "resource_version": str(release["id"]),
                    "resource_name": release["skill_name"],
                    "version_label": release["semver"],
                    "is_current_version": True,
                    "action": "USE",
                }
            )
        return {
            "workspace_id": scope.workspace_id,
            "authorization_mode": "enforce",
            "knowledge_protection": protected_knowledge,
            "reviewed_skill_authoring": settings.skill_query_contract_scope == scope,
            "items": items,
        }


@router.get("/libraries")
async def libraries(request: Request, user: RoleRead) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        rows = await many(
            conn,
            """SELECT k.id,k.name,k.enabled,e.kb_id IS NOT NULL AS enrolled
               FROM knowledge_bases k LEFT JOIN knowledge_acl_enrollments e
               ON e.kb_id=k.id AND e.tenant_id=k.tenant_id AND e.business_id=k.business_id
               AND e.workspace_id=k.workspace_id
               WHERE k.tenant_id=:tenant_id AND k.business_id=:business_id
                 AND k.workspace_id=:workspace_id
               ORDER BY lower(k.name),k.id""",
            **scope.model_dump(),
        )
        return {"items": rows}


@router.get("/knowledge-rules")
async def knowledge_rules(
    request: Request,
    user: RoleRead,
    offset: Annotated[int, Query(ge=0)] = 0,
    role_id: UUID | None = None,
    library_id: UUID | None = None,
    subject_type: RuleSubject | None = None,
    subject_id: Annotated[str | None, Query(min_length=1, max_length=128)] = None,
    rule_state: RuleStatus | None = None,
) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        rows = await many(
            conn,
            f"""SELECT b.id,b.target_kind,b.target_id,b.action,b.effect,b.subject_type,b.subject_id,
                      b.status,{_ACL_STATE} AS rule_state,b.expires_at,k.id AS library_id,k.name AS library_name,d.title AS document_title,
                      u.name AS subject_name
               FROM knowledge_acl_bindings b
               LEFT JOIN knowledge_bases k ON k.tenant_id=b.tenant_id AND k.business_id=b.business_id
                   AND k.workspace_id=b.workspace_id AND (
                     (b.target_kind='KB' AND k.id=b.target_id)
                     OR (b.target_kind='DOCUMENT' AND EXISTS (
                         SELECT 1 FROM knowledge_links l
                         WHERE l.kb_id=k.id AND l.document_id=b.target_id
                     ))
                   )
               LEFT JOIN knowledge_documents d ON b.target_kind='DOCUMENT' AND d.id=b.target_id
                   AND d.tenant_id=b.tenant_id AND d.business_id=b.business_id
                   AND d.workspace_id=b.workspace_id
               LEFT JOIN enterprise_users u ON b.subject_type='USER'
                 AND u.tenant_id=b.tenant_id AND CAST(u.id AS text)=b.subject_id
               WHERE b.tenant_id=:tenant_id AND b.business_id=:business_id
                 AND b.workspace_id=:workspace_id
                 AND (CAST(:role_id AS text) IS NULL
                   OR (b.subject_type='ROLE' AND b.subject_id=CAST(:role_id AS text)))
                 AND (CAST(:library_id AS uuid) IS NULL OR k.id=:library_id)
                 AND (CAST(:subject_type AS text) IS NULL OR b.subject_type=:subject_type)
                 AND (CAST(:subject_id AS text) IS NULL OR b.subject_id=:subject_id)
                 AND (CAST(:rule_state AS text) IS NULL OR ({_ACL_STATE})=:rule_state)
               ORDER BY b.created_at DESC,b.id,k.id LIMIT 51 OFFSET :offset""",
            offset=offset,
            library_id=library_id,
            subject_type="ROLE" if subject_type == "BUSINESS_ROLE" else subject_type,
            subject_id=subject_id,
            rule_state=rule_state,
            role_id=str(role_id) if role_id else None,
            **scope.model_dump(),
        )
        return {"items": rows[:50], "has_more": len(rows) > 50}


@router.get("/libraries/{library_id}/acl")
async def library_acl(
    library_id: UUID,
    request: Request,
    user: RoleRead,
    offset: Annotated[int, Query(ge=0)] = 0,
    role_id: UUID | None = None,
) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        if not await one(
            conn,
            f"SELECT id FROM knowledge_bases WHERE {SCOPE} AND id=:id",
            id=library_id,
            **scope.model_dump(),
        ):
            raise DomainError("knowledge_base_not_found", 404)
        enrolled = await one(
            conn,
            f"SELECT kb_id FROM knowledge_acl_enrollments WHERE {SCOPE} AND kb_id=:id",
            id=library_id,
            **scope.model_dump(),
        )
        rows = await many(
            conn,
            """SELECT b.id,b.target_kind,b.target_id,b.action,b.effect,b.subject_type,b.subject_id,
                      b.status,b.expires_at,u.name AS subject_name
                FROM knowledge_acl_bindings b
                LEFT JOIN enterprise_users u ON b.subject_type='USER'
                  AND u.tenant_id=b.tenant_id AND CAST(u.id AS text)=b.subject_id
                WHERE b.tenant_id=:tenant_id AND b.business_id=:business_id
                  AND b.workspace_id=:workspace_id
                  AND (CAST(:role_id AS text) IS NULL
                    OR (b.subject_type='ROLE' AND b.subject_id=CAST(:role_id AS text)))
                  AND ((b.target_kind='KB' AND b.target_id=:id)
                    OR (b.target_kind='DOCUMENT' AND EXISTS (
                        SELECT 1 FROM knowledge_links l
                        WHERE l.kb_id=:id AND l.document_id=b.target_id
                    )))
                ORDER BY b.created_at DESC,b.id LIMIT 51 OFFSET :offset""",
            id=library_id,
            offset=offset,
            role_id=str(role_id) if role_id else None,
            **scope.model_dump(),
        )
        documents = await many(
            conn,
            """SELECT l.document_id,d.title FROM knowledge_links l JOIN knowledge_documents d
                   ON d.id=l.document_id AND d.tenant_id=:tenant_id
                   AND d.business_id=:business_id AND d.workspace_id=:workspace_id
               WHERE l.kb_id=:id AND l.enabled AND d.enabled
               ORDER BY l.document_id""",
            id=library_id,
            **scope.model_dump(),
        )
        return {
            "enrolled": enrolled is not None,
            "items": rows[:50],
            "has_more": len(rows) > 50,
            "documents": documents,
        }


@router.put("/libraries/{library_id}/enrollment", status_code=204)
async def protect_library(library_id: UUID, request: Request, user: KnowledgeAclManage) -> None:
    async with workspace_admin(request, user) as (conn, scope):
        settings = request.app.state.settings
        directory = settings.knowledge_directory_scope
        if not directory or directory.scope != scope:
            raise DomainError("ACL_ENFORCE_NOT_READY", 409)
        await AclRepository._lock_revision(conn, scope)
        if not await one(
            conn,
            f"SELECT id FROM knowledge_bases WHERE {SCOPE} AND id=:id AND enabled FOR UPDATE",
            id=library_id,
            **scope.model_dump(),
        ):
            raise DomainError("knowledge_base_not_found", 404)
        disposition = uuid4()
        if await one(
            conn,
            """INSERT INTO knowledge_acl_enrollments
               (kb_id,tenant_id,business_id,workspace_id,disposition_id)
               VALUES (:id,:tenant_id,:business_id,:workspace_id,:disposition)
               ON CONFLICT (kb_id) DO NOTHING RETURNING kb_id""",
            id=library_id,
            disposition=disposition,
            **scope.model_dump(),
        ):
            await AclRepository._advance(conn, scope)
            await audit(
                conn,
                user.tenant,
                user.actor,
                "knowledge.acl.enroll",
                library_id,
                disposition_id=disposition,
            )
