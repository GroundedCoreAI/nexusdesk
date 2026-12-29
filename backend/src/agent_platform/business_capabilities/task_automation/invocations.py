"""Read-only occurrence lifecycle, including team work before synthesis."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.agent_runtime.controls import controls_for_runs
from agent_platform.core_platform.platform_services.persistence.store import many

_TIMEOUTS = {"queue_timeout", "run_timeout", "timeout"}


def state(row: dict, runs: list[dict], final: dict | None) -> tuple[str, str | None]:
    """Return lifecycle state and safe failure code independently of admission."""
    if row["status"] == "pending":
        if row.get("approval_state") == "pending":
            return "waiting_approval", None
        if row.get("approval_state") == "rejected":
            return "cancelled", "approval_rejected"
        if (
            row["reason"] in {"waiting_session", "waiting_overlap", "session_busy"}
            or row["behind_head"]
        ):
            return "waiting", None
        return ("retrying" if row["attempts"] else "pending"), None
    if row["status"] != "admitted":
        return row["status"], row["reason"]
    if any(r["error_code"] == "cancellation_unconfirmed" for r in runs):
        return "failed", "cancellation_unconfirmed"
    active = [r for r in runs if r["status"] in {"queued", "running"}]
    if row["stop_reason"]:
        if active:
            return "cancelling", row["stop_reason"]
        return ("timed_out" if row["stop_reason"] == "timeout" else "cancelled"), row["stop_reason"]
    if row["team_failure"]:
        if row["team_failure"] == "ai_team_step_failed":
            for run in runs:
                if run["status"] == "failed" and run["error_code"] in _TIMEOUTS:
                    return "timed_out", run["error_code"]
        return "failed", row["team_failure"]
    if row["delivered"]:
        return "completed", None
    if any(r["cancel_requested"] for r in active):
        return "cancelling", None
    for waiting in ("waiting_approval", "waiting_input"):
        if any(r.get("waiting") == waiting for r in active):
            return waiting, None
    if row["team_pending"]:
        if any(r["status"] == "running" for r in active) or not active:
            return "running", None
        return "queued", None
    if not final:
        return "unavailable", "run_unavailable"
    if final["status"] == "failed" and final["error_code"] in _TIMEOUTS:
        return "timed_out", final["error_code"]
    return final["status"], final["error_code"]


async def _mark_interactions(c: AsyncConnection, runs: dict[UUID, dict]) -> None:
    ids = [rid for rid, r in runs.items() if r["status"] == "running"]
    if not ids:
        return
    controls = await controls_for_runs(c, ids)
    turns = {
        (x["run_id"], x["id"]) for x in controls if x["kind"] == "channel" and x["state"] == "open"
    }
    for x in controls:
        if x["state"] != "pending" or (x["run_id"], x["turn"]) not in turns:
            continue
        run = runs[x["run_id"]]
        if x["kind"] in {"command", "file"}:
            run["waiting"] = "waiting_approval"
        elif x["kind"] == "input":
            run.setdefault("waiting", "waiting_input")


async def populate(
    c: AsyncConnection, owner: dict, rows: list[dict], *, detail: bool, read_output: bool
) -> None:
    """Batch only scoped run metadata. Fetch output for the final detail run only."""
    ids = {rid for row in rows for rid in [row["final_id"], *row["step_ids"]] if rid}
    runs = {}
    if ids:
        records = await many(
            c,
            """SELECT id,conversation_id,status,error_code,cancel_requested,
            started_at,finished_at,CASE WHEN id=:result_id THEN output END AS result
            FROM runtime_runs WHERE id=ANY(CAST(:ids AS uuid[]))
            AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
            AND authorization_owner_id=:principal""",
            ids=list(ids),
            result_id=rows[0]["final_id"] if detail and read_output else None,
            principal=str(owner["owner"]),
            **owner,
        )
        runs = {r["id"]: r for r in records}
        await _mark_interactions(c, runs)
    for row in rows:
        final = runs.get(row.pop("final_id"))
        steps = row.pop("step_ids")
        related = [runs[rid] for rid in steps if rid in runs]
        if final and final["id"] not in steps:
            related.append(final)
        status, code = state(row, related, final)
        starts = [r["started_at"] for r in related if r["started_at"]]
        # A coordinator can fail after the last contributor has finished.
        # Do not report that contributor's timestamp as the end of the task.
        ended = final["finished_at"] if final else None
        row.update(
            invocation_status=status,
            error_code=code,
            run_id=final["id"] if final else None,
            conversation_id=final["conversation_id"] if final else None,
            execution_status=final["status"] if final else None,
            started_at=min(starts, default=None),
            finished_at=ended
            if status in {"completed", "failed", "timed_out", "cancelled"}
            else None,
            steps_total=len(steps),
            steps_completed=sum(
                1 for rid in steps if rid in runs and runs[rid]["status"] == "completed"
            ),
        )
        if detail:
            row["steps"] = [
                {
                    "run_id": runs[rid]["id"] if rid in runs else None,
                    "error_code": runs[rid]["error_code"] if rid in runs else None,
                    "status": runs[rid].get("waiting", runs[rid]["status"])
                    if rid in runs
                    else ("unavailable" if rid else "pending"),
                }
                for rid in steps
            ]
            row["output"] = None
            if read_output and status == "completed":
                if row["delivered"]:
                    row["output"] = row["team_result"]
                elif final:
                    row["output"] = final["result"]
        for key in (
            "team_result",
            "team_pending",
            "team_failure",
            "stop_reason",
            "delivered",
            "behind_head",
        ):
            row.pop(key)
