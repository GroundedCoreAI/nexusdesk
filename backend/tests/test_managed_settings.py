from uuid import uuid4

import pytest
from test_platform_postgres import platform as _platform

from agent_platform.core_platform.platform_services.platform_settings.managed import (
    effective,
    load,
    scoped,
)

platform = _platform


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_settings_lifecycle(platform):
    client, services, s = platform
    engine = services.repository.engine
    url = "/api/v1/system/settings/conversation"
    assert (await client.get(url, headers={"Authorization": ""})).status_code in (401, 403)
    first = (await client.get(url)).json()
    assert first["version"] == 0
    assert "api_token" not in first["fields"]

    async def save(version, **values):
        return await client.put(url, json={"version": version, "values": values})

    for invalid in [{"api_token": "forbidden"}, {"history_turns": 1000}, {"history_turns": True}]:
        assert (await save(0, **invalid)).status_code == 422
    assert (
        await client.put(
            "/api/v1/system/settings/monitor",
            json={"version": 0, "values": {"monitor_cpu_fail_ratio": 0.1}},
        )
    ).status_code == 422
    assert (await save(0, history_turns=7)).json()["version"] == 1
    assert (await save(0, history_turns=8)).status_code == 409

    async def job():
        assert effective(s).history_turns == 7
        assert (await save(1, history_turns=8)).status_code == 200
        assert effective(s).history_turns == 7

    await scoped(engine, s, ("conversation",), job)
    assert effective(s) is s
    assert (await load(engine, s, ("conversation",))).history_turns == 8
    other = s.model_copy(update={"tenant_id": str(uuid4())})
    assert await load(engine, other, ("conversation",)) is other
    assert (await client.post(url + "/rollback", json={"version": 2, "target": 1})).json()[
        "values"
    ]["history_turns"] == 7
    assert (await client.post(url + "/reset", json={"version": 3})).json()["values"] == first[
        "defaults"
    ]
    assert len((await client.get(url + "/revisions")).json()) == 4
    for group in ("general", "memory", "monitor"):
        data = await client.get("/api/v1/system/settings/" + group)
        assert data.status_code == 200, data.text


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_effective_settings_and_access(platform):
    import asyncio

    from test_access_control import activate, invite

    from agent_platform.core_platform.platform_services.monitoring.rules import judge_cpu_usage

    client, services, s = platform
    engine = services.repository.engine
    root = "/api/v1/system/settings/"
    viewer = await invite(client, "settings-viewer", "viewer")
    _, headers = await activate(client, "settings-viewer", viewer["temporary_password"])
    assert (await client.get(root + "preferences", headers=headers)).status_code == 403
    headers["X-Workspace-ID"] = "default"
    assert (await client.get(root + "memory", headers=headers)).status_code == 403
    assert (
        await client.put(
            root + "general", headers=headers, json={"version": 0, "values": {"name": "blocked"}}
        )
    ).status_code == 403

    async def save(group, **values):
        return await client.put(root + group, json={"version": 0, "values": values})

    assert (await save("general", name="Tenant", assistant=False)).status_code == 200
    assert (await client.get(root + "preferences", headers=headers)).json()["values"][
        "name"
    ] == "Tenant"
    assert (await save("monitor", monitor_cpu_warn_ratio=0.45)).status_code == 200

    async def scan():
        assert judge_cpu_usage({"percent": 50}, effective(s)).status == "warn"

    await scoped(engine, s, ("monitor",), scan)
    a, b = await asyncio.gather(
        save("conversation", history_turns=8), save("conversation", history_turns=9)
    )
    assert sorted([a.status_code, b.status_code]) == [200, 409]

    async def run():
        configured = services.worker.runtime.effective(
            {"config": {"system_prompt": "test", "max_model_rounds": 1}}
        )
        assert configured.history_turns in (8, 9)

    await scoped(engine, s, ("conversation",), run)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_runtime_limits_and_retention(platform):
    from agent_platform.core_platform.platform_services.platform_settings.managed import (
        tenant_overrides,
    )

    client, services, s = platform
    engine = services.repository.engine
    root = "/api/v1/system/settings/"

    async def save(group, **values):
        return await client.put(root + group, json={"version": 0, "values": values})

    assert (await save("conversation", tool_concurrency=s.tool_concurrency + 1)).status_code == 422
    assert (
        await save("conversation", max_model_rounds=3, tool_concurrency=1, queue_timeout_seconds=50)
    ).status_code == 200
    assert (await save("skill", skill_test_timeout_seconds=61)).status_code == 422
    assert (await save("skill", skill_test_timeout_seconds=10)).status_code == 200
    assert (await save("retention", execution_event_retention_days=0)).status_code == 422
    assert (await save("retention", execution_event_retention_days=7)).status_code == 200
    async with engine.connect() as conn:
        assert await tenant_overrides(conn, s.tenant_id, "skill") == {
            "skill_test_timeout_seconds": 10
        }
        assert await tenant_overrides(conn, s.tenant_id, "retention") == {
            "execution_event_retention_days": 7
        }
        assert await tenant_overrides(conn, "another-tenant", "retention") == {}

    async def run():
        for requested, expected in [(2, 2), (10, 3)]:
            config = services.worker.runtime.effective(
                {"config": {"system_prompt": "test", "max_model_rounds": requested}}
            )
            assert config.max_model_rounds == expected
            assert config.queue_timeout_seconds == 50

    await scoped(engine, s, ("conversation",), run)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_retention_only_prunes_current_tenant(platform):
    from sqlalchemy import text

    from agent_platform.core_platform.platform_services.monitoring.service import MonitoringService

    client, services, s = platform
    engine = services.repository.engine
    response = await client.put(
        "/api/v1/system/settings/retention",
        json={"version": 0, "values": {"monitor_scan_retention_days": 1}},
    )
    assert response.status_code == 200
    async with engine.begin() as conn:
        ids = (
            (
                await conn.execute(
                    text("""INSERT INTO monitor_scans(tenant_id,started_at)
        VALUES (:t,now()-interval '2 days'),('other',now()-interval '2 days') RETURNING id"""),
                    {"t": s.tenant_id},
                )
            )
            .scalars()
            .all()
        )
    monitor = MonitoringService(engine, s)
    monitor._last_prune = -1e9
    await monitor._prune_if_due()
    async with engine.begin() as conn:
        remaining = (
            (
                await conn.execute(
                    text("DELETE FROM monitor_scans WHERE id IN (:a,:b) RETURNING tenant_id"),
                    {"a": ids[0], "b": ids[1]},
                )
            )
            .scalars()
            .all()
        )
        assert remaining == ["other"]


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_concurrent_http_tools_respect_limit(platform):
    import asyncio

    client, services, s = platform
    response = await client.put(
        "/api/v1/system/settings/conversation",
        json={"version": 0, "values": {"tool_concurrency": 1}},
    )
    assert response.status_code == 200
    limit = services.worker.runtime.limit
    active = peak = 0

    async def call():
        nonlocal active, peak
        async with limit:
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0)
            active -= 1

    async def run():
        await asyncio.gather(*(call() for _ in range(5)))

    await scoped(services.repository.engine, s, ("conversation",), run)
    assert peak == 1


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_old_reminders_do_not_create_reminders(platform):
    from sqlalchemy import text

    from agent_platform.core_platform.platform_services.monitoring.service import MonitoringService

    _, services, settings = platform
    engine = services.repository.engine
    monitor = MonitoringService(engine, settings)
    params = {"tenant": settings.tenant_id, "fingerprint": str(uuid4())}
    async with engine.begin() as conn:
        await conn.execute(
            text("""INSERT INTO notifications
                (id,tenant_id,check_id,fingerprint,kind,severity,title,first_seen_at,last_seen_at,created_at)
                SELECT gen_random_uuid(),:tenant,'fixture',:fingerprint,kind,'P1','fixture',
                    now()-interval '30 days',now(),now()-interval '30 days'
                FROM unnest(ARRAY['opened','reminder']) AS kind"""),
            params,
        )
        await monitor._remind(conn, settings.tenant_id)
        await monitor._remind(conn, settings.tenant_id)
        assert (
            await conn.scalar(
                text(
                    "SELECT count(*) FROM notifications WHERE fingerprint=:fingerprint AND kind='reminder'"
                ),
                params,
            )
            == 2
        )
