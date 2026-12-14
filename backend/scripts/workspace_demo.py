"""Manual workspace CLI. See scripts/fixtures/workspace_cli_cases.zh-CN.md."""

import argparse
import asyncio
import json
import os
from uuid import UUID

import httpx
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.applications.workspace_demo import Conflict, dispatch, install, load
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["plan", "seed", "cleanup", "run"], nargs="?", default="plan"
    )
    parser.add_argument("--workspace", default="default")
    parser.add_argument("--template", type=UUID, help="Published Codex CLI employee ID")
    parser.add_argument("--version", help="Allowed CLI version with WORKSPACE_DEMO_CREDENTIAL_REF")
    parser.add_argument("--case", choices=list(load()[2]))
    parser.add_argument(
        "--batch", default="first", help="Reuse for retries; change for a new execution"
    )
    parser.add_argument(
        "--apply", action="store_true", help="Commit changes or dispatch the selected case"
    )
    args = parser.parse_args()
    if args.action == "plan":
        people, groups, cases = load()
        return {
            "employees": len(people),
            "teams": [g["identifier"] for g in groups.values()],
            "cases": list(cases),
        }
    if args.action == "run":
        token = os.getenv("WORKSPACE_DEMO_TOKEN")
        url = httpx.URL(os.getenv("WORKSPACE_DEMO_API", "http://127.0.0.1:8000/api/v1/"))
        if not token or not args.case or not args.batch:
            parser.error("run requires WORKSPACE_DEMO_TOKEN, --case and a non-empty batch")
        if url.scheme != "https" and not (
            url.scheme == "http" and url.host in {"127.0.0.1", "localhost", "::1"}
        ):
            parser.error("Use HTTPS or loopback HTTP")
        async with httpx.AsyncClient(
            base_url=url,
            headers={"Authorization": "Bearer " + token, "X-Workspace-ID": args.workspace},
            timeout=60,
            trust_env=False,
        ) as client:
            return await dispatch(client, args.case, args.batch, args.apply)
    settings = Settings()
    scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id=args.workspace
    )
    codex = None
    if args.action == "seed":
        if bool(args.template) == bool(args.version):
            parser.error("seed requires either --template or --version")
        if args.version:
            ref = os.getenv("WORKSPACE_DEMO_CREDENTIAL_REF")
            if not ref:
                parser.error("Missing WORKSPACE_DEMO_CREDENTIAL_REF")
            codex = {"version": args.version, "credential_ref": str(UUID(ref))}
    engine = create_async_engine(settings.database_url.get_secret_value())
    try:
        async with engine.connect() as c:
            result = await install(
                c,
                settings,
                scope,
                template=args.template,
                codex=codex,
                cleanup=args.action == "cleanup",
            )
            await c.exec_driver_sql("SET CONSTRAINTS ALL IMMEDIATE")
            if args.apply:
                await c.commit()
            else:
                await c.rollback()
            return {
                "action": args.action,
                "tenant": scope.tenant_id,
                "workspace": scope.workspace_id,
                "committed": args.apply,
                **result,
            }
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        print(json.dumps(asyncio.run(main()), ensure_ascii=False))
    except (Conflict, DomainError) as exc:
        raise SystemExit(str(exc)) from None
    except httpx.HTTPStatusError as exc:
        raise SystemExit(f"API rejected operation: HTTP {exc.response.status_code}") from None
    except (ValidationError, ValueError, SQLAlchemyError, httpx.HTTPError, KeyError) as exc:
        raise SystemExit(f"Check configuration, database and API: {type(exc).__name__}") from None
