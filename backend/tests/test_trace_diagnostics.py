from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from agent_platform.applications.customer_service.trace_diagnostics import diagnose


def record(**changes):
    start = datetime.now(UTC) - timedelta(seconds=60)
    return {
        "id": uuid4(),
        "started_at": start,
        "created_at": start,
        "finished_at": start + timedelta(seconds=10),
        "last_event": start,
        "status": "completed",
        "output": "Generated slides.pptx",
        "demo": False,
        **changes,
    }


def trace(root, *children, events=()):
    rows = [root, *children]
    return diagnose({node["id"]: node for node in rows}, rows, events, 90)


def test_demo_requires_runtime_evidence_and_propagates_past_summary():
    root = record(output="The worker returned [演示模式] Runtime 已收到消息。")
    worker = record(role="delegation")
    summary = record(role="assistant_summary")
    assert trace(root, worker, summary) == "text"
    assert root["diagnostics"] == ["text_only"]
    event = {"run_id": worker["id"], "type": "model.started", "data": {"demo": True}}
    assert trace(root, worker, summary, events=[event]) == "demo"
    assert worker["delivery"] == "demo"
    assert "child_demo" in root["diagnostics"]
    assert summary["delivery"] == "text"


def test_gateway_demo_mixed_with_real_work():
    root = record()
    assert trace(root, record(demo=True), record()) == "partial"
    assert "child_demo" in root["diagnostics"]


@pytest.mark.parametrize(
    ("fields", "delivery", "reason"),
    [
        ({"status": "failed", "error": "run_timeout"}, "failed", "timeout"),
        ({"status": "failed", "error": "model_timeout"}, "failed", "timeout"),
        ({"status": "failed", "error": "delegation_timeout"}, "failed", "timeout"),
        ({"status": "failed", "error": "delegation_failed"}, "failed", "failed"),
        ({"status": "cancelled", "demo": True}, "cancelled", "cancelled"),
        ({"output": "   "}, "empty", "empty"),
        ({"output": None}, "empty", "empty"),
        ({"output": "Download /tmp/slides.pptx"}, "text", "text_only"),
    ],
)
def test_terminal_diagnostics(fields, delivery, reason):
    root = record(**fields)
    assert trace(root) == delivery
    assert reason in root["diagnostics"]
    assert root["elapsed_ms"] == 10_000
    assert root["idle_ms"] is root["remaining_ms"] is None


def test_mixed_failures_are_not_complete_delivery():
    root = record(resources=[{"kind": "tool", "status": "failed"}])
    assert trace(root, record(output=None), record(status="failed")) == "partial"
    assert {"tool_failed", "child_empty", "child_failed"} <= set(root["diagnostics"])


def test_waiting_and_queue_have_no_worker_deadline():
    root = record(status="running", waiting=True, finished_at=None)
    queued = record(status="queued", started_at=None, finished_at=None)
    worker = record(status="running", finished_at=None)
    assert trace(root, queued, worker) == "pending"
    assert root["diagnostics"] == ["waiting"]
    assert root["remaining_ms"] is queued["remaining_ms"] is None
    assert worker["timeout_seconds"] == 90
    assert worker["diagnostics"] == ["idle"]
    assert 0 < worker["remaining_ms"] <= 30_000


def test_late_progress_is_not_idle_and_never_overwrites_newer_evidence():
    root = record(status="running", finished_at=None)
    event = {
        "run_id": root["id"],
        "type": "model.delta",
        "created_at": datetime.now(UTC),
    }
    assert trace(root, events=[event, {**event, "created_at": root["started_at"]}]) == "pending"
    assert "idle" not in root["diagnostics"]
    assert root["last_event"] == event["created_at"]


def test_full_event_watermark_overrides_stale_tool_update():
    root = record(status="running", finished_at=None, latest=datetime.now(UTC))
    assert trace(root) == "pending"
    assert root["last_event"] == root["latest"]
    assert not root["diagnostics"]
