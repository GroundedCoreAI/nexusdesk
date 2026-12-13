"""Server-owned offline contract and current release lookup for the reviewed query."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.resources import QUERY_RESOURCES
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.extension_contracts import BusinessScope

from .models import SkillDefinition, SkillDependencies, definition_digest


def _is_ticket_query_target(
    skill_key: str, scope: BusinessScope, approved_scope: BusinessScope | None
) -> bool:
    return (
        skill_key == "ticket-lookup-query"
        and scope == approved_scope
        and scope.business_id == "customer-service"
        and scope.workspace_id is not None
    )


def matches_ticket_query_contract(
    skill_key: str,
    definition: SkillDefinition,
    scope: BusinessScope,
    approved_scope: BusinessScope | None,
) -> bool:
    reviewed = QUERY_RESOURCES.get(("customer-service", "ticket_lookup"))
    return (
        _is_ticket_query_target(skill_key, scope, approved_scope)
        and reviewed is not None
        and reviewed.resource_id == "tool:customer.ticket.lookup"
        and reviewed.version == "v1"
        and reviewed.enabled
        and definition.type == "query"
        and definition.trigger == "agent_auto"
        and definition.dependencies == SkillDependencies(tool_names=["ticket_lookup"])
        and len(definition.parameters) == 1
        and definition.parameters[0].name == "ticket_id"
        and definition.parameters[0].type == "string"
        and definition.parameters[0].required
        and definition.parameters[0].default is None
        and definition.output.format == "json"
        and not definition.runtime.confirmation_required
        and definition.runtime.error_behavior == "fail"
    )


async def resolve_ticket_query_version(
    connection: AsyncConnection,
    scope: BusinessScope,
    approved_scope: BusinessScope | None,
    skill_key: str,
    version: int | None,
) -> dict[str, Any]:
    if not _is_ticket_query_target(skill_key, scope, approved_scope):
        raise DomainError("SKILL_NOT_READY", 404)
    row = await one(
        connection,
        """SELECT v.*,s.name AS skill_name
           FROM skills s
           JOIN skill_versions v ON v.skill_id=s.id AND v.version=s.published_version
             AND v.tenant_id=s.tenant_id AND v.business_id=s.business_id
             AND v.workspace_id=s.workspace_id
           WHERE s.tenant_id=:tenant_id AND s.business_id=:business_id
             AND s.workspace_id=:workspace_id AND s.skill_key=:skill_key
             AND s.status <> 'archived'
           FOR SHARE OF s""",
        **scope.model_dump(),
        skill_key=skill_key,
    )
    if row is None:
        raise DomainError("SKILL_NOT_READY", 404)
    try:
        definition = SkillDefinition.model_validate(row["definition"]).validate_for_release()
    except ValueError:
        raise DomainError("SKILL_NOT_READY", 404) from None
    if (
        not matches_ticket_query_contract(skill_key, definition, scope, approved_scope)
        or definition_digest(definition) != row["definition_digest"]
    ):
        raise DomainError("SKILL_NOT_READY", 404)
    if version is not None and row["version"] != version:
        raise DomainError("RESOURCE_VERSION_MISMATCH", 409)
    return row
