"""Human administrator role directory, workspace actions and atomic membership changes."""

import hashlib
import json
import time
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.applications.customer_service.authorization_console_routes import (
    invalidate,
    lock_write,
    require_assignment_authority,
    workspace_admin,
)
from agent_platform.applications.customer_service.grant_routes import grant_repository
from agent_platform.applications.customer_service.menu_registry import menu_registry
from agent_platform.applications.customer_service.organization_routes import (
    AclDirectory,
    local_nodes,
)
from agent_platform.core_platform.authorization.business_roles import (
    SCOPE,
    WORKSPACE_ACTIONS,
    catalog,
)
from agent_platform.core_platform.authorization.menu_access import MenuLeaf
from agent_platform.core_platform.authorization.resources import MENU_VERSION
from agent_platform.core_platform.platform_services.identity.access import (
    Authenticated,
    Principal,
)
from agent_platform.core_platform.platform_services.identity.guards import RoleManage, RoleRead
from agent_platform.core_platform.platform_services.identity.memberships import (
    active_admin_exists,
    live_access,
)
from agent_platform.core_platform.platform_services.identity.permissions import (
    ACTION_REGISTRY,
    DELEGABLE_ACTIONS,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
)
from agent_platform.extension_contracts import BusinessScope

router = APIRouter(prefix="/authorization", tags=["workspace-authorization"])


class RoleBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    department_id: UUID | None = None
    member_ids: list[UUID] = Field(min_length=1, max_length=500)
    add: list[UUID] = Field(max_length=100)
    remove: list[UUID] = Field(max_length=100)
    revision: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_delta(self) -> "RoleBatch":
        roles = self.add + self.remove
        if (
            not roles
            or len(set(roles)) != len(roles)
            or len(set(self.member_ids)) != len(self.member_ids)
        ):
            raise ValueError("invalid_role_delta")
        self.add.sort()
        self.remove.sort()
        self.member_ids.sort()
        return self


class Commit(RoleBatch):
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    expires_at: int
    confirm_loss: bool = False


class Actions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0)
    actions: list[str] = Field(max_length=100)
    confirm_loss: bool = False


def fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


async def directory(conn: AsyncConnection, scope: BusinessScope) -> dict:
    params = scope.model_dump()
    revision = await one(
        conn,
        "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:tenant_id",
        **params,
    )
    members = await many(
        conn,
        "SELECT id,name,projected_role(id,:business_id,:workspace_id) AS role,enabled FROM enterprise_users WHERE tenant_id=:tenant_id ORDER BY lower(name),id",
        **params,
    )
    roles = await catalog(conn, scope)
    rules = await many(
        conn,
        f"""SELECT id,subject_type,subject_id,effect,resource_type,resource_id,
        resource_version,action,expires_at,effective_at,
        CASE WHEN status <> 'ACTIVE' THEN status WHEN expires_at<=now() THEN 'EXPIRED'
        WHEN effective_at>now() THEN 'SCHEDULED' ELSE 'ACTIVE' END AS state
        FROM resource_grants WHERE {SCOPE}
        UNION ALL SELECT id,subject_type,subject_id,effect,target_kind,target_id::text,
        '',action,expires_at,NULL,CASE WHEN status='ACTIVE' AND expires_at<=now()
        THEN 'EXPIRED' ELSE status END
        FROM knowledge_acl_bindings WHERE {SCOPE} ORDER BY 1""",
        **params,
    )
    for role in roles:
        target = ("ROLE", str(role["id"]))
        role["rules"] = [r for r in rules if (r["subject_type"], r["subject_id"]) == target]
    return {
        "items": roles,
        "members": members,
        "revision": revision["revision"] if revision else 0,
        "action_codes": sorted(ACTION_REGISTRY),
        "action_registry": ACTION_REGISTRY,
        "editable_actions": sorted(WORKSPACE_ACTIONS),
        "rules": rules,
    }


