"""Local roster metadata. Never used for membership proof or role assignment."""

import json
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
)
from agent_platform.extension_contracts import BusinessScope

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=0)
    preview: bool
    digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class Create(Change):
    name: Name
    parent_id: UUID | None = None


class Edit(Change):
    name: Name | None = None
    parent_id: UUID | None = None
    lead_user_id: UUID | None = None
    retire: bool = False


class Links(Change):
    operation: Literal["add", "remove", "transfer"]
    member_ids: list[UUID] = Field(min_length=1, max_length=500)
    destination_id: UUID | None = None

    @field_validator("member_ids")
    @classmethod
    def unique(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("Duplicate members")
        return sorted(value)


async def local_nodes(conn: AsyncConnection, tenant: str) -> list[dict]:
    return await many(
        conn,
        """SELECT d.id,d.name,d.parent_id,d.lead_user_id,d.created_at,
            'local' AS source,'local' AS namespace,
            ARRAY(SELECT m.user_id FROM local_department_members m
                  WHERE m.tenant_id=d.tenant_id AND m.department_id=d.id ORDER BY m.user_id) AS member_ids
            FROM local_departments d WHERE d.tenant_id=:tenant AND d.retired_at IS NULL
            ORDER BY d.created_at,d.id""",
        tenant=tenant,
    )


def node_path(nodes: dict[UUID, dict], node_id: UUID | None) -> list[str]:
    path = []
    seen = set()
    while node_id is not None:
        if node_id in seen:
            raise DomainError("DEPARTMENT_CYCLE", 409)
        if node_id not in nodes:
            raise DomainError("DEPARTMENT_UNAVAILABLE", 404)
        seen.add(node_id)
        node = nodes[node_id]
        path.append(node["name"])
        node_id = node["parent_id"]
    return path[::-1]


def plan(nodes: dict[UUID, dict], node_id: UUID, body: Change) -> dict:
    creating = isinstance(body, Create)
    before = [] if creating else node_path(nodes, node_id)
    old = nodes.get(node_id, {})
    department = {k: old.get(k) for k in ("name", "parent_id", "lead_user_id")}
    target = None
    members = []
    if isinstance(body, Links):
        operation = body.operation
        members = body.member_ids
        target = body.destination_id
        if (operation == "transfer") != (target is not None):
            raise DomainError("DEPARTMENT_DESTINATION_INVALID", 422)
        if target is not None and target not in nodes:
            raise DomainError("DEPARTMENT_UNAVAILABLE", 404)
        direct = set(old["member_ids"])
        if operation != "add":
            if department["lead_user_id"] in members:
                raise DomainError("DEPARTMENT_LEAD_REQUIRED", 409)
            if not direct.issuperset(members):
                raise DomainError("DEPARTMENT_LINK_CHANGED", 409)
        if operation != "remove" and set(nodes[target or node_id]["member_ids"]).intersection(
            members
        ):
            raise DomainError("DEPARTMENT_LINK_EXISTS", 409)
    elif isinstance(body, Edit) and body.retire:
        operation = "retire"
        if any(k in body.model_fields_set for k in department):
            raise DomainError("DEPARTMENT_INVALID", 422)
        if (
            old["member_ids"]
            or old["lead_user_id"]
            or any(n["parent_id"] == node_id for n in nodes.values())
        ):
            raise DomainError("DEPARTMENT_NOT_EMPTY", 409)
    else:
        operation = "create" if creating else "edit"
        department.update(body.model_dump(include=set(department), exclude_unset=True))
        name = department["name"]
        if not name or not name.isprintable():
            raise DomainError("DEPARTMENT_NAME_INVALID", 422)
        if department["lead_user_id"] and department["lead_user_id"] not in old["member_ids"]:
            raise DomainError("DEPARTMENT_INVALID_LEAD", 409)
        for key, node in nodes.items():
            if (
                key != node_id
                and node["parent_id"] == department["parent_id"]
                and node["name"].casefold() == name.casefold()
            ):
                raise DomainError("DEPARTMENT_NAME_UNAVAILABLE", 409)
    after = (
        [] if operation == "retire" else node_path(nodes | {node_id: department}, target or node_id)
    )
    return dict(
        **department,
        operation=operation,
        destination_id=target,
        member_ids=members,
        before=before,
        after=after,
        affected_count=len(members) or 1,
    )


async def apply_change(
    conn: AsyncConnection,
    scope: BusinessScope,
    user: Principal,
    node_id: UUID | None,
    body: Change,
    replay: UUID | None,
) -> dict:
    tenant = scope.tenant_id
    revision = await GrantRepository.lock_revision(conn, scope)
    canonical = [
        tenant,
        user.user_id,
        node_id,
        body.__class__.__name__,
        body.model_dump(exclude={"preview", "digest"}, exclude_unset=True),
    ]
    digest = sha256(json.dumps(canonical, sort_keys=True, default=str).encode()).hexdigest()
    key = {"tenant": tenant, "actor": user.user_id, "replay": replay}
    if not body.preview:
        if not replay or body.digest != digest:
            raise DomainError("DEPARTMENT_PREVIEW_REQUIRED", 409)
        prior = await one(
            conn,
            """SELECT digest,response FROM local_department_receipts
            WHERE tenant_id=:tenant AND actor_id=:actor AND replay_id=:replay""",
            **key,
        )
        if prior:
            if prior["digest"] != digest:
                raise DomainError("DEPARTMENT_REPLAY_CONFLICT", 409)
            return prior["response"]
    if revision != body.revision:
        raise DomainError("DEPARTMENT_STALE", 409)
    nodes = {n["id"]: n for n in await local_nodes(conn, tenant)}
    if (
        node_id
        and node_id not in nodes
        and await one(
            conn,
            "SELECT 1 FROM directory_nodes WHERE tenant_id=:t AND id=:id",
            t=tenant,
            id=node_id,
        )
    ):
        raise DomainError("DEPARTMENT_MANAGED", 403)
    node_id = node_id or uuid4()
    users = body.member_ids if isinstance(body, Links) else []
    if isinstance(body, Edit) and body.lead_user_id:
        users = [body.lead_user_id]
    if users:
        known = await many(
            conn,
            """SELECT id FROM enterprise_users WHERE tenant_id=:tenant
            AND id=ANY(CAST(:ids AS uuid[])) ORDER BY id FOR KEY SHARE""",
            tenant=tenant,
            ids=users,
        )
        if len(known) != len(users):
            raise DomainError("DEPARTMENT_MEMBER_UNAVAILABLE", 404)
    delta = plan(nodes, node_id, body)
    result = dict(
        **delta, digest=digest, revision=revision, id=None if isinstance(body, Create) else node_id
    )
    if body.preview:
        return result
    result.update(id=node_id, revision=revision + 1)
    op = delta["operation"]
    params = dict(**result, tenant=tenant, normalized=delta["name"].casefold())
    if op == "create":
        await execute(
            conn,
            """INSERT INTO local_departments
            (tenant_id,id,name,normalized_name,parent_id,revision)
            VALUES (:tenant,:id,:name,:normalized,:parent_id,:revision)""",
            **params,
        )
    else:
        await execute(
            conn,
            """UPDATE local_departments SET name=:name,normalized_name=:normalized,
            parent_id=:parent_id,lead_user_id=:lead_user_id,revision=:revision,
            retired_at=CASE WHEN :retire THEN now() ELSE NULL END
            WHERE tenant_id=:tenant AND id=:id""",
            retire=op == "retire",
            **params,
        )
    if op in ("remove", "transfer"):
        await execute(
            conn,
            """DELETE FROM local_department_members WHERE tenant_id=:tenant
            AND department_id=:id AND user_id=ANY(CAST(:member_ids AS uuid[]))""",
            **params,
        )
    if op in ("transfer", "add"):
        await execute(
            conn,
            """INSERT INTO local_department_members(tenant_id,department_id,user_id)
            SELECT :tenant,:dest,unnest(CAST(:member_ids AS uuid[]))""",
            dest=delta["destination_id"] or node_id,
            **params,
        )
    if op == "transfer":
        await execute(
            conn,
            """UPDATE local_departments SET revision=:revision
            WHERE tenant_id=:tenant AND id=:destination_id""",
            **params,
        )
    await GrantRepository.advance_revision(conn, scope)
    await audit(
        conn,
        tenant,
        user.actor,
        "authorization.department." + op,
        node_id,
        scope_kind="tenant",
        tenant_id=tenant,
        category="organization",
        outcome="committed",
        affected_ids=users or [node_id],
        affected_count=delta["affected_count"],
        before=delta["before"],
        after=delta["after"],
        lead_user_id=delta["lead_user_id"],
        destination_id=delta["destination_id"],
    )
    await execute(
        conn,
        """INSERT INTO local_department_receipts
        (tenant_id,actor_id,replay_id,digest,response)
        VALUES (:tenant,:actor,:replay,:digest,CAST(:response AS jsonb))""",
        **key,
        digest=digest,
        response=json.dumps(result, default=str),
    )
    return result
