"""Workspace links use transaction-local fixtures which shadow real relations."""

from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from sqlalchemy import text

from agent_platform.business_capabilities.conversation.service import ConversationService
from agent_platform.core_platform.platform_services.persistence.database import create_engine
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope


@pytest.mark.asyncio
async def test_workspace_links(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("Requires migrated test database")
    monkeypatch.setenv("AGENT_DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    engine = create_engine(Settings())
    cid, mid, aid = uuid4(), uuid4(), uuid4()
    scope = BusinessScope(tenant_id="t", business_id="b", workspace_id="w")
    async with engine.connect() as conn:

        @asynccontextmanager
        async def connection():
            yield conn

        class Fixture:
            begin = staticmethod(connection)
            connect = staticmethod(connection)

        service = ConversationService(Fixture())
        for table in (
            "runtime_conversations",
            "conversation_messages",
            "audit_records",
            "runtime_events",
            "runtime_runs",
            "agents",
        ):
            await conn.execute(
                text(
                    "CREATE TEMP TABLE "
                    + table
                    + " ON COMMIT DROP AS SELECT * FROM public."
                    + table
                    + " WITH NO DATA"
                )
            )
        await conn.execute(
            text("""CREATE TEMP TABLE workspace_chat_links
            (LIKE public.workspace_chat_links INCLUDING DEFAULTS INCLUDING INDEXES) ON COMMIT DROP""")
        )
        await conn.execute(
            text("""INSERT INTO pg_temp.runtime_conversations
            (id,tenant_id,business_id,workspace_id,channel,source,agent_id)
            VALUES (:cid,'t','b','w','workspace','business',:aid)"""),
            {"cid": cid, "aid": aid},
        )
        await conn.execute(
            text("""INSERT INTO pg_temp.conversation_messages
            (seq,id,conversation_id,role,content,created_at)
            VALUES (1,:mid,:cid,'assistant','answer',now())"""),
            {"mid": mid, "cid": cid},
        )
        await conn.execute(
            text("""INSERT INTO pg_temp.audit_records
            (tenant_id,business_id,workspace_id,actor,action,resource)
            VALUES ('t','b','w','alice','conversation.created',:cid)"""),
            {"cid": str(cid)},
        )
        for _ in range(2):
            await service.workspace_links(
                "t", "alice", scope, None, role="assistant", cid=cid, save=mid
            )
        items = await service.workspace_links("t", "alice", scope, None, role="assistant")
        assert [row["content"] for row in items] == ["answer"]
        assert not await service.workspace_links("t", "bob", scope, None, role="assistant")
        other = BusinessScope(tenant_id="t", business_id="b", workspace_id="other")
        assert not await service.workspace_links("t", "alice", other, None, role="assistant")
        for actor, role in (("bob", "assistant"), ("alice", "user")):
            with pytest.raises(DomainError):
                await service.workspace_links("t", actor, scope, None, role=role, cid=cid, save=mid)
        await conn.execute(
            text("""INSERT INTO pg_temp.runtime_runs
            (id,conversation_id,tenant_id,business_id,workspace_id)
            VALUES (:rid,:cid,'t','b','w')"""),
            {"rid": aid, "cid": cid},
        )
        await conn.execute(
            text("""INSERT INTO pg_temp.runtime_events
            (run_id,seq,type,data) VALUES (:rid,1,'tool.completed',
            jsonb_build_object('name','lookup','args','private','duration_ms',22,'ok',true))"""),
            {"rid": aid},
        )
        steps = await service.workspace_steps("t", cid, scope)
        assert len(steps) == 1 and steps[0]["duration_ms"] == 22
        assert "private" not in str(steps)
        assert not await service.workspace_steps("t", cid, other)
        await conn.rollback()
    await engine.dispose()
