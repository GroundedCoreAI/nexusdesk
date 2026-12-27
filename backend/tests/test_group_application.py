from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from agent_platform.applications.application_factory import create_app as create_platform_app
from agent_platform.applications.business_registry import BusinessRegistry
from agent_platform.applications.customer_service.application import customer_service_application
from agent_platform.applications.group.main import create_app
from agent_platform.extension_contracts import BusinessScope, ToolExecutionContext


def mounted_entries(routes, prefix: str = "") -> list[str]:
    """Flatten FastAPI's lazy ``_IncludedRouter`` wrappers into ``METHOD path``."""

    entries: list[str] = []
    for route in routes:
        if type(route).__name__ == "_IncludedRouter":
            nested = route.include_context.prefix or ""
            entries.extend(mounted_entries(route.original_router.routes, prefix + nested))
        elif isinstance(route, APIRoute):
            entries.extend(f"{method} {prefix}{route.path}" for method in sorted(route.methods))
    return entries


def test_group_entrypoint_lists_registered_businesses():
    client = TestClient(create_app())

    response = client.get("/api/v1/businesses")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": "customer-service",
            "name": "Customer Service",
            "route_prefix": "/customer-service",
        },
        {"id": "itsm", "name": "ITSM", "route_prefix": "/itsm"},
    ]


def test_group_entrypoint_mounts_customer_service_under_business_prefix():
    client = TestClient(create_app())

    response = client.get("/api/v1/customer-service/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": client.app.version}


def test_group_entrypoint_mounts_itsm_under_a_second_business_prefix():
    client = TestClient(create_app())

    response = client.get("/api/v1/itsm/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "business_id": "itsm"}


def test_group_entrypoint_does_not_claim_legacy_business_root():
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 404


def test_business_registry_resolves_longest_business_prefix():
    registry = BusinessRegistry((customer_service_application("/customer-service"),))

    assert (
        registry.resolve_business_id("/api/v1/customer-service/conversations") == "customer-service"
    )
    assert registry.resolve_business_id("/api/v1/model-gateway/profiles") is None


def test_group_entrypoint_separates_platform_from_business_surface():
    """Platform endpoints mount at the root prefix, business ones under theirs."""

    paths = set(create_app().openapi()["paths"])

    assert "/api/v1/agents" in paths
    assert "/api/v1/knowledge-bases" in paths
    assert "/api/v1/notifications" in paths
    assert "/api/v1/execution-credentials" in paths
    assert "/api/v1/customer-service/conversations" in paths
    assert "/api/v1/customer-service/agents" not in paths
    assert "/api/v1/customer-service/notifications" not in paths
    assert "/api/v1/customer-service/execution-credentials" not in paths
    assert "/api/v1/conversations" not in paths


def test_platform_surface_mounts_without_any_business():
    """The platform surface is owned by the composition root, not a business."""

    paths = create_platform_app(business_registry=BusinessRegistry(())).openapi()["paths"]

    assert "/api/v1/agents" in paths
    assert "/api/v1/businesses" in paths
    assert not any(path.startswith("/api/v1/customer-service") for path in paths)


def test_platform_surface_mounts_each_operation_once():
    entries = mounted_entries(create_app().routes)

    assert entries.count("GET /api/v1/agents") == 1
    assert entries.count("POST /api/v1/agents") == 1
    assert entries.count("GET /api/v1/knowledge-bases") == 1
    assert entries.count("GET /api/v1/notifications") == 1
    assert entries.count("GET /api/v1/execution-credentials") == 1


def test_business_scope_is_optional_beyond_the_existing_tenant_boundary():
    scope = BusinessScope(
        tenant_id="tenant-a",
        business_id="customer-service",
        workspace_id="support-default",
    )
    context = ToolExecutionContext(
        tenant_id=scope.tenant_id,
        business_id=scope.business_id,
        workspace_id=scope.workspace_id,
        source="application",
    )

    assert context.business_id == "customer-service"
    assert context.workspace_id == "support-default"