@router.get("/console/my-actions")
async def my_actions(request: Request, user: Authenticated) -> dict:
    """Expose only operations that the scoped customer-service guards accept."""
    scope = request.state.business_scope
    if not scope.workspace_id or not scope.business_id or scope.tenant_id != user.tenant:
        raise DomainError("AUTHORIZATION_WORKSPACE_REQUIRED", 400)
    actions = user.permissions
    if user.user_id and user.auth_source in {"local", "sso"}:
        async with grant_repository(request).engine.connect() as conn:
            _, actions = await live_access(conn, scope.tenant_id, UUID(user.user_id), scope)
    return {"actions": sorted(actions & WORKSPACE_ACTIONS)}


@router.get("/console/roles")
async def roles(request: Request, user: RoleRead) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        result = await directory(conn, scope)
        result.pop("rules")
        impact = await many(
            conn,
            """WITH impacts AS (
        SELECT role_id,business_id,workspace_id,1 AS members,0 AS rules FROM effective_role_memberships WHERE tenant_id=:tenant
        UNION ALL SELECT subject_id::uuid,business_id,workspace_id,0,1 FROM resource_grants WHERE tenant_id=:tenant AND subject_type='ROLE' AND status='ACTIVE'
        UNION ALL SELECT subject_id::uuid,business_id,workspace_id,0,1 FROM knowledge_acl_bindings WHERE tenant_id=:tenant AND subject_type='ROLE' AND status='ACTIVE'
        ) SELECT role_id,business_id,workspace_id,sum(members) AS members,sum(rules) AS rules
        FROM impacts GROUP BY 1,2,3 ORDER BY 2,3""",
            tenant=scope.tenant_id,
        )
        for item in result["items"]:
            item["affected_workspaces"] = [row for row in impact if row["role_id"] == item["id"]]
        return result


@router.put("/roles/{role_id}/actions")
async def update_actions(role_id: UUID, body: Actions, request: Request, user: RoleManage) -> dict:
    if not set(body.actions) <= WORKSPACE_ACTIONS or len(set(body.actions)) != len(body.actions):
        raise DomainError("ROLE_ACTION_UNAVAILABLE", 422)
    async with workspace_admin(request, user) as (conn, scope):
        if await lock_write(request, conn, scope, user) != body.revision:
            raise DomainError("ROLE_PREVIEW_STALE", 409)
        items = (await directory(conn, scope))["items"]
        role = next(
            (r for r in items if r["id"] == role_id and not r["builtin"] and not r["retired"]), None
        )
        if not role:
            raise DomainError("BUSINESS_ROLE_UNAVAILABLE", 404)
        before = set(role["actions"])
        after = set(body.actions)
        if before == after or not before <= WORKSPACE_ACTIONS:
            raise DomainError("ROLE_DELTA_INVALID", 422)
        if before - after and role["member_ids"] and not body.confirm_loss:
            raise DomainError("ROLE_LOSS_CONFIRMATION_REQUIRED", 409)
        if after - before and UUID(user.user_id) in role["member_ids"]:
            raise DomainError("ROLE_SELF_EXPANSION", 403)
        await execute(
            conn,
            "DELETE FROM role_actions WHERE role_id=:id AND business_id=:business_id AND workspace_id=:workspace_id",
            id=role_id,
            **scope.model_dump(),
        )
        await execute(
            conn,
            "INSERT INTO role_actions(role_id,business_id,workspace_id,action_code) SELECT :id,:business_id,:workspace_id,unnest(CAST(:codes AS text[]))",
            id=role_id,
            codes=body.actions,
            **scope.model_dump(),
        )
        await invalidate(conn, scope, role["member_ids"])
        await audit(
            conn,
            user.tenant,
            user.actor,
            "authorization.role.actions",
            role_id,
            member_ids=role["member_ids"],
            before=sorted(before),
            after=sorted(after),
        )
        return {"actions": sorted(after)}


def rule_key(rule: dict) -> str:
    return " / ".join(
        rule[k] for k in ("resource_type", "resource_id", "resource_version", "action") if rule[k]
    )


def potential_losses(before: set[UUID], after: set[UUID], roles: dict[UUID, dict]) -> set[str]:
    # A deny can override access from a synchronized group or a resource default.
    # Include restrictions even when those indirect sources aren't in the preview.
    return {
        rule_key(rule)
        for rid in before ^ after
        for rule in roles[rid]["rules"]
        if rule["state"] == "ACTIVE"
        and rule["resource_type"] != "MENU"
        and rule["effect"] == ("DENY" if rid in after else "ALLOW")
    }


