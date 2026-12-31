"""Phase 7. Revoke the submitter's action while preserving ticket read access."""

from typing import get_args
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from test_access_control import activate, invite
from test_authorization_phase_0 import _query_tools
from test_enterprise_identity import IDENTITY, mock_flow, provider, result
from test_platform_postgres import platform as _platform

from agent_platform.core_platform.authorization.bindings import (
    RunIdentity,
    has_live_action,
    restore_binding,
)

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]


@pytest.mark.parametrize("source", ["local", "sso"])
async def test_revoke_while_paused_and_retry(platform, monkeypatch, source: str) -> None:
    client, runtime, settings = platform
    if source == "local":
        account = await invite(client, "worker-test", "operator")
        uid = UUID(account["member"]["id"])
        _, headers = await activate(client, "worker-test", account["temporary_password"])
    else:
        config, _ = await provider(client)
        response, _ = await mock_flow(client, runtime, config, monkeypatch)
        assert result(response)["error"] == "workbench_access_pending"
        user = (await client.get(IDENTITY + "/users")).json()["items"][0]
        uid = UUID(user["id"])
        assigned = await client.put(
            IDENTITY + "/users/" + str(uid),
            json={"name": user["name"], "role": "operator", "enabled": True, "revision": 1},
        )
        assert assigned.status_code == 200, assigned.text
        response, _ = await mock_flow(client, runtime, config, monkeypatch)
        headers = {"Authorization": "Bearer " + result(response)["session"]["access_token"]}

    headers["X-Workspace-ID"] = "default"
    request = {"conversation_id": "paused", "message": "look up a ticket"}
    accepted = await client.post("/api/v1/runs", headers=headers, json=request)
    assert accepted.status_code == 202, accepted.text
    repo, worker = runtime.repository, runtime.worker
    row = await repo.claim(worker.owner, 30, settings.tenant_id)
    assert str(row["id"]) == accepted.json()["id"]
    assert restore_binding(row).principal_id == str(uid)
    handler = AsyncMock(return_value={"status": "open"})
    tools = _query_tools(repo.engine, row, "enforce", handler)
    args = {"ticket_id": str(uuid4())}
    assert (await tools.execute("ticket_lookup", args))["ok"]
    handler.reset_mock()

    approval = await client.post(
        "/api/v1/approvals",
        json={"title": "Review", "description": "Pending", "idempotency_key": str(uuid4())},
    )
    assert approval.status_code == 201, approval.text
    review_path = "/api/v1/approvals/" + approval.json()["id"]
    # Keep the session and a matching role grant live. Only the run action is lost.
    async with repo.engine.begin() as conn:
        await conn.execute(text("DELETE FROM role_memberships WHERE user_id=:uid"), {"uid": uid})
        await conn.execute(text("SELECT assign_builtin_role(:uid,'viewer')"), {"uid": uid})
    denied = await client.post("/api/v1/runs", headers=headers, json=request)
    assert denied.status_code == 403, denied.text
    review = await client.post(
        review_path + "/decision", headers=headers, json={"decision": "approve", "revision": 1}
    )
    assert review.status_code == 403, review.text
    assert (await client.get(review_path, headers=headers)).json()["status"] == "pending"
    resumed = await tools.execute("ticket_lookup", args)
    assert resumed["error"] == "IAM_DENY"
    handler.assert_not_awaited()
    async with repo.engine.connect() as conn:
        decision = await conn.scalar(
            text("SELECT decision FROM authorization_decision_records WHERE correlation_id=:id"),
            {"id": UUID(resumed["call_id"])},
        )
    assert decision["matched_grant_ids"] and decision["decision"] == "deny"

    launch = AsyncMock(side_effect=AssertionError("revoked worker started"))
    monkeypatch.setattr(worker.runtime, "for_run", launch)
    await worker._execute(row)
    assert (await repo.get(row["id"], settings.tenant_id))["error_code"] == "IAM_DENY"
    retry = await repo.prepare_retry(row["id"], settings.tenant_id)
    claimed = await repo.claim(worker.owner, 30, settings.tenant_id)
    assert claimed["id"] == retry["id"]
    await worker._execute(claimed)
    assert (await repo.get(retry["id"], settings.tenant_id))["error_code"] == "IAM_DENY"
    launch.assert_not_awaited()


@pytest.mark.parametrize("action", get_args(RunIdentity.model_fields["required_action"].annotation))
@pytest.mark.parametrize("stage", ["resume", "completion", "protocol_failure"])
async def test_revoke_each_run_action(platform, monkeypatch, action, stage) -> None:
    from test_authorization_phase_0 import _identity, _submit

    client, runtime, settings = platform
    account = await invite(client, "conversation-worker", "operator")
    uid = account["member"]["id"]
    identity = _identity(uid, tenant_id=settings.tenant_id).model_copy(
        update={"required_action": action}
    )
    repo, worker = runtime.repository, runtime.worker
    async with repo.engine.connect() as conn:
        assert await has_live_action(conn, identity, action)
    await _submit(repo, identity, {"fingerprint": worker.fingerprint})
    row = await repo.claim(worker.owner, 30, settings.tenant_id)
    assert restore_binding(row).required_action == action
    completed = AsyncMock(side_effect=AssertionError("completion hook ran"))
    monkeypatch.setattr(repo.hooks, "on_completed", completed)
    async with repo.engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM role_memberships WHERE user_id=:uid"), {"uid": UUID(uid)}
        )
        await conn.execute(text("SELECT assign_builtin_role(:uid,'viewer')"), {"uid": UUID(uid)})
        assert not await has_live_action(conn, identity, action)
        assert await has_live_action(conn, identity, "ticket.read")
    if stage == "resume":
        launch = AsyncMock(side_effect=AssertionError("revoked worker started"))
        monkeypatch.setattr(worker.runtime, "for_run", launch)
        await worker._execute(row)
        launch.assert_not_awaited()
    else:
        await repo.finish(
            row["id"],
            worker.owner,
            "failed" if stage == "protocol_failure" else "completed",
            error="protocol_error" if stage == "protocol_failure" else None,
            output="must stay private",
            history=[],
            lease_epoch=row["lease_epoch"],
        )
    terminal = await repo.get(row["id"], settings.tenant_id)
    assert terminal["status"] == "failed" and terminal["error_code"] == "IAM_DENY"
    assert terminal["output"] is None
    completed.assert_not_awaited()
