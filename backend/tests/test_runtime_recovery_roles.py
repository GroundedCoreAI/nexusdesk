"""M4 execution ownership with the same settings in auxiliary and executor roles."""

import ast
import asyncio
import os
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from agent_platform.applications.customer_service.runtime_composition import runtime_services
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


def test_execution_ownership_is_explicit() -> None:
    root = Path(__file__).resolve().parents[1] / "src/agent_platform/applications"
    for path, expected in {
        "worker/knowledge.py": None,
        "worker/memory.py": None,
        "worker/channel.py": None,
        "resource_loader/importer.py": None,
        "worker/__main__.py": "True",
        "application_factory.py": "settings.embedded_worker",
    }.items():
        tree = ast.parse((root / path).read_text(encoding="utf-8"))
        calls = [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "runtime_services"
        ]
        assert len(calls) == 1, path
        args = {kw.arg: ast.unparse(kw.value) for kw in calls[0].keywords}
        assert args.get("manage_execution") == expected, path


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_auxiliary_worker_cannot_supervise_shared_host(tmp_path: Path) -> None:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires migrated PostgreSQL")
    host_id = f"shared-{uuid4().hex[:12]}"
    settings = Settings(
        _env_file=None,
        database_url=url,
        tenant_id=f"test-{uuid4()}",
        embedded_worker=True,
        execution_runtime_host_id=host_id,
        execution_workdir_root=tmp_path,
        model_backend="demo",
    )
    async with runtime_services(settings, manage_execution=True) as owner:
        assert owner.execution_runtime is not None
        async with runtime_services(settings) as auxiliary:
            assert auxiliary.execution_runtime is None
            async with owner.repository.engine.connect() as conn:
                boots = (
                    (
                        await conn.execute(
                            text("""SELECT host_instance_id FROM runtime_host_instances
                    WHERE host_id=:host"""),
                            {"host": host_id},
                        )
                    )
                    .scalars()
                    .all()
                )
            assert boots == [owner.execution_runtime.registry.host_instance_id]
            assert any(
                t.get_name() == "execution-runtime-heartbeat" and not t.done()
                for t in asyncio.all_tasks()
            )
