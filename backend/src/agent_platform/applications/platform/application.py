"""Cross-domain platform routes that do not belong to any business application.

Only routers whose owning module already lives outside
``applications.customer_service`` are mounted here. Handlers that still carry
customer-service semantics (agents, teams, runtime, governance, memory,
approval, open platform) stay in the business registrant until they are split.
"""

from fastapi import FastAPI

from agent_platform.business_capabilities.knowledge.routes import router as knowledge_router
from agent_platform.business_capabilities.skill_library.routes import (
    router as skill_library_router,
)
from agent_platform.business_capabilities.skill_library.routes import (
    templates_router as skill_templates_router,
)
from agent_platform.core_platform.platform_services.access_control.routes import (
    router as access_control_router,
)
from agent_platform.core_platform.platform_services.identity.local_routes import (
    router as identity_router,
)
from agent_platform.core_platform.platform_services.model_gateway.management_routes import (
    router as gateway_management_router,
)
from agent_platform.core_platform.platform_services.model_gateway.routes import (
    router as model_router,
)
from agent_platform.core_platform.platform_services.monitoring.routes import (
    router as monitoring_router,
)
from agent_platform.core_platform.tool_gateway.routes import router as tool_workspace_router

from .routes.execution_credentials import router as execution_credential_router


def register_platform_routes(app: FastAPI, api_prefix: str = "/api/v1") -> None:
    """Mount every platform-owned router once, at the API root.

    ``api_prefix`` is a parameter only so an entrypoint can move the whole
    platform namespace; it is not a business prefix and carries no scope
    meaning.
    """

    # Identity, organization and access control.
    app.include_router(identity_router, prefix=api_prefix)
    app.include_router(access_control_router, prefix=api_prefix)

    # Model gateway and tool gateway.
    app.include_router(gateway_management_router, prefix=api_prefix)
    app.include_router(model_router, prefix=api_prefix)
    app.include_router(tool_workspace_router, prefix=api_prefix)
    app.include_router(execution_credential_router, prefix=api_prefix)

    # Reusable business capabilities.
    app.include_router(knowledge_router, prefix=api_prefix)
    app.include_router(skill_library_router, prefix=api_prefix)
    app.include_router(skill_templates_router, prefix=api_prefix)

    # Platform operations.
    app.include_router(monitoring_router, prefix=api_prefix)


__all__ = ["register_platform_routes"]
