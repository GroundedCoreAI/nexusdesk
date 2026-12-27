import re
from collections.abc import Iterable
from pathlib import Path

from fastapi import APIRouter
from fastapi.routing import APIRoute

from agent_platform.applications.platform_runtime.api import routes as platform_routes
from agent_platform.business_capabilities.knowledge import routes as workspace
from agent_platform.business_capabilities.open_platform import routes as open_platform

INVENTORY = (
    Path(__file__).resolve().parents[2]
    / "docs/requirement/authorization/phase-2-knowledge-acl/content-entrypoint-inventory.md"
)


def knowledge_endpoints(label: str, routes: Iterable[object]) -> set[str]:
    return {
        f"{label} {method} {route.path} {route.endpoint.__name__}"
        for route in routes
        if isinstance(route, APIRoute)
        and (
            label == "workspace"
            or re.search(r"/knowledge(?:[-/]|$)", route.path)
            or route.path.startswith("/documents/")
        )
        for method in route.methods
    }


def documented_endpoints() -> set[str]:
    inventory = INVENTORY.read_text(encoding="utf-8")
    return set(
        re.findall(
            r"^\| `((?:workspace|platform|open-public|open-management) [^`]+)` \|",
            inventory,
            re.MULTILINE,
        )
    )


def test_knowledge_content_entrypoint_inventory_matches_registered_routes():
    registered = set()
    for label, router in {
        "workspace": workspace.router,
        "platform": platform_routes.router,
        "open-public": open_platform.public,
        "open-management": open_platform.management,
    }.items():
        registered.update(knowledge_endpoints(label, router.routes))

    documented = documented_endpoints()
    assert registered - documented == set(), "Registered Knowledge routes missing from inventory"
    assert documented - registered == set(), "Inventory contains unregistered Knowledge routes"


def test_knowledge_content_entrypoint_inventory_detects_new_workspace_route():
    extra = APIRouter(prefix=workspace.router.prefix)

    @extra.get("/documents/{did}/new-export")
    async def new_export(did: str) -> dict[str, str]:
        return {"id": did}

    assert knowledge_endpoints("workspace", extra.routes) - documented_endpoints() == {
        "workspace GET /knowledge-workspace/documents/{did}/new-export new_export"
    }
