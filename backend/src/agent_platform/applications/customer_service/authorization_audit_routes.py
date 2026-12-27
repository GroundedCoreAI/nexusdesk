"""Scoped projection of committed authorization changes for human administrators."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import AwareDatetime

from agent_platform.applications.customer_service.authorization_console_routes import (
    workspace_admin,
)
from agent_platform.core_platform.platform_services.identity.guards import AuditRead
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

router = APIRouter(prefix="/authorization/audit", tags=["workspace-authorization"])

MEMBERS = [
    "member.created",
    "member.updated",
    "member.password_reset",
    "member.sessions_revoked",
    "authorization.role.assign",
    "authorization.role.unassign",
    "authorization.role.batch",
    "authorization.department.create",
    "authorization.department.edit",
    "authorization.department.retire",
    "authorization.department.add",
    "authorization.department.remove",
    "authorization.department.transfer",
]
ROLES = [
    "authorization.role.create",
    "authorization.recovery.restore",
    "authorization.role.rename",
    "authorization.role.retire",
    "authorization.role.actions",
]
RESOURCES = [
    "authorization.grant.create",
    "authorization.grant.revoke",
    "authorization.grant.provision",
    "authorization.resource.configure",
    "knowledge.acl.create",
    "knowledge.acl.revoke",
    "knowledge.acl.enroll",
]

# Counts and page share a single snapshot. Never return raw audit details, IPs or credentials.
_CHANGES = """
WITH windowed AS (
 SELECT a.*, a.created_at>=w.created_at AS verified
 FROM audit_records a JOIN tenant_workspaces w USING(tenant_id,business_id,workspace_id)
 WHERE a.tenant_id=:tenant_id AND a.business_id=:business_id AND a.workspace_id=:workspace_id
   AND a.action=ANY(:actions) AND coalesce(a.details->>'outcome','committed') IN ('accepted','committed')
   AND a.created_at>=:start AND a.created_at<:end_time
   AND coalesce(a.details->>'tenant_id',a.tenant_id)=a.tenant_id
   AND coalesce(a.details->>'business_id',a.business_id)=a.business_id
   AND coalesce(a.details->>'workspace_id',a.workspace_id)=a.workspace_id
), coverage AS (
 SELECT NOT EXISTS (SELECT FROM windowed WHERE NOT verified OR
   (:member<>'' AND action='authorization.role.batch' AND
    jsonb_typeof(details->'member_ids') IS DISTINCT FROM 'array')) AS complete
), visible AS (
 SELECT a.id, a.created_at, a.action, a.resource,
        CASE WHEN a.action=ANY(:members) THEN 'members'
             WHEN a.action=ANY(:roles) THEN 'roles' ELSE 'resources' END AS category,
        coalesce(u.name, a.actor) AS actor,
        coalesce(m.name,r.name,dep.name,
          CASE WHEN a.action='authorization.role.batch' THEN
           (SELECT string_agg(b.name,', ' ORDER BY b.name) FROM roles b
              WHERE b.tenant_id=a.tenant_id
                AND (jsonb_exists(a.details->'added',cast(b.id as text)) OR jsonb_exists(a.details->'removed',cast(b.id as text)))) END,
          a.resource) AS target,
        person.name AS person,
        coalesce((
          SELECT jsonb_object_agg(key,value#>>'{}')
          FROM jsonb_each(jsonb_build_object(
            'before',a.details#>'{before,role}',
            'after',coalesce(a.details#>'{after,role}',a.details->'role'),
            'oldName',a.details#>'{before,name}', 'newName',a.details#>'{after,name}',
            'oldEnabled',a.details#>'{before,enabled}', 'newEnabled',a.details#>'{after,enabled}',
            'effect',a.details->'effect','operation',a.details->'grant_action',
            'version',a.details->'resource_version',
            'count',coalesce(a.details->'affected_count',
               CASE WHEN jsonb_typeof(a.details->'member_ids')='array'
                    THEN to_jsonb(jsonb_array_length(a.details->'member_ids')) END)
          ))
          WHERE jsonb_typeof(value) IN ('string','number','boolean')
        ), '{}'::jsonb) || jsonb_strip_nulls(jsonb_build_object(
          'previous',CASE WHEN (a.action='authorization.role.actions'
               OR a.action LIKE 'authorization.department.%')
               AND jsonb_typeof(a.details->'before')='array'
               THEN jsonb_path_query_array(a.details->'before', '$[*] ? (@.type() == "string")') END,
          'current',CASE WHEN (a.action='authorization.role.actions'
               OR a.action LIKE 'authorization.department.%')
               AND jsonb_typeof(a.details->'after')='array'
               THEN jsonb_path_query_array(a.details->'after', '$[*] ? (@.type() == "string")') END,
          'added',CASE WHEN a.action='authorization.role.batch'
               AND jsonb_typeof(a.details->'added')='array'
               THEN jsonb_path_query_array(a.details->'added',
                 '$[*] ? (@.type() == "string" && @ like_regex "^[0-9a-f-]{36}$")') END,
          'removed',CASE WHEN a.action='authorization.role.batch'
               AND jsonb_typeof(a.details->'removed')='array'
               THEN jsonb_path_query_array(a.details->'removed',
                 '$[*] ? (@.type() == "string" && @ like_regex "^[0-9a-f-]{36}$")') END
        )) AS delta
 FROM windowed a
 LEFT JOIN enterprise_users u ON u.tenant_id=a.tenant_id AND a.actor='enterprise:'||cast(u.id as text)
 LEFT JOIN enterprise_users m ON m.tenant_id=a.tenant_id AND a.action LIKE 'member.%'
   AND cast(m.id as text)=a.resource
 LEFT JOIN enterprise_users person ON person.tenant_id=a.tenant_id
   AND cast(person.id as text)=a.details->>'member_id'
 LEFT JOIN local_departments dep ON dep.tenant_id=a.tenant_id
   AND a.action LIKE 'authorization.department.%' AND cast(dep.id as text)=a.resource
 LEFT JOIN roles r ON r.tenant_id=a.tenant_id AND a.action LIKE 'authorization.role.%'
   AND cast(r.id as text)=a.resource
 WHERE a.verified
   AND (:member='' OR (a.action LIKE 'member.%' AND a.resource=:member)
     OR a.details->>'member_id'=:member OR (a.details->>'subject_type'='USER' AND a.details->>'subject_id'=:member)
     OR jsonb_exists(a.details->'member_ids',:member) OR jsonb_exists(a.details->'affected_ids',:member))
), filtered AS (
 SELECT * FROM visible WHERE (:category='' OR category=:category)
   AND (:operation='' OR action=:operation)
   AND strpos(lower(actor),lower(:actor))>0
   AND (strpos(lower(target),lower(:target))>0 OR strpos(lower(person),lower(:target))>0)
), portion AS (
 SELECT * FROM filtered ORDER BY created_at DESC,id DESC LIMIT :size OFFSET :skip
)
SELECT count(*) AS total, count(*) FILTER(WHERE category='members') AS members,
 (SELECT complete FROM coverage) AS complete,
 count(*) FILTER(WHERE category='roles') AS roles,
 count(*) FILTER(WHERE category='resources') AS resources,
 coalesce((SELECT jsonb_agg(portion ORDER BY created_at DESC,id DESC) FROM portion),'[]'::jsonb) AS items
 FROM filtered
"""


@router.get("/changes")
async def changes(
    request: Request,
    response: Response,
    user: AuditRead,
    start: AwareDatetime,
    end: AwareDatetime,
    category: Literal["members", "roles", "resources", ""] = "",
    operation: str = Query("", max_length=80),
    actor: str = Query("", max_length=100),
    target: str = Query("", max_length=100),
    member: UUID | None = None,
    page: int = Query(1, ge=1, le=1000000),
    size: int = Query(10, ge=1, le=100),
) -> dict:
    if start >= end:
        raise DomainError("INVALID_TIME_RANGE", 422)
    response.headers["Cache-Control"] = "no-store"
    async with workspace_admin(request, user) as (conn, scope):
        result = await one(
            conn,
            _CHANGES,
            **scope.model_dump(),
            start=start,
            end_time=end,
            members=MEMBERS,
            roles=ROLES,
            actions=MEMBERS + ROLES + RESOURCES,
            category=category,
            operation=operation,
            actor=actor.strip(),
            target=target.strip(),
            member=str(member) if member else "",
            size=size,
            skip=(page - 1) * size,
        )
        result["has_more"] = page * size < result["total"]
        if not result["complete"]:
            for key in ("total", "members", "roles", "resources"):
                result[key] = None
        return {**result, "operations": MEMBERS + ROLES + RESOURCES}
