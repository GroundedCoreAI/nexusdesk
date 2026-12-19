"""Application-owned console leaves. Group headings and placeholders are not resources."""

from dataclasses import replace
from typing import TYPE_CHECKING

from agent_platform.core_platform.authorization.menu_access import MenuLeaf

if TYPE_CHECKING:
    from agent_platform.applications.platform_runtime.runtime_composition import RuntimeServices

BUILTINS = (
    MenuLeaf("enterprise", "enterprise", "企业总工作台"),
    MenuLeaf(
        "overview",
        "customer-service",
        "工作台",
        permissions=("observability.read", "conversation.read"),
    ),
    MenuLeaf("conversations", "customer-service", "会话工作台", permissions=("conversation.read",)),
    MenuLeaf("tickets", "customer-service", "服务工单", permissions=("ticket.read",)),
    MenuLeaf(
        "business-analytics",
        "customer-service",
        "数据分析",
        permissions=("conversation.read", "metric.read"),
    ),
    MenuLeaf("memory", "customer-service", "客户管理", permissions=("memory.browse",)),
    MenuLeaf("service-apps", "service-policy", "服务应用", permissions=("application.read",)),
    MenuLeaf("handoff", "service-policy", "人工协同", permissions=("conversation.read",)),
    MenuLeaf("employees", "ai-employees", "员工管理", permissions=("agent.read",)),
    MenuLeaf("team-tasks", "tasks", "团队任务", permissions=("team.task.read",)),
    MenuLeaf("employee-teams", "ai-employees", "团队管理", permissions=("team.read",)),
    MenuLeaf("skills", "resources", "Skill 能力库", permissions=("skill.read",)),
    MenuLeaf("knowledge", "resources", "知识库"),
    MenuLeaf("tools", "resources", "连接器中心", permissions=("tool.read",)),
    MenuLeaf("models", "resources", "模型网关", permissions=("model.read",)),
    MenuLeaf("evaluation", "operations", "质量评估", permissions=("evaluation.read",)),
    MenuLeaf("observability", "operations", "运行监控与审计", permissions=("observability.read",)),
    MenuLeaf("open-platform", "platform", "开放平台", permissions=("open-platform.read",)),
    MenuLeaf("access", "system", "访问与策略"),
    MenuLeaf(
        "workspace-authorization", "system", "workspaceAuthorization.management", recovery=True
    ),
    MenuLeaf("system-settings", "system", "systemSettings.title", admin_only_default=True),
    MenuLeaf("extensions", "system", "插件与扩展", admin_only_default=True),
    MenuLeaf("security", "system", "会话与安全"),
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


def menu_registry(runtime: "RuntimeServices") -> tuple[MenuLeaf, ...]:
    # A missing contribution must not remove mandatory checks from a built-in.
    leaves = {leaf.id: replace(leaf, enabled=leaf.id not in _BUILTIN_OWNERS) for leaf in BUILTINS}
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
