from datetime import date
from typing import get_args

import pytest
from pydantic import ValidationError
from test_platform_postgres import platform as _platform

from agent_platform.business_capabilities.customer_service.metrics import (
    RunCountSnapshot,
    RunStatusCounts,
)
from agent_platform.core_platform.agent_runtime.schemas import RunStatus
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.extension_contracts import BusinessScope

metric_platform = _platform

SCOPE = BusinessScope(tenant_id="metric-test", business_id="customer-service", workspace_id="test")
DAY = date(2026, 12, 6)
BASE_QUERY = {"metric": "metric:runtime.run_count", "version": "v1", "day": DAY}


def snapshot(completed: int, failed: int) -> RunCountSnapshot:
    return RunCountSnapshot(
        scope=SCOPE,
        day=DAY,
        counts={
            "completed": completed,
            "failed": failed,
            "cancelled": 0,
            "running": 0,
            "queued": 0,
        },
    )


@pytest.mark.parametrize("completed, failed", [(5, 3), (5, 4), (4, 0), (0, 0)])
def test_sensitive_partition_denies_total_and_breakdown(completed: int, failed: int):
    metric = snapshot(completed, failed)
    for dimension in (None, "status"):
        with pytest.raises(DomainError, match="METRIC_DISCLOSURE_DENY"):
            metric.query(SCOPE, {**BASE_QUERY, "dimension": dimension})


def test_complete_partition_releases_counts_at_threshold():
    metric = snapshot(5, 5)
    assert metric.query(SCOPE, BASE_QUERY) == {"count": 10}
    assert metric.query(SCOPE, {**BASE_QUERY, "dimension": "status"}) == {
        "by_status": {"completed": 5, "failed": 5, "cancelled": 0, "running": 0, "queued": 0}
    }
    assert snapshot(5, 0).query(SCOPE, BASE_QUERY) == {"count": 5}


@pytest.mark.parametrize(
    "override",
    [
        {"dimension": "assignee"},
        {"filter": {"status": "completed"}},
        {"day": date(2026, 12, 5)},
        {"version": "v2"},
        {"metric": "metric:runtime.users"},
        {"measure": "sum"},
        {"dimensions": ["status"]},
    ],
)
def test_metric_query_rejects_unapproved_shapes(override: dict):
    with pytest.raises(DomainError, match="METRIC_QUERY_INVALID"):
        snapshot(5, 5).query(SCOPE, {**BASE_QUERY, **override})


@pytest.mark.parametrize("field", ["tenant_id", "business_id", "workspace_id"])
def test_metric_query_rejects_foreign_scope(field: str):
    foreign = SCOPE.model_copy(update={field: "foreign"})
    with pytest.raises(DomainError, match="METRIC_QUERY_INVALID"):
        snapshot(5, 5).query(foreign, BASE_QUERY)


@pytest.mark.parametrize("changes", [{"completed": -1}, {"completed": True}, {"unknown": 5}])
def test_snapshot_rejects_invalid_partition_counts(changes: dict):
    with pytest.raises(ValidationError):
        RunCountSnapshot(
            scope=SCOPE,
            day=DAY,
            counts={
                "completed": 5,
                "failed": 5,
                "cancelled": 0,
                "running": 0,
                "queued": 0,
                **changes,
            },
        )


def test_snapshot_and_partitions_remain_immutable():
    metric = snapshot(5, 5)
    with pytest.raises(ValidationError, match="frozen"):
        metric.counts.completed = 6
    response = metric.query(SCOPE, {**BASE_QUERY, "dimension": "status"})
    response["by_status"]["completed"] = 6
    assert metric.query(SCOPE, BASE_QUERY) == {"count": 10}


def test_snapshot_requires_the_complete_runtime_status_partition():
    assert set(RunStatusCounts.model_fields) == set(get_args(RunStatus))
    with pytest.raises(ValidationError):
        RunStatusCounts(completed=5)


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.parametrize("failed, expected", [(3, 403), (5, 200)])
async def test_metric_http_sealed_query_grants_and_ledger(metric_platform, failed, expected):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import text
    from test_authorization_phase_3_profiles import GRANTS, _member

    client, services, settings = metric_platform
    admin = await _member(client, "metric-admin", "admin")
    operator = await _member(client, "metric-operator", "operator")
    root = "/api/v1/metrics/run-count"
    counts = {"completed": 5, "failed": failed, "cancelled": 0, "running": 0, "queued": 0}
    params = {**BASE_QUERY, "day": DAY.isoformat()}

    off = await client.post(f"{root}/query", headers=operator, json=params)
    assert off.status_code == 422
    settings.metric_run_count_scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="default"
    )
    settings.metric_run_count_day = DAY
    sealed = await client.post(f"{root}/snapshot", headers=admin, json=counts)
    assert sealed.status_code == 201, sealed.text
    duplicate = await client.post(f"{root}/snapshot", headers=admin, json={**counts, "failed": 5})
    assert duplicate.status_code == 409
    denied = await client.post(f"{root}/query", headers=operator, json=params)
    assert denied.status_code == 403 and denied.json() == {"detail": "METRIC_GRANT_DENY"}

    grant = {
        "subject_type": "ROLE",
        "subject_id": "operator",
        "resource_type": "METRIC",
        "action": "QUERY",
        "resource_id": params["metric"],
        "resource_version": "v1",
        "effect": "ALLOW",
        "reason": "SYNTHETIC_TEST",
        "effective_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
    }
    wrong = await client.post(GRANTS, headers=admin, json={**grant, "action": "INVOKE"})
    assert wrong.status_code == 422
    allowed = await client.post(GRANTS, headers=admin, json=grant)
    assert allowed.status_code == 201, allowed.text
    invalid = await client.post(
        f"{root}/query", headers=operator, json={**params, "dimension": "assignee"}
    )
    assert invalid.status_code == 422 and invalid.json() == {"detail": "METRIC_QUERY_INVALID"}
    unscoped = {key: value for key, value in operator.items() if key != "X-Workspace-ID"}
    assert (await client.post(f"{root}/query", headers=unscoped, json=params)).status_code == 422

    total = await client.post(f"{root}/query", headers=operator, json=params)
    status = await client.post(
        f"{root}/query", headers=operator, json={**params, "dimension": "status"}
    )
    assert total.status_code == status.status_code == expected
    if failed == 3:
        assert total.json() == status.json() == {"detail": "METRIC_DISCLOSURE_DENY"}
    else:
        assert total.json() == {"count": 10}
        assert status.json() == {"by_status": counts}
    assert (
        await client.delete(f"{GRANTS}/{allowed.json()['id']}", headers=admin)
    ).status_code == 204
    assert (await client.post(f"{root}/query", headers=operator, json=params)).status_code == 403

    async with services.repository.engine.connect() as connection:
        decisions = (
            (
                await connection.execute(
                    text("SELECT decision FROM authorization_decision_records WHERE tenant_id=:t"),
                    {"t": settings.tenant_id},
                )
            )
            .scalars()
            .all()
        )
    assert {item["action"] for item in decisions} == {"QUERY"}
    assert any(item["matched_grant_ids"] == [allowed.json()["id"]] for item in decisions)
    assert all(not ({"counts", "by_status", "dimension"} & item.keys()) for item in decisions)
