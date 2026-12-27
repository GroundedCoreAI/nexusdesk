"""Analytics window semantics for ``GET /agents/{id}/activity``.

The console's 运行分析 reads four numbers, a period-over-period delta and a
daily trend from this endpoint, so the tests pin the rules that make those
numbers mean something: only finished runs count, playground is excluded, day
buckets are cut in the operator's timezone, and the trend has no gaps.
"""

import json
from datetime import datetime, time, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]

# Same fixed offset the endpoint uses; `ZoneInfo` needs tzdata, which the
# Windows test interpreter does not ship.
TZ = timezone(timedelta(hours=8), "Asia/Shanghai")


async def _seed_runs(engine, tenant, agent_id, rows):
    """Insert one conversation + run per row.

    ``rows`` are ``(days_ago, status, source, duration_seconds)``. Each run
    gets its own conversation because a conversation may hold only one active
    run, and ``days_ago`` is measured against today in the operator timezone so
    the tests do not depend on the server's clock zone.
    """
    today = datetime.now(TZ).date()
    async with engine.begin() as connection:
        for days_ago, status, source, duration in rows:
            conversation_id = uuid4()
            run_id = uuid4()
            created = datetime.combine(today - timedelta(days=days_ago), time(12, 0), tzinfo=TZ)
            await connection.execute(
                text(
                    """INSERT INTO runtime_conversations
                       (id,tenant_id,business_id,workspace_id,external_id,source,agent_id,
                        created_at,updated_at)
                       VALUES (:id,:tenant,'customer-service','default',:external,:source,:agent,
                        :created,:created)"""
                ),
                {
                    "id": conversation_id,
                    "tenant": tenant,
                    "external": uuid4().hex,
                    "source": source,
                    "agent": agent_id,
                    "created": created,
                },
            )
            await connection.execute(
                text(
                    """INSERT INTO runtime_runs
                       (id,conversation_id,tenant_id,business_id,workspace_id,input,config,
                        status,queue_expires_at,created_at,started_at,finished_at)
                       VALUES (:id,:conversation,:tenant,'customer-service','default','你好',
                        CAST(:config AS jsonb),:status,:created,:created,:started,:finished)"""
                ),
                {
                    "id": run_id,
                    "conversation": conversation_id,
                    "tenant": tenant,
                    "config": json.dumps({"agent": {"id": agent_id}}),
                    "status": status,
                    "created": created,
                    "started": created if duration is not None else None,
                    "finished": created + timedelta(seconds=duration) if duration is not None else None,
                },
            )
    return run_id if len(rows) == 1 else None


