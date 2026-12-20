"""Reviewed Phase 0 query resources and their existing permission requirements."""

import re
from dataclasses import dataclass
from types import MappingProxyType

from agent_platform.core_platform.platform_services.persistence.store import DomainError

RESOURCE_KEY = re.compile(r"tool:[a-z0-9_-]+(?:\.[a-z0-9_-]+)+")
KNOWLEDGE_QUERY_RESOURCE = "tool:knowledge.search"
BUILTIN_CONNECTOR_ID = "platform-builtin"
BUILTIN_CONNECTOR_RESOURCE = f"connector:{BUILTIN_CONNECTOR_ID}"
CONNECTOR_VERSION = "v1"
MENU_VERSION = "v1"


@dataclass(frozen=True, slots=True)
class QueryResource:
    resource_id: str
    permission: str
    version: str = "v1"
    enabled: bool = True
    enforce_only: bool = False
    connector_resource: str | None = None


QUERY_RESOURCES = MappingProxyType(
    {
        ("skill-library", "sandbox_calculate"): QueryResource(
            "tool:skill.calculate", "skill.test", enforce_only=True
        ),
        ("customer-service", "ticket_lookup"): QueryResource(
            "tool:customer.ticket.lookup",
            "ticket.read",
            connector_resource=BUILTIN_CONNECTOR_RESOURCE,
        ),
        ("knowledge", "knowledge_search"): QueryResource(
            KNOWLEDGE_QUERY_RESOURCE,
            "knowledge.read",
            enforce_only=True,
            connector_resource=BUILTIN_CONNECTOR_RESOURCE,
        ),
    }
)


def resolve_query_resource(key: str, version: str) -> QueryResource:
    if not RESOURCE_KEY.fullmatch(key):
        raise DomainError("RESOURCE_KEY_INVALID", 400)
    matches = [resource for resource in QUERY_RESOURCES.values() if resource.resource_id == key]
    if not matches:
        raise DomainError("RESOURCE_UNAVAILABLE", 403)
    if len(matches) != 1:
        raise DomainError("RESOURCE_KEY_AMBIGUOUS", 403)
    if not matches[0].enabled:
        raise DomainError("RESOURCE_UNAVAILABLE", 403)
    if matches[0].version != version:
        raise DomainError("RESOURCE_VERSION_MISMATCH", 403)
    return matches[0]


def reviewed_connectors() -> set[str]:
    return {
        tool.connector_resource
        for tool in QUERY_RESOURCES.values()
        if tool.enabled and tool.connector_resource is not None
    }
