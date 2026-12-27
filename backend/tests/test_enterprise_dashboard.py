"""Dashboard rollups and isolation using transaction-local PostgreSQL fixtures."""

import os
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.applications.platform_runtime.api.enterprise_dashboard import RUNS, metrics
from agent_platform.core_platform.platform_services.persistence.store import many


def test_empty_and_partial_measurements():
    assert metrics([]) == {
        "runs": 0,
        "success": None,
        "duration": None,
        "tokens": None,
        "measured": 0,
    }
    assert metrics([{"runs": 1, "measured": 1, "tokens": 0}])["tokens"] == 0
    result = metrics(
        [
            {"runs": 3, "completed": 2, "seconds": 10, "timed": 2},
            {"runs": 2, "failed": 1, "seconds": 2, "timed": 1},
        ]
    )
    assert result["success"] == 66.67
    assert result["duration"] == 4


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_scoped_production_runs():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL required")
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            for table in (
                "runtime_runs",
                "runtime_conversations",
                "runtime_usage_ledger",
                "runtime_events",
            ):
                await conn.execute(
                    text(
                        f"CREATE TEMP TABLE {table} ON COMMIT DROP AS SELECT * FROM {table} WITH NO DATA"
                    )
                )
            now = datetime(2026, 12, 17, 12, tzinfo=UTC)
            await conn.execute(
                text("""
                INSERT INTO pg_temp.runtime_conversations
                    (id,tenant_id,business_id,workspace_id,channel,source)
                SELECT gen_random_uuid(),'t','b',ws,'workspace',src
                FROM (VALUES ('w','business'),('w','debug'),('other','business')) v(ws,src)
            """)
            )
            await conn.execute(
                text("""
                INSERT INTO pg_temp.runtime_runs
                    (id,conversation_id,tenant_id,business_id,workspace_id,status,created_at)
                SELECT gen_random_uuid(),id,tenant_id,business_id,workspace_id,'completed',
                    CAST(:now AS timestamptz)-n*interval '1 hour'
                FROM runtime_conversations CROSS JOIN unnest(ARRAY[1,167,169]) n
            """),
                {"now": now},
            )
            await conn.execute(
                text("""
                INSERT INTO pg_temp.runtime_events(run_id,type,data)
                SELECT id,'model.completed',jsonb_build_object('usage',jsonb_build_object('total_tokens',9))
                FROM runtime_runs
            """)
            )
            await conn.execute(
                text("""
                INSERT INTO pg_temp.runtime_usage_ledger(id,tenant_id,run_id,source,usage)
                SELECT gen_random_uuid(),tenant_id,id,'engine_terminal',jsonb_build_object('total_tokens',12)
                FROM runtime_runs WHERE created_at>:start
            """),
                {"start": now - timedelta(days=1)},
            )
            start = now.replace(hour=0) - timedelta(days=6, hours=8)
            rows = await many(
                conn,
                RUNS,
                tenant="t",
                business="b",
                workspace="w",
                now=now,
                prior=start - timedelta(days=7),
                start=start,
                cutoff=now - timedelta(days=7),
            )
            assert sorted((str(row["day"]), row["workspace"], row["tokens"]) for row in rows) == [
                ("2026-12-10", 1, 9),
                ("2026-12-17", 1, 12),
            ]
    finally:
        await engine.dispose()
