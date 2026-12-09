"""Aggregated customer-service HTTP surface.

The capability modules live in ``applications.platform.routes``; this module
keeps the historical paths and mount order used by the entrypoints.
"""

from fastapi import APIRouter

from agent_platform.applications.customer_service import customer_routes
from agent_platform.applications.platform.routes import (
    agent_config,
    channel,
    evaluation,
    extensions,
    knowledge,
    observability,
    tool_gateway,
)
from agent_platform.applications.platform.routes.ingress import ingress

router = APIRouter()

for _module in (
    customer_routes,
    extensions,
    agent_config,
    tool_gateway,
    knowledge,
    channel,
    observability,
    evaluation,
):
    router.include_router(_module.router)

__all__ = ["ingress", "router"]
