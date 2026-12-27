"""Administrative directory projection and tenant-local edits."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.applications.customer_service.authorization_console_routes import (
    workspace_admin,
)
from agent_platform.applications.customer_service.grant_routes import grant_repository
from agent_platform.business_capabilities.knowledge.acl_directory import AclDirectory
from agent_platform.core_platform.platform_services.identity.guards import MemberManage, MemberRead
from agent_platform.core_platform.platform_services.identity.local_departments import (
    Change,
    Create,
    Edit,
    Links,
    apply_change,
    local_nodes,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many, one
from agent_platform.extension_contracts import BusinessScope

router = APIRouter(prefix="/authorization", tags=["organization"])
Replay = Annotated[UUID | None, Header(alias="Idempotency-Key")]


async def synced_nodes(
    conn: AsyncConnection, scope: BusinessScope, directory: AclDirectory
) -> tuple[list[dict], dict]:
    namespace = directory.binding.namespace
    source = await directory._source(conn)
    if not source:
        state = await one(
            conn,
            """SELECT quarantined,observed_at FROM directory_sources
            WHERE tenant_id=:tenant AND namespace=:namespace AND stream=:stream
            AND cursor IS NOT NULL""",
            **directory.binding.model_dump(),
        )
        status = "unavailable" if not state else "quarantined" if state["quarantined"] else "stale"
        return [], {"status": status, "namespace": namespace}
    nodes = await many(
        conn,
        """SELECT n.id,n.parent_id,n.external_id AS name,
        n.namespace,'synced' AS source,n.kind,
        ARRAY(SELECT m.user_id FROM directory_memberships m
            WHERE m.tenant_id=n.tenant_id AND m.namespace=n.namespace AND m.node_id=n.id
            AND m.removed_cursor IS NULL AND (m.valid_until IS NULL OR m.valid_until>now())
            ORDER BY m.user_id) AS member_ids
        FROM directory_nodes n WHERE tenant_id=:tenant AND namespace=:namespace AND active
        ORDER BY n.external_id""",
        tenant=scope.tenant_id,
        namespace=namespace,
    )
    policies = await many(
        conn,
        """SELECT id,subject_id,subject_type,target_kind,target_id,
        action,effect,expires_at FROM knowledge_acl_bindings WHERE tenant_id=:tenant_id
        AND business_id=:business_id AND workspace_id=:workspace_id
        AND subject_type IN ('ORGANIZATION','DEPARTMENT') AND status='ACTIVE'
        AND (expires_at IS NULL OR expires_at>now()) ORDER BY created_at DESC""",
        **scope.model_dump(),
    )
    for node in nodes:
        node["policies"] = [
            rule
            for rule in policies
            if rule["subject_id"] == str(node["id"]) and rule["subject_type"] == node["kind"]
        ]
    return nodes, {"status": "ready", "namespace": namespace, "observed_at": source["observed_at"]}


@router.get("/directory/nodes")
async def directory_nodes(request: Request, user: MemberRead) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        activation = request.app.state.settings.knowledge_directory_scope
        synced, status = [], {"status": "unavailable"}
        if activation and activation.scope == scope:
            directory = AclDirectory(grant_repository(request).engine, activation)
            synced, status = await synced_nodes(conn, scope, directory)
        revision = await one(
            conn,
            """SELECT revision FROM tenant_authorization_revisions
            WHERE tenant_id=:tenant FOR SHARE""",
            tenant=user.tenant,
        )
        local = await local_nodes(conn, user.tenant)
        members = await many(
            conn,
            """SELECT u.id,u.name,u.enabled,projected_role(u.id,:business_id,:workspace_id) AS role,a.username,
            ARRAY(SELECT r.name FROM roles r JOIN effective_role_memberships m
                ON r.id=m.role_id WHERE m.user_id=u.id AND r.tenant_id=u.tenant_id
                AND m.business_id=:business_id AND m.workspace_id=:workspace_id
                AND r.retired_at IS NULL ORDER BY lower(r.name),r.id) AS roles
            FROM enterprise_users u LEFT JOIN local_admin_credentials a
                ON a.tenant_id=u.tenant_id AND a.user_id=u.id
            WHERE u.tenant_id=:tenant_id ORDER BY lower(u.name),u.id""",
            **scope.model_dump(),
        )
        return {
            "items": local + synced,
            "members": members,
            "sync": status,
            "revision": revision["revision"] if revision else 0,
        }


async def mutate(
    request: Request,
    user: MemberManage,
    body: Change,
    replay: UUID | None,
    node: UUID | None = None,
) -> dict:
    try:
        async with workspace_admin(request, user) as (conn, scope):
            return await apply_change(conn, scope, user, node, body, replay)
    except IntegrityError:
        raise DomainError("DEPARTMENT_CONFLICT", 409) from None


@router.post("/local-departments")
async def create(request: Request, user: MemberManage, body: Create, replay: Replay = None) -> dict:
    return await mutate(request, user, body, replay)


@router.patch("/local-departments/{node}")
async def edit(
    request: Request, user: MemberManage, node: UUID, body: Edit, replay: Replay = None
) -> dict:
    return await mutate(request, user, body, replay, node)


@router.post("/local-departments/{node}/members")
async def links(
    request: Request, user: MemberManage, node: UUID, body: Links, replay: Replay = None
) -> dict:
    return await mutate(request, user, body, replay, node)
