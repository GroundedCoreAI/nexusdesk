import argparse
import asyncio
import json
from uuid import UUID

from .resolver import plan
from .validator import validate


async def run(a):
    from sqlalchemy.ext.asyncio import create_async_engine

    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
    from agent_platform.extension_contracts import BusinessScope

    from .installer import install

    settings = Settings()
    scope = BusinessScope(tenant_id=settings.tenant_id, business_id=a.business, workspace_id=a.workspace)
    engine = create_async_engine(settings.database_url.get_secret_value())
    try:
        async with engine.connect() as c:
            result = await install(c, settings, scope, a.template, employees_only=a.mode == "react")
            await c.exec_driver_sql("SET CONSTRAINTS ALL IMMEDIATE")
            if a.apply:
                await c.commit()
            else:
                await c.rollback()
            return {**result, "committed": a.apply}
    finally:
        await engine.dispose()


async def run_import(a):
    """Full official resource pack import through the business services."""
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
    from agent_platform.extension_contracts import BusinessScope

    from .importer import import_all

    settings = Settings()
    scope = BusinessScope(tenant_id=settings.tenant_id, business_id=a.business, workspace_id=a.workspace)
    return await import_all(settings, scope, include_examples=not a.skip_examples)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["validate", "plan", "knowledge-plan", "audit", "install"])
    p.add_argument("--mode", choices=["react", "codex"], default="react")
    p.add_argument("--template", type=UUID)
    p.add_argument("--business", default="customer-service")
    p.add_argument("--workspace", default="default")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--skip-examples", action="store_true")
    a = p.parse_args()
    counts = validate()
    if a.action == "validate":
        out = counts
    elif a.action == "plan":
        out = plan(a.mode)
    elif a.action == "knowledge-plan":
        from .knowledge_loader import inventory
        out = {"libraries": inventory()}
    elif a.action == "audit":
        from .audit import audit
        out = audit()
    elif a.template:
        out = asyncio.run(run(a))
    else:
        out = asyncio.run(run_import(a))
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