def contributions(
    member: dict,
    assigned: set[UUID],
    roles: dict[UUID, dict],
    rules: list[dict],
    menus: tuple[MenuLeaf, ...],
    tenant: str,
    winners: list[dict] | None = None,
) -> set[str]:
    """Show changed action and rule contributions. Denies win per exact operation."""
    result = {action for rid in assigned for action in roles[rid]["actions"]}
    if not assigned:
        return set()
    codes = {roles[rid]["code"] for rid in assigned if roles[rid]["builtin"]}
    projection = next((code for code in ("admin", "operator", "viewer") if code in codes), "custom")
    matches = {("USER", str(member["id"])), *(("ROLE", str(rid)) for rid in assigned)}
    matches.update(member.get("directory_subjects", ()))
    viewer = Principal(
        tenant,
        projection,
        "preview",
        user_id=str(member["id"]),
        workspace_actions=frozenset(result & WORKSPACE_ACTIONS),
    )
    menu_matches: dict[str, list[tuple[str, str]]] = {}
    allowed = set()
    denied = set()
    for rule in rules:
        if rule["state"] != "ACTIVE" or (rule["subject_type"], rule["subject_id"]) not in matches:
            continue
        if rule["resource_type"] == "MENU":
            if rule["resource_version"] == MENU_VERSION and rule["action"] == "ACCESS":
                menu_matches.setdefault(rule["resource_id"], []).append(
                    (rule["effect"], rule["subject_type"])
                )
            continue
        key = rule_key(rule)
        (denied if rule["effect"] == "DENY" else allowed).add(key)
    if winners is not None:
        active = [
            rule
            for rule in rules
            if rule["state"] == "ACTIVE" and (rule["subject_type"], rule["subject_id"]) in matches
        ]
        restrictions = {rule_key(rule) for rule in active if rule["effect"] == "DENY"}
        for rule in active:
            if rule["effect"] == "DENY" or rule_key(rule) not in restrictions:
                winners.append(
                    {
                        **{k: rule[k] for k in ("id", "effect", "subject_type", "subject_id")},
                        "target": rule_key(rule),
                    }
                )
    for leaf in menus:
        visible, _ = leaf.decide(viewer, menu_matches.get(leaf.resource_id, []))
        if visible:
            result.add(leaf.resource_id)
    return result | (allowed - denied)


def delegated_options(data: dict, user: Principal) -> dict:
    """Delegate only plain operations explicitly paired with assignment in the same role."""
    uid = UUID(user.user_id)
    active = [r for r in data["items"] if not r["retired"] and not r["builtin"]]
    delegable = [
        set(r["actions"]) & DELEGABLE_ACTIONS
        for r in active
        if uid in r["member_ids"] and "role.assign" in r["actions"]
    ]
    targets = {mid for r in active for mid in r["member_ids"] if "role.assign" not in r["actions"]}
    protected = {mid for r in active if "role.assign" in r["actions"] for mid in r["member_ids"]}
    people = [
        {"id": m["id"], "name": m["name"]}
        for m in data["members"]
        if m["id"] in targets - protected
        and m["id"] != uid
        and m["role"] in {"viewer", "custom"}
        and m["enabled"]
    ]
    choices = [
        {"id": r["id"], "name": r["name"], "actions": r["actions"]}
        for r in active
        if r["actions"]
        and not r["rules"]
        and any(set(r["actions"]) <= allowed for allowed in delegable)
    ]
    return {"revision": data["revision"], "members": people, "roles": choices}


@router.get("/console/delegation")
async def delegation(request: Request, user: Authenticated) -> dict:
    scope = request.state.business_scope
    async with grant_repository(request).engine.begin() as conn:
        await require_assignment_authority(request, conn, scope, user)
        return delegated_options(await directory(conn, scope), user)


