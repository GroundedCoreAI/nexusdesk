"""Reviewed Phase 0 query resources and their existing permission requirements."""

import re
from dataclasses import dataclass
from types import MappingProxyType

from agent_platform.core_platform.platform_services.persistence.store import DomainError

RESOURCE_KEY = re.compile(r"tool:[a-z0-9_-]+(?:\.[a-z0-9_-]+)+")


@dataclass(frozen=True, slots=True)
class QueryResource:
    resource_id: str
    permission: str
    version: str = "v1"
    enabled: bool = True


QUERY_RESOURCES = MappingProxyType(
    {
        ("customer-service", "ticket_lookup"): QueryResource(
            "tool:customer.ticket.lookup", "ticket.read"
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
