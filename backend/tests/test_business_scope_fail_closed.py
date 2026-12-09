"""Business scope is resolved explicitly and fails closed.

Covers the three legal sources (mounted prefix, ``X-Business-ID`` header, a
single-business registry default) and the removed implicit default that used to
map every unknown request to the customer-service scope.
"""

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from agent_platform.applications.application_factory import create_app
from agent_platform.applications.business_registry import BusinessApplication, BusinessRegistry
from agent_platform.applications.customer_service.application import customer_service_application
from agent_platform.applications.group.business_registry import default_business_registry
from agent_platform.core_platform.platform_services.identity.access import _validate_business_scope
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    DEFAULT_BUSINESS_ID,
    ScopeError,
    resolve_scope,
    scope_predicate,
)
from agent_platform.extension_contracts import BusinessScope

TENANT = "tenant-scope"


def _app_with_probes(registry: BusinessRegistry):
    app = create_app(business_registry=registry)

    async def scope_of(request: Request):
        scope = request.state.business_scope
        return {"business_id": scope.business_id, "workspace_id": scope.workspace_id}

    app.add_api_route("/api/v1/_scope_probe", scope_of, methods=["GET"], include_in_schema=False)
    app.add_api_route(
        "/api/v1/customer-service/_scope_probe",
        scope_of,
        methods=["GET"],
        include_in_schema=False,
    )
    return app


def _single_business() -> BusinessRegistry:
    return BusinessRegistry((customer_service_application(),))


def test_single_business_registry_declares_its_default_business():
    registry = _single_business()

    assert registry.default_business_id == "customer-service"
    assert registry.resolve_business_id("/api/v1/anything") == "customer-service"


def test_multi_business_registry_never_claims_root_paths():
    registry = default_business_registry()

    assert registry.default_business_id is None
    assert registry.resolve_business_id("/api/v1/agents") is None


def test_root_request_without_a_business_stays_unscoped_in_a_multi_business_app():
    client = TestClient(_app_with_probes(default_business_registry()))

    body = client.get("/api/v1/_scope_probe").json()

    assert body["business_id"] is None


def test_explicit_header_names_the_business_for_platform_routes():
    client = TestClient(_app_with_probes(default_business_registry()))

    body = client.get("/api/v1/_scope_probe", headers={"X-Business-ID": "finance"}).json()

    assert body["business_id"] == "finance"


def test_mounted_business_prefix_wins_over_the_header():
    client = TestClient(_app_with_probes(default_business_registry()))

    body = client.get(
        "/api/v1/customer-service/_scope_probe", headers={"X-Business-ID": "finance"}
    ).json()

    assert body["business_id"] == "customer-service"


def test_malformed_business_header_is_rejected():
    client = TestClient(_app_with_probes(default_business_registry()))

    response = client.get("/api/v1/_scope_probe", headers={"X-Business-ID": "not a business"})

    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_business_scope"}


def test_bound_scope_without_a_business_fails_closed():
    scope = BusinessScope(tenant_id=TENANT, business_id=None, workspace_id="default")

    with pytest.raises(ScopeError) as error:
        resolve_scope(TENANT, scope)

    assert error.value.code == "business_scope_required"


def test_callers_outside_a_request_keep_the_explicit_compatibility_scope():
    scope = resolve_scope(TENANT)

    assert scope.business_id == DEFAULT_BUSINESS_ID
    assert scope.workspace_id == "default"


def test_workspace_without_a_business_is_rejected_before_handler_execution():
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(scope_catalog=None)),
        state=SimpleNamespace(
            business_scope=BusinessScope(tenant_id=TENANT, business_id=None, workspace_id="default")
        ),
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(_validate_business_scope(request))

    assert error.value.status_code == 403
    assert error.value.detail == "business_scope_required"


def test_stub_registry_keeps_platform_api_without_any_business():
    stub = BusinessRegistry(
        (BusinessApplication("stub", "Stub", "/stub", lambda app, api, openapi: None),)
    )

    assert stub.default_business_id is None


def test_sql_scope_predicate_without_a_business_is_rejected():
    scope = BusinessScope(tenant_id=TENANT, business_id=None, workspace_id="default")

    with pytest.raises(ScopeError) as error:
        scope_predicate(scope)

    assert error.value.code == "business_scope_required"