async def evaluate(
    conn: AsyncConnection,
    scope: BusinessScope,
    user: Principal,
    body: RoleBatch,
    expiry: int,
    menus: tuple[MenuLeaf, ...],
    directory_source: AclDirectory | None = None,
) -> dict:
    data = await directory(conn, scope)
    if data["revision"] != body.revision or not time.time() < expiry <= time.time() + 301:
        raise DomainError("ROLE_PREVIEW_STALE", 409)
    delegated = not user.can("platform.admin")
    if delegated:
        options = delegated_options(data, user)
        if (
            body.remove
            or not set(body.add) <= {r["id"] for r in options["roles"]}
            or not set(body.member_ids) <= {m["id"] for m in options["members"]}
        ):
            raise DomainError("ROLE_DELEGATION_DENIED", 403)
    roles = {r["id"]: r for r in data["items"] if not r["retired"]}
    if any(rid not in roles for rid in body.add + body.remove):
        raise DomainError("BUSINESS_ROLE_UNAVAILABLE", 404)
    members = await many(
        conn,
        """SELECT id,projected_role(id,:business_id,:workspace_id) AS role,revision FROM enterprise_users WHERE tenant_id=:tenant
        AND enabled AND id=ANY(CAST(:ids AS uuid[])) ORDER BY id FOR UPDATE""",
        tenant=user.tenant,
        ids=body.member_ids,
        **scope.model_dump(),
    )
    if len(members) != len(body.member_ids):
        raise DomainError("BUSINESS_ROLE_MEMBER_UNAVAILABLE", 404)
    changes = []
    for member in members:
        mid = member["id"]
        before = {rid for rid, r in roles.items() if mid in r["member_ids"]}
        after = (before - set(body.remove)) | set(body.add)
        if before != after and str(mid) == user.user_id:
            raise DomainError("ROLE_SELF_EXPANSION", 403)
        removing_bootstrap_admin = not body.add and any(
            roles[rid]["code"] == "admin" for rid in before - after
        )
        if (
            before != after
            and not removing_bootstrap_admin
            and await one(
                conn,
                "SELECT 1 FROM local_admin_credentials WHERE tenant_id=:tenant AND user_id=:mid AND is_emergency",
                tenant=user.tenant,
                mid=mid,
            )
        ):
            raise DomainError("ROLE_PROTECTED", 403)
        if directory_source:
            proof = await directory_source.proof(conn, mid)
            if proof:
                member["directory_subjects"] = sorted(
                    (kind, str(node)) for kind, node in proof.subjects
                )
        old = contributions(member, before, roles, data["rules"], menus, user.tenant)
        winners = []
        new = contributions(member, after, roles, data["rules"], menus, user.tenant, winners)
        changes.append(
            {
                "member_id": mid,
                "winning_rules": [] if delegated else winners,
                "gained": sorted(new - old),
                "lost": sorted((old - new) | potential_losses(before, after, roles)),
                "added": sorted(after - before),
                "removed": sorted(before - after),
            }
        )
    if delegated:
        for change in changes:
            permitted = {action for rid in change["added"] for action in roles[rid]["actions"]}
            if change["lost"] or not set(change["gained"]) <= permitted:
                raise DomainError("ROLE_DELEGATION_DENIED", 403)
    if not any(c["added"] or c["removed"] for c in changes):
        raise DomainError("ROLE_DELTA_EMPTY", 422)
    delta = body.model_dump(include=set(RoleBatch.model_fields))
    digest = fingerprint(
        [scope.model_dump(), user.actor, delta, members, changes, data["rules"], expiry]
    )
    return {"digest": digest, "expires_at": expiry, "changes": changes}


async def lock_directory(
    conn: AsyncConnection, request: Request, scope: BusinessScope
) -> AclDirectory | None:
    activation = getattr(request.app.state.settings, "knowledge_directory_scope", None)
    if activation and activation.scope == scope:
        directory = AclDirectory(grant_repository(request).engine, activation)
        await directory._source(conn)
        return directory
    return None


