"""Reviewed Phase 0 query resources and their existing permission requirements."""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class QueryResource:
    resource_id: str
    permission: str


QUERY_RESOURCES = MappingProxyType(
    {
        ("customer-service", "ticket_lookup"): QueryResource(
            "tool:customer.ticket.lookup", "ticket.read"
        ),
    }
)
