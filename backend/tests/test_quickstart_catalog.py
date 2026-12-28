"""Exercise the real bundled catalog with an isolated migration database."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import text
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.applications.resource_loader.importer import import_all
from agent_platform.core_platform.platform_services.persistence.database import create_engine
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.platform_services.storage.objects import S3Archive

migration_database = _migration_database


@pytest.mark.asyncio
async def test_local_skill_store(tmp_path):
    settings = Settings(
        _env_file=None,
        quickstart_mode=True,
        model_credential_key_file=tmp_path / "credentials" / "master.key",
    )
    archive = S3Archive(settings, profile="skill")
    assert archive.configured()
    key = "skills/local/a/b/one"
    location = await archive.put(key, b"sample")
    assert await archive.get(key, expected_bucket=location["bucket"]) == b"sample"
    with pytest.raises(DomainError, match="skill_package_too_large"):
        await archive.get(key, max_bytes=2)
    with pytest.raises(DomainError, match="skill_package_bucket_mismatch"):
        await archive.get(key, expected_bucket="other")
    await archive.delete(key)
    with pytest.raises(DomainError, match="skill_package_missing"):
        await archive.get(key)
    assert not S3Archive(settings, profile="knowledge").configured()
    assert not S3Archive(
        settings.model_copy(update={"quickstart_mode": False}), profile="skill"
    ).configured()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_catalog_startup_preserves_user_edits(migration_database, tmp_path):
    await asyncio.to_thread(migrate, migration_database, "head")
    settings = Settings(
        _env_file=None,
        api_token=str(uuid4()),
        quickstart_mode=True,
        database_url=migration_database.replace("postgresql://", "postgresql+asyncpg://"),
        model_credential_key_file=tmp_path / "credentials" / "master.key",
        embedded_worker=False,
    )
    scope = settings.assistant_profile_scope

    async def authorization_snapshot(conn):
        return [
            (await conn.execute(text(f"SELECT * FROM {table} ORDER BY 1,2,3,4"))).all()
            for table in (
                "roles",
                "role_actions",
                "role_memberships",
                "resource_grants",
                "knowledge_acl_bindings",
            )
        ]

    engine = create_engine(settings)
    try:
        async with engine.connect() as conn:
            baseline = await authorization_snapshot(conn)
        report = await import_all(settings, scope, once=True)
        assert not {k: v["failed"] for k, v in report.items() if v.get("failed")}
        assert report["skills"]["published"] and not report["skills"]["drafts"]
        assert report["employees"]["created"] and report["examples"]["applications"]
        assert report["employees"]["avatars"] == len(report["employees"]["ids"])
        assert report["teams"]["avatars"] == len(report["teams"]["ids"])
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT count(*) FROM entity_avatars")) == (
                len(report["employees"]["ids"]) + len(report["teams"]["ids"])
            )
        async with engine.begin() as conn:
            assert await authorization_snapshot(conn) == baseline
            assert await conn.scalar(
                text("SELECT bool_and((settings->>'realtime')::boolean) FROM ai_teams")
            )
            await conn.execute(
                text("UPDATE agents SET name='Edited' WHERE created_by LIKE 'seed:%'")
            )
            count = await conn.scalar(text("SELECT count(*) FROM agents"))
            # Simulate a previous seed version with one manually edited team.
            await conn.execute(
                text("""UPDATE ai_teams SET settings=jsonb_set(settings, '{realtime}', 'false')""")
            )
            await conn.execute(
                text("""UPDATE ai_teams SET revision=2, description='Custom'
                WHERE id=(SELECT id FROM ai_teams ORDER BY id LIMIT 1)""")
            )
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "UPDATE gateway_connections SET name='Edited demo' WHERE spec->>'protocol'='demo'"
                )
            )
            original_libraries = set(
                (await conn.execute(text("SELECT id FROM knowledge_bases"))).scalars()
            )
        upgraded = await import_all(settings.model_copy(update={"seed_locale": "en"}), scope)
        assert not {k: v["failed"] for k, v in upgraded.items() if v.get("failed")}
        assert upgraded["profiles"] == report["profiles"]
        async with engine.connect() as conn:
            assert (
                set((await conn.execute(text("SELECT id FROM knowledge_bases"))).scalars())
                == original_libraries
            )
            assert (
                await conn.scalar(
                    text("SELECT count(*) FROM gateway_connections WHERE name='Edited demo'")
                )
                == 1
            )
        assert upgraded["employees"]["avatars"] == 0 and upgraded["teams"]["avatars"] == 0
        assert len(upgraded["teams"]["upgraded"]) == len(report["teams"]["created"]) - 1
        assert len(upgraded["teams"]["preserved"]) == 1
        assert (await import_all(settings, scope, once=True))["catalog"]["preserved"]
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT count(*) FROM entity_avatars")) == (
                len(report["employees"]["ids"]) + len(report["teams"]["ids"])
            )
            assert (
                await conn.scalar(
                    text("""SELECT count(*) FROM ai_teams
                WHERE description='Custom' AND revision=2 AND settings->>'realtime'='false'""")
                )
                == 1
            )
            assert (
                await conn.scalar(text("SELECT count(*) FROM agents WHERE name='Edited'"))
            ) == count
            assert await authorization_snapshot(conn) == baseline
    finally:
        await engine.dispose()