async def verify_department(
    conn: AsyncConnection, directory: AclDirectory | None, scope: BusinessScope, body: RoleBatch
) -> None:
    if not body.department_id:
        return
    local = await local_nodes(conn, scope.tenant_id)
    node = next((n for n in local if n["id"] == body.department_id), None)
    if node and set(body.member_ids) <= set(node["member_ids"]):
        return
    if not node and directory:
        for mid in body.member_ids:
            proof = await directory.proof(conn, mid)
            if not proof or not any(uid == body.department_id for _, uid in proof.subjects):
                raise DomainError("ROLE_PREVIEW_STALE", 409)
        return
    raise DomainError("ROLE_PREVIEW_STALE", 409)


@router.post("/roles/preview")
async def preview(body: RoleBatch, request: Request, user: Authenticated) -> dict:
    scope = request.state.business_scope
    async with grant_repository(request).engine.begin() as conn:
        await require_assignment_authority(request, conn, scope, user)
        source = await lock_directory(conn, request, scope)
        await verify_department(conn, source, scope, body)
        return await evaluate(
            conn,
            scope,
            user,
            body,
            int(time.time()) + 300,
            menu_registry(request.app.state.runtime),
            source,
        )


@router.post("/members/roles/batch")
async def commit(
    body: Commit,
    request: Request,
    user: Authenticated,
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> dict:
    scope = request.state.business_scope
    async with grant_repository(request).engine.begin() as conn:
        await require_assignment_authority(request, conn, scope, user)
        source = await lock_directory(conn, request, scope)
        await lock_write(request, conn, scope, user, assignment=True)
        params = dict(**scope.model_dump(), actor=user.actor, key=key)
        payload = fingerprint(body.model_dump())
        receipt = await one(
            conn,
            f"""SELECT payload_hash,event_id FROM role_change_receipts
            WHERE {SCOPE} AND actor=:actor AND request_key=:key""",
            **params,
        )
        if receipt:
            if receipt["payload_hash"] != payload:
                raise DomainError("ROLE_IDEMPOTENCY_CONFLICT", 409)
            return {"event_id": receipt["event_id"]}
        await verify_department(conn, source, scope, body)
        result = await evaluate(
            conn,
            scope,
            user,
            body,
            body.expires_at,
            menu_registry(request.app.state.runtime),
            source,
        )
        if result["digest"] != body.digest:
            raise DomainError("ROLE_PREVIEW_STALE", 409)
        if not body.confirm_loss and any(c["lost"] for c in result["changes"]):
            raise DomainError("ROLE_LOSS_CONFIRMATION_REQUIRED", 409)
        affected = []
        for change in result["changes"]:
            mid = change["member_id"]
            if change["added"] or change["removed"]:
                affected.append(mid)
            for rid in change["added"]:
                await execute(
                    conn,
                    "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) SELECT id,:mid,CASE WHEN code='admin' THEN '*' ELSE :business_id END,CASE WHEN code='admin' THEN '*' ELSE :workspace_id END FROM roles WHERE id=:rid AND tenant_id=:tenant_id",
                    rid=rid,
                    mid=mid,
                    **scope.model_dump(),
                )
            for rid in change["removed"]:
                await execute(
                    conn,
                    "DELETE FROM role_memberships WHERE role_id=:rid AND user_id=:mid AND (business_id='*' OR (business_id=:business_id AND workspace_id=:workspace_id))",
                    rid=rid,
                    mid=mid,
                    **scope.model_dump(),
                )
        if any(
            "platform.admin" in c["lost"] for c in result["changes"]
        ) and not await active_admin_exists(conn, scope.tenant_id):
            raise DomainError("LAST_ADMIN", 409)
        await verify_department(conn, source, scope, body)
        await invalidate(
            conn,
            scope,
            affected,
            tenant_wide=any("platform.admin" in c["lost"] + c["gained"] for c in result["changes"]),
        )
        event = uuid4()
        await audit(
            conn,
            user.tenant,
            user.actor,
            "authorization.role.batch",
            event,
            member_ids=affected,
            added=body.add,
            removed=body.remove,
            changes=result["changes"],
        )
        await execute(
            conn,
            """INSERT INTO role_change_receipts(tenant_id,business_id,workspace_id,actor,request_key,payload_hash,event_id)
            VALUES (:tenant_id,:business_id,:workspace_id,:actor,:key,:hash,:event)""",
            **params,
            hash=payload,
            event=event,
        )
        return {"event_id": event}