@pytest.mark.pg_analytics
async def test_only_finished_business_runs_are_counted(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    await _seed_runs(
        runtime.repository.engine,
        settings.tenant_id,
        agent["id"],
        [
            (0, "completed", "business", 2.0),
            (0, "completed", "business", 4.0),
            (0, "failed", "business", 6.0),
            # No outcome yet, or abandoned: none of these belong in the numbers.
            (0, "queued", "business", None),
            (0, "running", "business", None),
            (0, "cancelled", "business", None),
            # Trial chats are the operator's own testing, not production traffic.
            (0, "completed", "playground", 1.0),
            (0, "failed", "playground", 1.0),
        ],
    )
    payload = (await client.get(f"/api/v1/agents/{agent['id']}/activity")).json()
    summary = payload["summary"]
    assert summary["total"] == 3
    assert summary["completed"] == 2
    assert summary["failed"] == 1
    # The two rates are complementary by construction: every finished run either
    # succeeded or did not.
    assert summary["success_rate"] == pytest.approx(2 / 3)
    assert summary["error_rate"] == pytest.approx(1 / 3)
    assert summary["success_rate"] + summary["error_rate"] == pytest.approx(1.0)
    # Duration averages finished runs only, so the unfinished rows do not drag
    # it toward zero.
    assert summary["avg_duration"] == pytest.approx(4.0)


@pytest.mark.pg_analytics
async def test_empty_window_reports_no_rates_instead_of_zero(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    await _seed_runs(
        runtime.repository.engine, settings.tenant_id, agent["id"], [(0, "running", "business", None)]
    )
    payload = (await client.get(f"/api/v1/agents/{agent['id']}/activity")).json()
    assert payload["summary"]["total"] == 0
    assert payload["summary"]["success_rate"] is None
    assert payload["summary"]["error_rate"] is None
    assert payload["summary"]["avg_duration"] is None
    # With nothing to compare against, every delta is absent rather than a
    # fabricated +100%.
    assert payload["deltas"] == {
        "total": None,
        "avg_duration": None,
        "success_rate": None,
        "error_rate": None,
    }


@pytest.mark.pg_analytics
async def test_previous_window_and_deltas(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    # Last 7 days: 4 completed + 1 failed. The 7 days before: 2 completed + 2 failed.
    await _seed_runs(
        runtime.repository.engine,
        settings.tenant_id,
        agent["id"],
        [
            (0, "completed", "business", 2.0),
            (1, "completed", "business", 2.0),
            (2, "completed", "business", 2.0),
            (3, "completed", "business", 2.0),
            (4, "failed", "business", 2.0),
            (7, "completed", "business", 4.0),
            (8, "completed", "business", 4.0),
            (9, "failed", "business", 4.0),
            (10, "failed", "business", 4.0),
        ],
    )
    payload = (await client.get(f"/api/v1/agents/{agent['id']}/activity?days=7")).json()
    assert payload["summary"]["total"] == 5
    assert payload["previous"]["total"] == 4
    assert payload["previous"]["success_rate"] == pytest.approx(0.5)
    # Counts and durations move as relative percentages...
    assert payload["deltas"]["total"] == pytest.approx(25.0)
    assert payload["deltas"]["avg_duration"] == pytest.approx(-50.0)
    # ...while rates move in percentage points: 50% -> 80% is +30 points.
    assert payload["deltas"]["success_rate"] == pytest.approx(30.0)
    assert payload["deltas"]["error_rate"] == pytest.approx(-30.0)


@pytest.mark.pg_analytics
async def test_trend_is_dense_and_day_aligned(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    await _seed_runs(
        runtime.repository.engine,
        settings.tenant_id,
        agent["id"],
        [(0, "completed", "business", 1.0), (3, "failed", "business", 1.0)],
    )
    payload = (await client.get(f"/api/v1/agents/{agent['id']}/activity?days=7")).json()
    trend = payload["trend"]
    assert len(trend) == 7
    assert [row["day"] for row in trend] == sorted(row["day"] for row in trend)
    # Quiet days are present with zeros, not skipped: a sparse series would let
    # the chart compress the x axis and misread the spacing. The series runs
    # oldest first, so the seeded "3 days ago" and "today" land at index 3 and 6.
    assert [row["total"] for row in trend] == [0, 0, 0, 1, 0, 0, 1]
    assert trend[3]["failed"] == 1 and trend[6]["completed"] == 1
    assert payload["window"]["days"] == 7
    assert payload["window"]["end"] == payload["trend"][-1]["day"]


@pytest.mark.pg_analytics
async def test_custom_range_overrides_days(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    today = datetime.now(TZ).date()
    await _seed_runs(
        runtime.repository.engine,
        settings.tenant_id,
        agent["id"],
        [(0, "completed", "business", 1.0), (5, "completed", "business", 1.0)],
    )
    start = (today - timedelta(days=5)).isoformat()
    end = today.isoformat()
    payload = (
        await client.get(f"/api/v1/agents/{agent['id']}/activity?start={start}&end={end}")
    ).json()
    assert payload["window"] == {"start": start, "end": end, "days": 6}
    assert len(payload["trend"]) == 6
    assert payload["summary"]["total"] == 2
    # A single-day range is legal and still yields one bucket.
    single = (
        await client.get(f"/api/v1/agents/{agent['id']}/activity?start={end}&end={end}")
    ).json()
    assert single["window"]["days"] == 1 and single["summary"]["total"] == 1


@pytest.mark.pg_analytics
async def test_range_limits_are_enforced(platform):
    client, _, _ = platform
    agent, _ = await create_agent(client)
    endpoint = f"/api/v1/agents/{agent['id']}/activity"
    today = datetime.now(TZ).date()
    # `days` is bounded by the query schema, so an out-of-range value is a 422.
    assert (await client.get(endpoint, params={"days": 91})).status_code == 422
    assert (await client.get(endpoint, params={"days": 0})).status_code == 422
    assert (await client.get(endpoint, params={"days": 90})).status_code == 200
    # An explicit range is validated in the handler, so these are 400s.
    too_long = (today - timedelta(days=90)).isoformat()
    assert (await client.get(endpoint, params={"start": too_long, "end": today.isoformat()})).status_code == 400
    assert (await client.get(endpoint, params={"start": today.isoformat(), "end": too_long})).status_code == 400
    future = (today + timedelta(days=1)).isoformat()
    assert (await client.get(endpoint, params={"start": today.isoformat(), "end": future})).status_code == 400
    assert (await client.get(endpoint, params={"start": "not-a-date", "end": today.isoformat()})).status_code == 400


@pytest.mark.pg_analytics
async def test_run_list_still_pages_over_the_same_window(platform):
    """The paged list keeps its own contract: it lists every run in the window."""
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    await _seed_runs(
        runtime.repository.engine,
        settings.tenant_id,
        agent["id"],
        [
            (0, "completed", "business", 1.0),
            (0, "failed", "business", 1.0),
            (0, "running", "business", None),
        ],
    )
    endpoint = f"/api/v1/agents/{agent['id']}/activity"
    payload = (await client.get(endpoint, params={"page_size": 2})).json()
    # `total` counts the window's rows for paging, which is broader than the
    # finished-only `summary.total`.
    assert payload["total"] == 3
    assert len(payload["items"]) == 2
    assert payload["page"] == 1 and payload["page_size"] == 2
    failed = (await client.get(endpoint, params={"status": "failed"})).json()
    assert failed["total"] == 1
    assert failed["items"][0]["status"] == "failed"
