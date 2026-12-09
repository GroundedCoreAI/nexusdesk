"""Layer boundaries for the platform API assembly.

These constraints keep the decoupling from regressing: the platform layer must
never depend on a business application, a reusable capability must not import
the application assembly, and business prefixes must not shadow platform roots.
"""

import ast
from pathlib import Path

from agent_platform.applications.group.business_registry import default_business_registry

SRC = Path(__file__).parents[1] / "src" / "agent_platform"
PLATFORM = SRC / "applications" / "platform"
CAPABILITIES = SRC / "business_capabilities"

RESERVED_ROOT_SEGMENTS = frozenset(
    {
        "agents",
        "ai-teams",
        "auth",
        "businesses",
        "channels",
        "evaluation",
        "execution-credentials",
        "extensions",
        "knowledge-bases",
        "knowledge-jobs",
        "knowledge-workspace",
        "me",
        "members",
        "model-gateway",
        "notifications",
        "observability",
        "open-platform",
        "permissions",
        "roles",
        "sessions",
        "skills",
        "tool-workspace",
        "tools",
    }
)


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
    return modules


def test_platform_layer_never_imports_a_business_application():
    offenders = sorted(
        str(path.relative_to(SRC))
        for path in PLATFORM.rglob("*.py")
        if any(
            module.startswith("agent_platform.applications.customer_service")
            for module in imported_modules(path)
        )
    )

    assert offenders == []


def test_capabilities_never_import_the_application_assembly():
    allowed = "agent_platform.applications.platform_runtime"
    offenders = sorted(
        str(path.relative_to(SRC))
        for path in CAPABILITIES.rglob("*.py")
        if any(
            module.startswith(
                ("agent_platform.applications.customer_service", "agent_platform.applications.platform.")
            )
            for module in imported_modules(path) - {allowed}
        )
    )

    assert offenders == []


def test_business_prefixes_do_not_shadow_platform_root_namespaces():
    shadowing = [
        application.route_prefix.strip("/").split("/")[0]
        for application in default_business_registry().all()
        if application.route_prefix.strip("/").split("/")[0] in RESERVED_ROOT_SEGMENTS
    ]

    assert shadowing == []
