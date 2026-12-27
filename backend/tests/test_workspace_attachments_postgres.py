"""Exercise the attachment lifecycle only on a disposable PostgreSQL database."""

import asyncio
import hashlib
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate, query

from agent_platform.business_capabilities.attachments import ingestion, service
from agent_platform.core_platform.platform_services.persistence.store import DomainError

migration_database = _migration_database
pytestmark = pytest.mark.postgres
PREVIOUS = "0113_assistant_roles_merge"
REVISION = "0114_workspace_attachments"


async def _exercise(url: str) -> None:
    engine = create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://"))
    aid = uuid4()
    settings = SimpleNamespace(
        tenant_id="tenant",
        knowledge_s3_bucket=None,
        knowledge_s3_endpoint=None,
        knowledge_s3_access_key=None,
        knowledge_s3_secret_key=None,
    )
    identity = SimpleNamespace(
        tenant_id="tenant", business_id="biz", workspace_id="ws", principal_id="owner"
    )
    original = "x" * 2399 + "\u9884\u7b97" + "y" * 2400 + "\u9884\u7b97"
    raw = original.encode()
    try:
        async with engine.begin() as c:
            await c.execute(
                text("""INSERT INTO workspace_attachments
                (id,tenant_id,business_id,workspace_id,principal_id,name,size_bytes,digest,original,status)
                VALUES (:id,'tenant','biz','ws','owner','report.txt',:size,:digest,:raw,'parsing')"""),
                {
                    "id": aid,
                    "size": len(raw),
                    "digest": hashlib.sha256(raw).hexdigest(),
                    "raw": raw,
                },
            )
        async with engine.begin() as c:
            assert await ingestion.process(c, settings)
            async with engine.begin() as other:
                assert not await ingestion.process(other, settings)
        async with engine.begin() as c:
            item = await service.owned(c, identity, aid)
            assert item["status"] == "ready" and item["parts"] == 3
            for key in vars(identity):
                foreign = SimpleNamespace(**{**vars(identity), key: "other"})
                with pytest.raises(DomainError, match="attachment_not_found"):
                    await service.owned(c, foreign, aid)
                assert not (await service.list_owned(c, foreign, "", None, 0, 10))["items"]
            await c.execute(
                text("""INSERT INTO workspace_attachments
                (id,tenant_id,business_id,workspace_id,principal_id,name,size_bytes,digest,status,expires_at)
                SELECT gen_random_uuid(),tenant_id,business_id,workspace_id,principal_id,
                filename,size_bytes,digest,'failed',expiry FROM workspace_attachments
                CROSS JOIN (VALUES ('100%_a.txt',now()+interval '1 day'),
                ('expired.txt',now()-interval '1 day')) AS files(filename,expiry) WHERE id=:id"""),
                {"id": aid},
            )
            first = await service.list_owned(c, identity, "", None, 0, 1)
            second = await service.list_owned(c, identity, "", None, 1, 1)
            assert first["has_more"] and not second["has_more"]
            assert second["items"][0]["id"] == aid
            assert set(first["items"][0]) == {
                "id",
                "name",
                "size_bytes",
                "status",
                "error",
                "chars",
                "parts",
                "created_at",
                "expires_at",
            }
            assert (await service.list_owned(c, identity, "%_A", "failed", 0, 5))["items"] == first[
                "items"
            ]
            assert not (await service.list_owned(c, identity, "%", "ready", 0, 5))["items"]
            await c.execute(
                text(
                    "DELETE FROM workspace_attachments WHERE status='failed' AND tenant_id='tenant'"
                )
            )
            page = await service.read(c, aid, count=1, query="\u9884\u7b97")
            assert page["chunks"][0]["continuation"] == "\u7b97"
            assert page["next_chunk"] == 3
            chunks = (await service.read(c, aid))["chunks"]
            assert "".join(row["content"] for row in chunks) == original
            await c.execute(
                text("UPDATE workspace_attachments SET status='deleted' WHERE id=:id"), {"id": aid}
            )
            with pytest.raises(DomainError, match="attachment_not_found"):
                await service.owned(c, identity, aid)
            assert await ingestion.process(c, settings)
            assert not (await service.read(c, aid))["chunks"]
            assert not await c.scalar(
                text("SELECT count(*) FROM workspace_attachments WHERE id=:id"), {"id": aid}
            )
    finally:
        await engine.dispose()


def test_attachment_upgrade_lifecycle_and_rollback(migration_database: str) -> None:
    url = migration_database
    migrate(url, PREVIOUS)
    migrate(url, REVISION)
    asyncio.run(_exercise(url))
    migrate(url, PREVIOUS, direction="downgrade")
    for table in (
        "workspace_attachments",
        "workspace_attachment_chunks",
        "workspace_attachment_bindings",
    ):
        assert query(url, "SELECT to_regclass($1) IS NULL", table)[0][0]
    column = """SELECT EXISTS(SELECT FROM information_schema.columns WHERE table_schema=current_schema()
        AND table_name='ai_team_tasks' AND column_name='attachment_ids')"""
    assert not query(url, column)[0][0]
    migrate(url, REVISION)
    assert query(url, column)[0][0]
    asyncio.run(_exercise(url))
