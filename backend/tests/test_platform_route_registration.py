"""Platform API assembly: registration ownership, path stability, no duplicates.

The platform API is assembled once by ``applications.platform`` and must be
independent of any business registrant. These tests pin that contract without
starting the lifespan or touching a database.
"""

from pathlib import Path
from typing import Any

from fastapi import FastAPI

from agent_platform.applications.application_factory import create_app
from agent_platform.applications.business_registry import BusinessApplication, BusinessRegistry
from agent_platform.applications.customer_service.main import create_app as create_production_app
from agent_platform.applications.group.main import create_app as create_group_app

FIXTURE = Path(__file__).parent / "fixtures" / "production_routes.txt"

PLATFORM_ROOTS = (
    "/api/v1/agents",
    "/api/v1/me",
    "/api/v1/ai-teams",
    "/api/v1/tools",
    "/api/v1/knowledge-bases",
    "/api/v1/evaluation",
    "/api/v1/channels",
    "/api/v1/extensions",
    "/api/v1/observability",
    "/api/v1/auth/local",
    "/api/v1/model-gateway",
    "/api/v1/tool-workspace",
    "/api/v1/execution-credentials",
    "/api/v1/knowledge-workspace",
    "/api/v1/skills",
    "/api/v1/notifications",
)
BUSINESS_PREFIX = "/api/v1/customer-service"


def _walk(routes: Any, prefix: str = "") -> list[str]:
    rows: list[str] = []
    for route in routes:
        if type(route).__name__ == "_IncludedRouter":
            rows += _walk(route.original_router.routes, prefix + route.include_context.prefix)
            continue
        path = getattr(route, "path", None)
        if path is None:
            continue
        methods = getattr(route, "methods", None) or ()
        rows += [f"{method} {prefix}{path}" for method in sorted(methods)]
    return rows


def route_inventory(app: FastAPI) -> list[str]:
    """Return sorted ``METHOD /path`` rows for every API route of an app."""

    return sorted(
        row for row in _walk(app.routes) if row.split(" ", 1)[1].startswith(("/api/", "/openapi/"))
    )


def _paths(inventory: list[str]) -> list[str]:
    return [row.split(" ", 1)[1] for row in inventory]


def _has_root(paths: list[str], root: str) -> bool:
    return any(path == root or path.startswith(f"{root}/") for path in paths)


def test_production_route_inventory_is_unchanged():
    """Moving routers must not change a single production method+path.

    The Dockerfile runs the single-business entrypoint, so this snapshot is the
    compatibility contract for the frontend, SDKs and existing clients.
    """

    expected = FIXTURE.read_text(encoding="utf-8").splitlines()

    assert route_inventory(create_production_app()) == expected


def test_platform_routes_mount_at_the_api_root_for_every_entrypoint():
    for app in (create_production_app(), create_group_app()):
        paths = _paths(route_inventory(app))
        for root in PLATFORM_ROOTS:
            assert _has_root(paths, root), root


def test_platform_routes_are_not_mounted_under_the_business_prefix():
    paths = _paths(route_inventory(create_group_app()))
    business_roots = [BUSINESS_PREFIX + root.removeprefix("/api/v1") for root in PLATFORM_ROOTS]

    leaked = [path for path in paths if any(path.startswith(f"{root}/") for root in business_roots)]

    assert leaked == []


def test_platform_api_is_mounted_without_any_business_registration():
    """The platform must not need customer-service to expose its own API."""

    stub = BusinessRegistry(
        (BusinessApplication("stub", "Stub", "", register_routes=lambda app, api, openapi: None),)
    )

    paths = _paths(route_inventory(create_app(business_registry=stub)))
    for root in PLATFORM_ROOTS:
        assert _has_root(paths, root), root


def test_no_duplicate_method_and_path_in_any_entrypoint():
    for app in (create_production_app(), create_group_app()):
        inventory = route_inventory(app)
        assert len(inventory) == len(set(inventory))


def test_group_entrypoint_keeps_only_customer_routes_under_the_business_prefix():
    paths = _paths(route_inventory(create_group_app()))

    assert _has_root(paths, "/api/v1/customer-service/tickets")
    assert _has_root(paths, "/api/v1/customer-service/conversations")
    assert not _has_root(paths, "/api/v1/tickets")
    assert not _has_root(paths, "/api/v1/conversations")


def test_group_entrypoint_serves_platform_capabilities_at_the_root():
    paths = _paths(route_inventory(create_group_app()))

    for root in ("/api/v1/agents", "/api/v1/ai-teams", "/api/v1/tools", "/api/v1/knowledge-bases"):
        assert _has_root(paths, root), root
