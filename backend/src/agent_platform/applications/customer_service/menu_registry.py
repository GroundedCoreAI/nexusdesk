"""Application-owned console leaves. Group headings and placeholders are not resources."""

from dataclasses import replace
from typing import TYPE_CHECKING

from agent_platform.applications.customer_service.translations import messages
from agent_platform.core_platform.authorization.menu_access import MenuLeaf
from agent_platform.core_platform.platform_services.i18n import Locale

if TYPE_CHECKING:
    from agent_platform.applications.platform_runtime.runtime_composition import RuntimeServices

BUILTINS = (
    MenuLeaf("enterprise", "enterprise", messages.text("enterprise_dashboard")),
    MenuLeaf(
        "overview",
        "customer-service",
        messages.text("dashboard"),
        permissions=("observability.read", "conversation.read"),
    ),
    MenuLeaf(
        "conversations",
        "customer-service",
        messages.text("conversation_workspace"),
        permissions=("conversation.read",),
    ),
    MenuLeaf(
        "tickets",
        "customer-service",
        messages.text("service_tickets"),
        permissions=("ticket.read",),
    ),
    MenuLeaf(
        "business-analytics",
        "customer-service",
        messages.text("analytics"),
        permissions=("conversation.read", "metric.read"),
    ),
    MenuLeaf(
        "memory", "customer-service", messages.text("customers"), permissions=("memory.browse",)
    ),
    MenuLeaf(
        "service-apps",
        "service-policy",
        messages.text("service_applications"),
        permissions=("application.read",),
    ),
    MenuLeaf(
        "handoff",
        "service-policy",
        messages.text("human_handoff"),
        permissions=("conversation.read",),
    ),
    MenuLeaf("employees", "ai-employees", messages.text("employees"), permissions=("agent.read",)),
    MenuLeaf("team-tasks", "tasks", messages.text("team_tasks"), permissions=("team.task.read",)),
    MenuLeaf("employee-teams", "ai-employees", messages.text("teams"), permissions=("team.read",)),
    MenuLeaf("skills", "resources", messages.text("skill_library"), permissions=("skill.read",)),
    MenuLeaf("knowledge", "resources", messages.text("knowledge_bases")),
    MenuLeaf("tools", "resources", messages.text("connector_center"), permissions=("tool.read",)),
    MenuLeaf("models", "resources", messages.text("model_gateway"), permissions=("model.read",)),
    MenuLeaf(
        "evaluation",
        "operations",
        messages.text("quality_evaluation"),
        permissions=("evaluation.read",),
    ),
    MenuLeaf(
        "observability",
        "operations",
        messages.text("monitoring_and_audit"),
        permissions=("observability.read",),
    ),
    MenuLeaf(
        "open-platform",
        "platform",
        messages.text("open_platform"),
        permissions=("open-platform.read",),
    ),
    MenuLeaf("access", "system", messages.text("access_and_policies")),
    MenuLeaf(
        "workspace-authorization", "system", "workspaceAuthorization.management", recovery=True
    ),
    MenuLeaf("system-settings", "system", "systemSettings.title", admin_only_default=True),
    MenuLeaf(
        "extensions", "system", messages.text("plugins_and_extensions"), admin_only_default=True
    ),
    MenuLeaf("security", "system", messages.text("sessions_and_security")),
)


# Only the reviewed owner may contribute requirements to a built-in route.
# The registry already enforces unique navigation IDs across extensions.
_BUILTIN_OWNERS = {"knowledge": "knowledge", "tickets": "customer-service"}
_RESERVED = {leaf.id for leaf in BUILTINS} | {
    "agents",
    "channels",
    "login",
    "members",
    "roles",
    "authorization-check",
    "finance",
    "sales",
    "development",
}


def valid_menu_identity(owner: str, item_id: str, path: str) -> bool:
    if item_id in _BUILTIN_OWNERS:
        return _BUILTIN_OWNERS[item_id] == owner and path == f"/{item_id}"
    root = path.strip("/").split("/", 1)[0]
    return item_id not in _RESERVED and (root not in _RESERVED or path.startswith("/extensions/"))


def menu_registry(runtime: "RuntimeServices", *, locale: Locale = "zh-CN") -> tuple[MenuLeaf, ...]:
    # A missing contribution must not remove mandatory checks from a built-in.
    leaves = {
        leaf.id: replace(
            leaf,
            label_key=messages.localize(leaf.label_key, locale),
            enabled=leaf.id not in _BUILTIN_OWNERS,
        )
        for leaf in BUILTINS
    }
    for manifest in runtime.ui_extensions.list():
        routes = {route.path: route for route in manifest.routes}
        for item in manifest.navigation:
            route = routes.get(item.path)
            if not route or not valid_menu_identity(manifest.extension_id, item.id, item.path):
                continue
            capabilities = {
                manifest.extension_id,
                item.required_capability,
                route.required_capability,
            }
            leaf = leaves.get(item.id) or MenuLeaf(
                item.id, "tasks", item.label_key, extension_id=manifest.extension_id
            )
            leaves[item.id] = replace(
                leaf,
                enabled=all(runtime.extensions.is_enabled(key) for key in capabilities if key),
                permissions=tuple(
                    dict.fromkeys(
                        leaf.permissions + item.required_permissions + route.required_permissions
                    )
                ),
            )
    return tuple(leaves.values())
