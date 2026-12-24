"""Workspace delivery signals derived exclusively from observed execution records."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from uuid import UUID

# A lack of persisted progress is a hint, not proof that a worker has stopped.
_IDLE_MS = 30_000


def _elapsed(start: datetime | None, end: datetime | None) -> int | None:
    if start is None or end is None:
        return None
    return max(0, int((end - start).total_seconds() * 1000))


def _delivery(node: dict, warnings: list[str]) -> str:
    status = node["status"]
    if node.get("demo"):
        warnings.append("demo")
    if status in {"queued", "running"}:
        if node.get("waiting"):
            warnings.append("waiting")
        elif (node["idle_ms"] or 0) >= _IDLE_MS:
            warnings.append("idle")
        return "pending"
    if status == "failed":
        warnings.append("timeout" if (node.get("error") or "").endswith("_timeout") else "failed")
        return "failed"
    if status == "cancelled":
        warnings.append("cancelled")
        return "cancelled"
    if node.get("demo"):
        return "demo"
    if not (node.get("output") or "").strip():
        warnings.append("empty")
        return "empty"
    # The browser can export a reply. A filename in prose is not an artifact receipt.
    warnings.append("text_only")
    return "text"


def diagnose(
    nodes: Mapping[UUID, dict],
    rows: Sequence[Mapping],
    events: Sequence[Mapping],
    timeout_seconds: int | None,
) -> str:
    """Annotate one authorized trace. Its first row is the queried run."""
    if not nodes or not rows:
        return "empty"
    now = datetime.now(UTC)
    # The full event watermark includes streaming deltas outside the narrow
    # projection of model/tool events used to assemble resources.
    for row in rows:
        node = nodes[row["id"]]
        latest = row.get("latest")
        if latest and (not node.get("last_event") or latest > node["last_event"]):
            node["last_event"] = latest
    for event in events:
        node = nodes.get(event["run_id"])
        if node is None:
            continue
        data = event.get("data") or {}
        if event["type"] == "model.started" and data.get("demo") is True:
            node["demo"] = True
        timestamp = event.get("created_at")
        if timestamp and (not node.get("last_event") or timestamp > node["last_event"]):
            node["last_event"] = timestamp

    for node in nodes.values():
        active = node["status"] in {"queued", "running"}
        started = node.get("started_at")
        end = now if active else node.get("finished_at")
        node["elapsed_ms"] = _elapsed(started or node.get("created_at"), end)
        node["idle_ms"] = _elapsed(node.get("last_event"), now) if active else None
        # A delegated parent has a separate coordinator lease, and queued runs
        # have not started spending the runtime budget. Never infer a timeout.
        limit = timeout_seconds if node["status"] == "running" and not node.get("waiting") else None
        node["timeout_seconds"] = limit
        node["remaining_ms"] = (
            max(0, limit * 1000 - node["elapsed_ms"]) if limit and started else None
        )
        warnings: list[str] = []
        node["delivery"] = _delivery(node, warnings)
        if any(
            item["kind"] == "tool" and item.get("status") == "failed"
            for item in node.get("resources", [])
        ):
            warnings.append("tool_failed")
        node["diagnostics"] = warnings

    root_id = rows[0]["id"]
    root = nodes[root_id]
    children = [node for key, node in nodes.items() if key != root_id]
    outcomes = {node["delivery"] for node in children}
    if "demo" in outcomes:
        root["diagnostics"].append("child_demo")
    if outcomes & {"failed", "cancelled"}:
        root["diagnostics"].append("child_failed")
    if "empty" in outcomes:
        root["diagnostics"].append("child_empty")
    if root["delivery"] == "text" and outcomes & {"failed", "cancelled", "empty", "demo"}:
        # A summary explaining why a demo employee did not produce the requested
        # work does not turn that receipt into a successful delivery.
        workers = [
            node
            for node in children
            if node.get("role") not in {"assistant_summary", "team_summary"}
        ]
        if workers and all(node["delivery"] == "demo" for node in workers):
            return "demo"
        return "partial"
    return root["delivery"]
