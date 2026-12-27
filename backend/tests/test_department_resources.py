import asyncio
from pathlib import Path

import pytest
from sqlalchemy import text
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.applications.resource_loader.departments import (
    department_names,
    install_departments,
)
from agent_platform.extension_contracts import BusinessScope

migration_database = _migration_database


def test_invalid_department_resource(tmp_path: Path) -> None:
    folder = tmp_path / "official" / "departments"
    folder.mkdir(parents=True)
    (folder / "defaults.json").write_text('["Sales", " sales "]', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        department_names(tmp_path)


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_tenant_department_defaults(migration_database: str) -> None:
    names = department_names()
    assert len(names) == 8
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    scope = BusinessScope(tenant_id="local", business_id="customer-service", workspace_id="default")
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    """INSERT INTO local_departments
                (tenant_id,id,name,normalized_name,revision)
                VALUES ('local',gen_random_uuid(),:name,:name,0)"""
                ),
                {"name": names[0]},
            )
            result = await install_departments(conn, scope, names)
            assert result == {"created": names[1:], "preserved": names[:1]}
            await conn.execute(
                text(
                    "UPDATE local_departments SET retired_at=now() WHERE tenant_id='local' AND name=:name"
                ),
                {"name": names[1]},
            )
        async with engine.begin() as conn:
            other = scope.model_copy(update={"workspace_id": "other"})
            assert await install_departments(conn, other, names) == {"already_installed": True}
            assert (
                await conn.scalar(
                    text(
                        "SELECT count(*) FROM local_departments WHERE tenant_id='local' AND retired_at IS NULL"
                    )
                )
                == 7
            )
    finally:
        await engine.dispose()
