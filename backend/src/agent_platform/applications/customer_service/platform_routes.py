"""Aggregated customer-service HTTP surface.

Customer-service owns only its domain routes now; the capability modules that
used to live here are mounted by ``applications.platform.register_platform_routes``
at the API root. This module keeps the historical business-prefix surface and
the channel ingress router used by the entrypoints.
"""

from fastapi import APIRouter

from agent_platform.applications.customer_service import customer_routes
from agent_platform.applications.platform.routes.ingress import ingress

router = APIRouter()

router.include_router(customer_routes.router)

__all__ = ["ingress", "router"]
