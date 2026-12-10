"""Customer-service business registration for unified platform entrypoints."""

from fastapi import FastAPI

from agent_platform.applications.business_registry import BusinessApplication
from agent_platform.applications.platform_runtime.api.routes import ingress
from agent_platform.applications.platform_runtime.api.routes import router as platform_router
from agent_platform.business_capabilities.approval.routes import router as approval_router
from agent_platform.business_capabilities.customer_service.service_apps.routes import (
    router as service_app_router,
)
from agent_platform.business_capabilities.knowledge.routes import router as knowledge_router
from agent_platform.business_capabilities.memory.routes import router as memory_router
from agent_platform.business_capabilities.open_platform.routes import management as open_management
from agent_platform.business_capabilities.open_platform.routes import public as open_public
from agent_platform.business_capabilities.skill_library.routes import (
    router as skill_library_router,
)
from agent_platform.business_capabilities.skill_library.routes import (
    templates_router as skill_templates_router,
)
from agent_platform.core_platform.platform_services.monitoring.routes import (
    router as notifications_router,
)

from .customer_routes import router as customer_router
from .execution_credential_routes import router as execution_credential_router
from .governance_routes import router as governance_router
from .grant_routes import router as grant_router
from .metric_routes import router as metric_router
from .routes import router
from .runtime_routes import router as runtime_router
from .trusted_extensions import register_trusted_external_bindings


def register_platform_routes(
    app: FastAPI,
    api_prefix: str,
    openapi_prefix: str,
) -> None:
    """Mount the platform-runtime surface shared by every business.

    These endpoints operate on service groups assembled once per process, so
    they belong at the platform prefix rather than under a business prefix.
    """

    app.include_router(platform_router, prefix=api_prefix)
    app.include_router(ingress, prefix=api_prefix)


def register_customer_service_routes(
    app: FastAPI,
    api_prefix: str,
    openapi_prefix: str,
) -> None:
    """Mount the customer-service API under the supplied business prefixes."""

    app.include_router(router, prefix=api_prefix)
    app.include_router(customer_router, prefix=api_prefix)
    app.include_router(grant_router, prefix=api_prefix)
    app.include_router(governance_router, prefix=api_prefix)
    app.include_router(metric_router, prefix=api_prefix)
    app.include_router(knowledge_router, prefix=api_prefix)
    app.include_router(skill_library_router, prefix=api_prefix)
    app.include_router(skill_templates_router, prefix=api_prefix)
    app.include_router(runtime_router, prefix=api_prefix)
    app.include_router(execution_credential_router, prefix=api_prefix)
    app.include_router(memory_router, prefix=api_prefix)
    app.include_router(approval_router, prefix=api_prefix)
    app.include_router(service_app_router, prefix=api_prefix)
    app.include_router(notifications_router, prefix=api_prefix)
    app.include_router(open_management, prefix=api_prefix)
    app.include_router(open_public, prefix=openapi_prefix)

    from agent_platform.business_capabilities.open_platform.enterprise_routes import (
        hosted as hosted_public,
    )
    from agent_platform.business_capabilities.open_platform.enterprise_routes import (
        management as enterprise_management,
    )
    from agent_platform.business_capabilities.open_platform.enterprise_routes import (
        public as sso_public,
    )
    from agent_platform.business_capabilities.open_platform.enterprise_routes import (
        tokens as chat_tokens,
    )

    app.include_router(enterprise_management, prefix=api_prefix)
    app.include_router(sso_public, prefix=api_prefix)
    app.include_router(chat_tokens, prefix=openapi_prefix)
    app.include_router(hosted_public, prefix=api_prefix)


def customer_service_application(route_prefix: str = "") -> BusinessApplication:
    """Return the customer-service definition for a legacy or group entrypoint."""

    return BusinessApplication(
        business_id="customer-service",
        name="Customer Service",
        route_prefix=route_prefix,
        register_routes=register_customer_service_routes,
        register_platform_routes=register_platform_routes,
        trusted_extension_binder=register_trusted_external_bindings,
    )


__all__ = [
    "customer_service_application",
    "register_customer_service_routes",
    "register_platform_routes",
]
