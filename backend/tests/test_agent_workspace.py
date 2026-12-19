import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from test_access_control import activate, invite
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform

from agent_platform.applications.platform_runtime import team_dispatch, team_health
from agent_platform.business_capabilities.agent_config import teams
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.extension_contracts import BusinessScope

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]


async def test_catalog_real_pagination_filters_and_legacy(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("""INSERT INTO agents(id,tenant_id,name,description,draft)
            SELECT gen_random_uuid(),:t,'分页-' || n,'','{}'::jsonb FROM generate_series(1,205) AS n"""),
            {"t": settings.tenant_id},
        )
    first = (
        await client.get("/api/v1/agents/catalog", params={"q": "分页-", "page_size": 12})
    ).json()
    last = (
        await client.get(
            "/api/v1/agents/catalog", params={"q": "分页-", "page_size": 12, "page": 18}
        )
    ).json()
    assert first["total"] == 205 and len(first["items"]) == 12
    assert last["total"] == 205 and len(last["items"]) == 1
    assert not {x["id"] for x in first["items"]} & {x["id"] for x in last["items"]}
    published = (await client.get("/api/v1/agents/catalog?status=published")).json()
    assert [x["id"] for x in published["items"]] == [agent["id"]]
    assert (await client.get("/api/v1/agents/catalog?status=unpublished")).json()["total"] == 205
    assert isinstance((await client.get("/api/v1/agents")).json(), list)
    assert (await client.get(f"/api/v1/agents/{agent['id']}")).json()["published_version"] == 1
    assert (await client.get("/api/v1/agents/catalog?page=0")).status_code == 422
    assert (await client.get("/api/v1/agents/catalog?page_size=101")).status_code == 422
    await client.patch(
        f"/api/v1/agents/{agent['id']}/archive", json={"archived": True, "revision": 1}
    )
    assert (await client.get("/api/v1/agents/catalog?status=published")).json()["total"] == 0
    assert (
        await client.get("/api/v1/agents/catalog?status=published&include_archived=true")
    ).json()["total"] == 1
    assert (await runtime.groups.business.agents.catalog("other-tenant"))["total"] == 0


async def test_employee_profile_and_work_status_are_independent_of_the_draft(platform):
    client, _, _ = platform
    agent, _ = await create_agent(client)
    other, _ = await create_agent(client)
    endpoint = f"/api/v1/agents/{agent['id']}"
    before = (await client.get(endpoint)).json()
    assert before["profile"] is None and before["work_enabled"]

    profile = await client.patch(
        endpoint + "/profile", json={"employee_no": "EMP-01", "job_title": "Support"}
    )
    assert profile.status_code == 200, profile.text
    filtered = (await client.get("/api/v1/agents/catalog", params={"q": "EMP-01"})).json()
    assert len(filtered["items"]) == 1
    assert filtered["items"][0]["profile"]["employee_no"] == "EMP-01"
    options = await client.get("/api/v1/agents/profile/options")
    assert options.status_code == 200, options.text
    partial = await client.patch(endpoint + "/profile", json={"work_scope": "Orders"})
    assert partial.json()["employee_no"] == "EMP-01"
    assert partial.json()["job_title"] == "Support"
    duplicate = await client.patch(
        f"/api/v1/agents/{other['id']}/profile", json={"employee_no": "EMP-01"}
    )
    assert duplicate.status_code == 409
    invalid = await client.patch(endpoint + "/profile", json={"owner_id": str(uuid4())})
    assert invalid.status_code == 422

    conversation = await client.post(
        "/api/v1/conversations", json={"external_id": str(uuid4()), "agent_id": agent["id"]}
    )
    assert conversation.status_code == 201, conversation.text
    messages = f"/api/v1/conversations/{conversation.json()['id']}/messages"
    assert (await client.patch(endpoint + "/work-status", json={"enabled": False})).json() == {
        "work_enabled": False
    }
    denied = await client.post(messages, json={"content": "Hello"})
    assert denied.status_code == 409
    assert denied.json()["detail"] == "agent_work_disabled"
    assert (
        await client.patch(endpoint + "/work-status", json={"enabled": True})
    ).status_code == 200
    response = await client.post(messages, json={"content": "Hello"})
    assert response.status_code == 202, response.text
    after = (await client.get(endpoint)).json()
    for key in ("draft", "draft_revision", "published_version"):
        assert before[key] == after[key]
    assert after["profile"]["work_scope"] == "Orders"


async def test_ai_team_persists_members_and_dispatches_to_current_executor(platform, monkeypatch):
    client, runtime, settings = platform
    first, _ = await create_agent(client)
    second, _ = await create_agent(client)
    base = "/api/v1/ai-teams"
    body = {
        "name": "Support team",
        "description": "Answer support requests",
        "members": [
            {"agent_id": first["id"], "role": "Lead"},
            {"agent_id": second["id"], "role": "Associate"},
        ],
        "owner_agent_id": first["id"],
        "default_agent_id": second["id"],
    }
    wrong = dict(body, default_agent_id=str(uuid4()))
    assert (await client.post(base, json=wrong)).status_code == 422
    # The normal test employee is ReAct. It may join but cannot execute.
    assert (await client.post(base, json=body)).status_code == 409
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("""UPDATE agent_versions SET config='{
            "system_prompt":"team fixture","tool_names":[],"knowledge_base_ids":[],
            "engine":{"engine_id":"codex","protocol_id":"cli_exec","adapter_version":"v1"},
            "codex":{"version":"0.169.0","protocol":"cli_exec"},"react": null
        }'::jsonb WHERE agent_id IN (:first,:second)"""),
            {"first": UUID(first["id"]), "second": UUID(second["id"])},
        )

    # Exercise real admission and persistence without a CLI installation or credentials.
    def validate_cli(config):
        assert config.engine.engine_id == "codex" and config.engine.protocol_id == "cli_exec"

    monkeypatch.setattr(runtime.groups.business.agents, "validate_execution", validate_cli)

    async def healthy(*args):
        return None

    original_diagnose = team_dispatch.diagnose
    monkeypatch.setattr(team_dispatch, "diagnose", healthy)
    response = await client.post(base, json=body)
    assert response.status_code == 201, response.text
    team = response.json()
    endpoint = f"{base}/{team['id']}"
    task_input = {
        "id": str(uuid4()),
        "content": "Hello",
        "materials": [{"name": "brief.md", "text": "  Evidence 42\n"}],
    }
    try:
        async with runtime.repository.engine.connect() as c:
            for other in (
                BusinessScope(tenant_id="other-tenant"),
                BusinessScope(tenant_id=settings.tenant_id, workspace_id="other-workspace"),
            ):
                with pytest.raises(DomainError, match="ai_team_not_found"):
                    await teams.get_team(c, other, UUID(team["id"]))
                assert not await teams.executors(c, other, [UUID(first["id"])])
        saved = await client.get(endpoint)
        assert [member["agent_id"] for member in saved.json()["members"]] == [
            first["id"],
            second["id"],
        ]
        assert (await client.get(base)).json()[0]["member_count"] == 2
        filters = await client.get("/api/v1/agents/catalog/filters")
        assert filters.json()["teams"] == [{"id": team["id"], "name": body["name"]}]
        members = (
            await client.get("/api/v1/agents/catalog", params={"team_id": team["id"]})
        ).json()["items"]
        assert {member["id"] for member in members} == {first["id"], second["id"]}
        assert (await client.get(base + "/options")).json()["agents"]

        async def counts():
            async with runtime.repository.engine.connect() as c:
                return tuple(
                    (
                        await c.execute(
                            text("""
                    SELECT (SELECT count(*) FROM runtime_conversations WHERE tenant_id=:tenant),
                    (SELECT count(*) FROM conversation_messages m JOIN runtime_conversations c
                     ON c.id=m.conversation_id WHERE c.tenant_id=:tenant),
                    (SELECT count(*) FROM runtime_runs WHERE tenant_id=:tenant),
                    (SELECT count(*) FROM ai_team_tasks WHERE team_id=:team)
                """),
                            {"tenant": settings.tenant_id, "team": UUID(team["id"])},
                        )
                    ).one()
                )

        assert "credential_ref" not in saved.text and "system_prompt" not in saved.text
        with monkeypatch.context() as patch:
            patch.setattr(team_dispatch, "diagnose", original_diagnose)
            unavailable = (await client.get(endpoint)).json()
            assert unavailable["executor_block_reason"] == "tenant_not_allowed"
            patch.setattr(
                runtime.groups.business.submission.settings,
                "codex_trusted_tenants",
                (settings.tenant_id,),
            )
            patch.setattr(team_health, "_adapter_registered", lambda *args: False)
            assert (await client.get(endpoint)).json()[
                "executor_block_reason"
            ] == "codex_adapter_unavailable"
            patch.setattr(team_health, "_adapter_registered", lambda *args: True)
            assert (await client.get(endpoint)).json()[
                "executor_block_reason"
            ] == "no_verified_worker"

            async def verified(*args):
                return True

            patch.setattr(team_health, "verified_on_connection", verified)
            patch.setattr(
                runtime.groups.business.submission.settings, "codex_allowed_versions", ("0.1.0",)
            )
            assert (await client.get(endpoint)).json()[
                "executor_block_reason"
            ] == "codex_version_unavailable"
            patch.setattr(
                runtime.groups.business.submission.settings, "codex_allowed_versions", ("0.169.0",)
            )
            assert (await client.get(endpoint)).json()[
                "executor_block_reason"
            ] == "codex_credential_invalid"
            assert (await client.post(endpoint + "/tasks", json=task_input)).status_code == 409
        before = await counts()
        stale = await client.post(endpoint + "/tasks", json={**task_input, "team_revision": 999})
        assert stale.status_code == 409
        submission = type(runtime.groups.business.submission)
        original_submit = submission.submit

        async def reject(*args, **kwargs):
            await original_submit(*args, **kwargs)
            raise DomainError("ai_team_task_not_queued", 409)

        async def unexpected_customer_message(*args, **kwargs):
            pytest.fail("team tasks must not use customer routing")

        monkeypatch.setattr(runtime.groups.business.customer, "send", unexpected_customer_message)
        with monkeypatch.context() as patch:
            patch.setattr(submission, "submit", reject)
            rejected = await client.post(endpoint + "/tasks", json=task_input)
            assert rejected.status_code == 409
        assert await counts() == before
        response, duplicate = await asyncio.gather(
            client.post(endpoint + "/tasks", json=task_input),
            client.post(endpoint + "/tasks", json=task_input),
        )
        assert (
            duplicate.status_code == 202 and duplicate.json()["run_id"] == response.json()["run_id"]
        )
        assert response.status_code == 202, response.text
        task = response.json()
        assert task["status"] == "queued"
        conversation = await client.get(f"/api/v1/conversations/{task['conversation_id']}")
        assert (
            conversation.status_code == 200 and conversation.json()["id"] == task["conversation_id"]
        )
        inbox = await client.get("/api/v1/conversations?customer_only=true")
        assert task["conversation_id"] not in {item["id"] for item in inbox.json()["items"]}
        run = await runtime.repository.get(task["run_id"], settings.tenant_id)
        assert run["config"]["agent"]["id"] == second["id"]
        replay = await client.post(endpoint + "/tasks", json=task_input)
        assert replay.json()["run_id"] == task["run_id"]
        conflict = await client.post(endpoint + "/tasks", json={**task_input, "content": "Other"})
        assert conflict.status_code == 409
        assert len((await client.get(endpoint + "/tasks")).json()) == 1
        viewer = {"Authorization": "Bearer platform-viewer"}
        assert (await client.get(endpoint + "/tasks", headers=viewer)).json() == []
        assert (
            await client.post(endpoint + "/tasks", json=task_input, headers=viewer)
        ).status_code == 403

        assert (
            await client.patch(
                f"/api/v1/agents/{second['id']}/work-status", json={"enabled": False}
            )
        ).status_code == 200
        next_task = {"id": str(uuid4()), "content": "Follow-up"}
        denied = await client.post(endpoint + "/tasks", json=next_task)
        assert denied.status_code == 409
        assert len((await client.get(endpoint + "/tasks")).json()) == 1
        updated = await client.put(
            endpoint, json={**body, "default_agent_id": first["id"], "revision": team["revision"]}
        )
        assert updated.status_code == 200, updated.text
        assert (
            await client.put(
                endpoint,
                json={**body, "default_agent_id": first["id"], "revision": team["revision"]},
            )
        ).status_code == 409
        response = await client.post(endpoint + "/tasks", json=next_task)
        assert response.status_code == 202, response.text
        run = await runtime.repository.get(response.json()["run_id"], settings.tenant_id)
        assert run["config"]["agent"]["id"] == first["id"]

        async def finish(rid, result="fixture answer"):
            async with runtime.repository.engine.begin() as c:
                await c.execute(
                    text("""UPDATE runtime_runs SET status='completed',output=:answer,
                    finished_at=now() WHERE id=:run"""),
                    {"run": UUID(rid), "answer": result},
                )

        await finish(task["run_id"])
        records = (await client.get(endpoint + "/tasks")).json()
        completed_task = next(row for row in records if row["id"] == task_input["id"])
        assert completed_task["status"] == "completed"
        assert completed_task["output"]
        assert completed_task["materials"] == task_input["materials"]
        history = await client.get(f"/api/v1/conversations/{task['conversation_id']}/history")
        assert "Evidence 42" in history.json()["items"][0]["content"]
        result_page = await client.get("/api/v1/team-tasks?status=completed&q=fixture")
        assert result_page.json()["items"][0]["output_preview"] == "fixture answer"
        detail = endpoint + "/tasks/" + task["id"]
        assert (await client.get(detail, headers=viewer)).status_code == 404
        assert (await client.get("/api/v1/team-tasks?q=brief.md&delivery=pending")).json()[
            "total"
        ] == 1
        assert (await client.get("/api/v1/team-tasks?q=brief.md", headers=viewer)).json()[
            "total"
        ] == 0
        decision = {"id": str(uuid4()), "action": "approve", "note": "checked"}
        assert (
            await client.post(detail + "/control", json=decision, headers=viewer)
        ).status_code == 403
        assert (
            await client.post(detail + "/control", json={**decision, "action": "accept"})
        ).status_code == 409
        for _ in range(2):
            response_review = await client.post(detail + "/control", json=decision)
            assert response_review.status_code == 200, response_review.text
            assert len(response_review.json()["reviews"]) == 1
        accepted = await client.post(
            detail + "/control", json={"id": str(uuid4()), "action": "accept"}
        )
        assert accepted.json()["delivery"] == "accepted"
        assert (
            await client.post(
                detail + "/control", json={"id": str(uuid4()), "action": "return", "note": "late"}
            )
        ).status_code == 409
        invalid = {
            **task_input,
            "id": str(uuid4()),
            "materials": [{"name": "../bad.exe", "text": "bad"}],
        }
        assert (await client.post(endpoint + "/tasks", json=invalid)).status_code == 422
        activity = (await client.get(f"/api/v1/agents/{second['id']}/activity")).json()
        assert activity["summary"]["completed"] == 1
        assert activity["items"][0]["id"] == task["run_id"]
        await finish(response.json()["run_id"])
        await client.patch(f"/api/v1/agents/{second['id']}/work-status", json={"enabled": True})
        for mode in ("serial", "parallel"):
            payload = {
                "id": str(uuid4()),
                "content": "Report",
                "mode": mode,
                "assignments": [
                    {"agent_id": agent["id"], "instruction": "Investigate"}
                    for agent in (first, second)
                ],
            }
            result = await client.post(endpoint + "/tasks", json=payload)
            assert result.status_code == 202, result.text
            steps = result.json()["steps"]
            assert len(steps) == 3 and ("run_id" in steps[1]) == (mode == "parallel")
            async with runtime.repository.engine.connect() as c:
                key = dict(
                    (
                        await c.execute(
                            text("SELECT team_id,id,created_by FROM ai_team_tasks WHERE id=:id"),
                            {"id": UUID(payload["id"])},
                        )
                    )
                    .mappings()
                    .one()
                )
            await finish(steps[0]["run_id"], "first finding")
            await team_dispatch.advance(runtime.groups.business, key)
            replay = (await client.post(endpoint + "/tasks", json=payload)).json()
            second_id = replay["steps"][1]["run_id"]
            if mode == "serial":
                run = await runtime.repository.get(second_id, settings.tenant_id)
                assert "first finding" in run["input"]
            assert replay["run_id"] is None
            await finish(second_id, "second finding")
            await asyncio.gather(
                team_dispatch.advance(runtime.groups.business, key),
                team_dispatch.advance(runtime.groups.business, key),
            )
            final = (await client.post(endpoint + "/tasks", json=payload)).json()
            assert final["run_id"] == final["steps"][-1]["run_id"]
            run = await runtime.repository.get(final["run_id"], settings.tenant_id)
            assert "first finding" in run["input"] and "second finding" in run["input"]
            await finish(final["run_id"])

        # A human plan cannot resume as an unbound service task, or retain a
        # removed action, even if the scheduler still holds the same revision.
        account = await invite(client, "team-worker", "operator")
        _, human = await activate(client, "team-worker", account["temporary_password"])
        human["X-Workspace-ID"] = "default"
        uid = UUID(account["member"]["id"])
        for fault in ("missing", "invalid", "revoked"):
            request = {**payload, "id": str(uuid4()), "mode": "serial"}
            accepted = await client.post(endpoint + "/tasks", headers=human, json=request)
            assert accepted.status_code == 202, accepted.text
            first_run = accepted.json()["steps"][0]["run_id"]
            await finish(first_run)
            human_key = {**key, "id": UUID(request["id"]), "created_by": f"enterprise:{uid}"}
            async with runtime.repository.engine.begin() as c:
                if fault == "revoked":
                    await c.execute(
                        text("DELETE FROM role_memberships WHERE user_id=:uid"), {"uid": uid}
                    )
                else:
                    await c.execute(
                        text("""UPDATE ai_team_tasks SET plan=jsonb_set(plan,'{identity}',CAST(:value AS jsonb))
                                WHERE id=:id"""),
                        {"value": "null" if fault == "missing" else "{}", "id": human_key["id"]},
                    )
            await team_dispatch.advance(runtime.groups.business, human_key)
            async with runtime.repository.engine.connect() as c:
                plan = await c.scalar(
                    text("SELECT plan FROM ai_team_tasks WHERE id=:id AND NOT pending"),
                    {"id": human_key["id"]},
                )
            assert plan["failure"] == "ai_team_authorization_changed"
            assert "run_id" not in plan["steps"][1]

        await _verify_independent_task_actions(
            client, runtime, settings.tenant_id, endpoint, human, uid, finish, detail
        )

        # A fresh scheduler instance must pick up a persisted plan without an open page.
        payload.update(id=str(uuid4()), mode="serial")
        persisted = (await client.post(endpoint + "/tasks", json=payload)).json()
        await finish(persisted["steps"][0]["run_id"])
        scheduler = asyncio.create_task(team_dispatch.serve(runtime.groups.business))
        try:
            async with asyncio.timeout(15):
                while True:
                    history = (await client.get(endpoint + "/tasks")).json()
                    resumed = next(item for item in history if item["id"] == payload["id"])
                    if resumed["steps"][1].get("run_id"):
                        break
                    await asyncio.sleep(0.3)
        finally:
            scheduler.cancel()
            await asyncio.gather(scheduler, return_exceptions=True)
        await finish(resumed["steps"][1]["run_id"])
        await team_dispatch.advance(runtime.groups.business, {**key, "id": UUID(payload["id"])})
        resumed = (await client.post(endpoint + "/tasks", json=payload)).json()
        await finish(resumed["run_id"])

        # Failed children never trigger a summary, even when another child succeeds.
        payload.update(id=str(uuid4()), mode="parallel")
        failed_plan = (await client.post(endpoint + "/tasks", json=payload)).json()
        await finish(failed_plan["steps"][0]["run_id"])
        async with runtime.repository.engine.begin() as c:
            await c.execute(
                text("UPDATE runtime_runs SET status='failed',finished_at=now() WHERE id=:id"),
                {"id": UUID(failed_plan["steps"][1]["run_id"])},
            )
        await team_dispatch.advance(runtime.groups.business, {**key, "id": UUID(payload["id"])})
        failure = (await client.post(endpoint + "/tasks", json=payload)).json()
        assert failure["failure"] == "ai_team_step_failed" and failure["run_id"] is None

        # A retry is a linked attempt. Completed contributors must not run twice.
        control = endpoint + "/tasks/" + payload["id"] + "/control"
        command = {"action": "retry", "id": str(uuid4())}
        retried = await client.post(control, json=command)
        assert retried.status_code == 200, retried.text
        retry = retried.json()
        assert retry["previous_id"] == payload["id"]
        assert retry["steps"][0]["run_id"] == failed_plan["steps"][0]["run_id"]
        assert retry["steps"][0]["reused"]
        assert retry["steps"][1]["run_id"] != failed_plan["steps"][1]["run_id"]
        assert (await client.post(control, json=command)).json()["id"] == retry["id"]
        detail_path = endpoint + "/tasks/" + retry["id"]
        assert (await client.get(detail_path, headers=viewer)).status_code == 404
        assert (
            await client.post(detail_path + "/control", json=command, headers=viewer)
        ).status_code == 403
        cancel = {"id": str(uuid4()), "action": "cancel"}
        cancelled = await client.post(detail_path + "/control", json=cancel)
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["status"] == "cancelled" and not cancelled.json()["run_id"]
        assert any(e["type"] == "run.cancelled" for e in cancelled.json()["events"])
        assert (await client.post(detail_path + "/control", json=cancel)).json()[
            "status"
        ] == "cancelled"
        page = await client.get(
            "/api/v1/team-tasks",
            params={
                "size": 1,
                "team": team["id"],
                "status": "cancelled",
                "employee": retry["agent_name"],
                "start": "2020-01-01T00:00:00Z",
            },
        )
        assert page.status_code == 200, page.text
        assert page.json()["items"][0]["id"] == retry["id"]
        assert (await client.get("/api/v1/team-tasks?managed=true", headers=viewer)).json()[
            "total"
        ] == 0
        # Inspect manager summaries inside a rolled-back fixture transaction.
        async with runtime.repository.engine.connect() as c:
            owner = uuid4()
            await c.execute(
                text("""INSERT INTO enterprise_users(id,tenant_id,name)
                VALUES (:owner,:tenant,'Team owner')"""),
                {"owner": owner, "tenant": settings.tenant_id},
            )
            await c.execute(
                text(
                    """UPDATE ai_teams SET owner_agent_id=NULL,owner_user_id=:owner WHERE id=:id"""
                ),
                {"owner": owner, "id": UUID(team["id"])},
            )
            scope = BusinessScope(tenant_id=settings.tenant_id)
            filters = {
                "team": UUID(team["id"]),
                "employee": "",
                "status": "",
                "start": None,
                "end": None,
                "page": 1,
                "size": 1,
                "managed": True,
            }
            summary = await teams.task_page(c, scope, "different-actor", str(owner), **filters)
            assert "preview" not in summary["items"][0]
            assert summary["total"] > 1 and not summary["items"][0]["mine"]
            assert not set(summary["items"][0]).intersection(
                {"content", "output", "steps", "events", "created_by", "conversation_id"}
            )
            second_page = await teams.task_page(
                c, scope, "different-actor", str(owner), **{**filters, "page": 2}
            )
            assert second_page["items"][0]["id"] != summary["items"][0]["id"]
            with pytest.raises(DomainError, match="ai_team_task_not_found"):
                await teams.task_detail(
                    c, scope, UUID(team["id"]), UUID(retry["id"]), "different-actor"
                )
            await c.rollback()

        rerun = await client.post(control, json={"action": "rerun", "id": str(uuid4())})
        assert rerun.status_code == 200, rerun.text
        attempt = rerun.json()
        assert all(not item.get("reused") for item in attempt["steps"])
        async with runtime.repository.engine.begin() as c:
            await c.execute(
                text("UPDATE ai_team_tasks SET deadline_at=now()-interval '1 minute' WHERE id=:id"),
                {"id": UUID(attempt["id"])},
            )
        await team_dispatch.advance(runtime.groups.business, {**key, "id": UUID(attempt["id"])})
        expired = (await client.get(endpoint + "/tasks/" + attempt["id"])).json()
        assert expired["status"] == "timed_out" and expired["steps"][-1]["status"] == "skipped"
        assert all(step["status"] == "cancelled" for step in expired["steps"][:-1])

        await finish((await client.get(endpoint + "/tasks/" + next_task["id"])).json()["run_id"])
        review_path = endpoint + "/tasks/" + next_task["id"] + "/control"
        returned = await client.post(
            review_path, json={"id": str(uuid4()), "action": "return", "note": "more detail"}
        )
        assert returned.status_code == 200, returned.text
        revision = {"id": str(uuid4()), "action": "revise", "content": "Edited requirement"}
        revised = await client.post(review_path, json=revision)
        assert revised.status_code == 200, revised.text
        assert revised.json()["previous_id"] == next_task["id"]
        assert (await client.post(review_path, json=revision)).json()["id"] == revision["id"]
        assert (
            await client.post(review_path, json={**revision, "id": str(uuid4())})
        ).status_code == 409
        await finish(revised.json()["run_id"])
        # Running processes stay cancelling until the runtime confirms termination.
        live = (
            await client.post(endpoint + "/tasks", json={"id": str(uuid4()), "content": "Running"})
        ).json()
        async with runtime.repository.engine.begin() as c:
            await c.execute(
                text("UPDATE runtime_runs SET status='running' WHERE id=:id"),
                {"id": UUID(live["run_id"])},
            )
        path = endpoint + "/tasks/" + live["id"]
        stop = await client.post(path + "/control", json=cancel)
        assert stop.json()["status"] == "cancelling" and stop.json()["cancel_requested"]
        async with runtime.repository.engine.begin() as c:
            await c.execute(
                text("UPDATE runtime_runs SET status='cancelled',finished_at=now() WHERE id=:id"),
                {"id": UUID(live["run_id"])},
            )
        assert (await client.get(path)).json()["status"] == "cancelled"

        async with runtime.repository.engine.begin() as c:
            await c.execute(
                text("""UPDATE runtime_runs SET status='failed',error_code='cancellation_unconfirmed'
                WHERE id=:id"""),
                {"id": UUID(live["run_id"])},
            )
        unconfirmed = (await client.get(path)).json()
        assert (
            unconfirmed["status"] == "failed"
            and unconfirmed["failure"] == "cancellation_unconfirmed"
        )
        for operation in ("retry", "rerun"):
            blocked = await client.post(
                path + "/control", json={"action": operation, "id": str(uuid4())}
            )
            assert blocked.status_code == 409 and "cancellation_unconfirmed" in blocked.text

        # A later employee change must stop the chain before the next run.
        payload.update(id=str(uuid4()), mode="serial")
        pending = (await client.post(endpoint + "/tasks", json=payload)).json()
        await client.patch(f"/api/v1/agents/{second['id']}/work-status", json={"enabled": False})
        await finish(pending["steps"][0]["run_id"])
        await team_dispatch.advance(runtime.groups.business, {**key, "id": UUID(payload["id"])})
        stopped = (await client.post(endpoint + "/tasks", json=payload)).json()
        assert stopped["status"] == "failed"
        assert stopped["failure"] == "ai_team_executor_unavailable"
        assert all("run_id" not in step for step in stopped["steps"][1:])

        await client.patch(f"/api/v1/agents/{second['id']}/work-status", json={"enabled": True})
        payload.update(id=str(uuid4()))
        drift = (await client.post(endpoint + "/tasks", json=payload)).json()
        # Simulate publication of a new, non-CLI version in an open form.
        async with runtime.repository.engine.begin() as c:
            await c.execute(
                text("""INSERT INTO agent_versions(agent_id,version,config,tool_snapshot)
                SELECT agent_id,version+1,'{"system_prompt":"Legacy","tool_names":[]}'::jsonb,tool_snapshot
                FROM agent_versions WHERE agent_id=:id AND version=1"""),
                {"id": UUID(first["id"])},
            )
            await c.execute(
                text("UPDATE agents SET published_version=2 WHERE id=:id"),
                {"id": UUID(first["id"])},
            )
        await finish(drift["steps"][0]["run_id"])
        await team_dispatch.advance(runtime.groups.business, {**key, "id": UUID(payload["id"])})
        changed = (await client.post(endpoint + "/tasks", json=payload)).json()
        assert changed["status"] == "failed" and "run_id" not in changed["steps"][1]
        legacy = (await client.get(endpoint)).json()
        assert not legacy["executor_eligible"] and legacy["engine_label"] == "ReAct"
        before = await counts()
        denied = await client.post(
            endpoint + "/tasks", json={"id": str(uuid4()), "content": "blocked"}
        )
        assert denied.status_code == 409 and "ai_team_codex_cli_required" in denied.text
        assert await counts() == before
        replay = await client.post(endpoint + "/tasks", json=next_task)
        assert replay.json()["run_id"] == response.json()["run_id"]
        metadata = {
            **body,
            "default_agent_id": first["id"],
            "revision": legacy["revision"],
            "name": "Renamed",
        }
        renamed = await client.put(endpoint, json=metadata)
        assert renamed.status_code == 200 and not renamed.json()["executor_eligible"]
        await client.patch(f"/api/v1/agents/{second['id']}/work-status", json={"enabled": True})
        repaired = await client.put(endpoint, json={**body, "revision": renamed.json()["revision"]})
        assert repaired.json()["executor_eligible"]
        before = await counts()
        denied = await client.post(endpoint + "/tasks", json={**payload, "id": str(uuid4())})
        assert denied.status_code == 409 and await counts() == before
    finally:
        async with runtime.repository.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM ai_teams WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )


async def _verify_independent_task_actions(
    client, runtime, tenant, endpoint, headers, uid, finish, foreign_detail
) -> None:
    role = uuid4()
    engine = runtime.repository.engine
    async with engine.begin() as c:
        await c.execute(
            text("INSERT INTO roles(id,tenant_id,name) VALUES (:id,:tenant,'Team worker')"),
            {"id": role, "tenant": tenant},
        )
        await c.execute(
            text("""INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id)
                    VALUES (:id,:uid,'customer-service','default')"""),
            {"id": role, "uid": uid},
        )

    async def grant(action: str) -> None:
        async with engine.begin() as c:
            await c.execute(text("DELETE FROM role_actions WHERE role_id=:id"), {"id": role})
            await c.execute(
                text("""INSERT INTO role_actions(role_id,action_code,business_id,workspace_id)
                        VALUES (:id,:action,'customer-service','default')"""),
                {"id": role, "action": action},
            )
        me = await client.get("/api/v1/me", headers=headers)
        assert me.json()["permissions"] == [action]

    async def assert_binding(run_id: str, action: str) -> None:
        async with engine.connect() as c:
            binding = await c.scalar(
                text("SELECT authorization_binding FROM runtime_runs WHERE id=:id"),
                {"id": UUID(run_id)},
            )
        assert binding["required_action"] == action and binding["principal_id"] == str(uid)

    await grant("team.task.submit")
    body = {"id": str(uuid4()), "content": "Independent team task"}
    accepted = await client.post(endpoint + "/tasks", headers=headers, json=body)
    assert accepted.status_code == 202, accepted.text
    run_id = accepted.json()["run_id"]
    await assert_binding(run_id, "team.task.submit")
    await finish(run_id)
    control = endpoint + "/tasks/" + body["id"] + "/control"

    async def decide(action: str, expected: int, path: str = control):
        response = await client.post(
            path, headers=headers, json={"action": action, "id": str(uuid4())}
        )
        assert response.status_code == expected, response.text
        return response.json()

    for action in ("cancel", "retry", "rerun", "revise", "approve", "accept", "return"):
        await decide(action, 403)
    await grant("team.task.control")
    await decide("approve", 403)
    rerun = await decide("rerun", 200)
    await assert_binding(rerun["run_id"], "team.task.control")
    await finish(rerun["run_id"])
    await grant("team.task.review")
    assert (await client.post(endpoint + "/tasks", headers=headers, json=body)).status_code == 403
    await decide("rerun", 403)
    await decide("approve", 404, foreign_detail + "/control")
    assert (await decide("approve", 200))["delivery"] == "approved"
    assert (await decide("accept", 200))["delivery"] == "accepted"


async def test_agent_records_sources_and_full_history(platform):
    client, runtime, _settings = platform
    from test_access_control import activate, invite

    member = await invite(client, "playground-owner", "operator")
    _, owner_headers = await activate(client, "playground-owner", member["temporary_password"])
    owner_headers["X-Workspace-ID"] = "default"

    agent, _ = await create_agent(client)
    other, _ = await create_agent(client)
    rows = []
    for aid, source in [
        (agent["id"], "business"),
        (agent["id"], "playground"),
        (other["id"], "playground"),
    ]:
        response = await client.post(
            "/api/v1/conversations",
            headers=owner_headers if source == "playground" else None,
            json={"external_id": str(uuid4()), "agent_id": aid, "source": source},
        )
        assert response.status_code == 201, response.text
        rows.append(response.json())
    endpoint = f"/api/v1/agents/{agent['id']}/conversations"
    result = (await client.get(endpoint + "?page_size=1", headers=owner_headers)).json()
    assert result["total"] == 2 and len(result["items"]) == 1
    result = (await client.get(endpoint + "?source=playground", headers=owner_headers)).json()
    assert [x["id"] for x in result["items"]] == [rows[1]["id"]]
    assert (await client.get(endpoint + "?source=business", headers=owner_headers)).json()["items"][
        0
    ]["id"] == rows[0]["id"]
    assert (
        await client.get(endpoint, params={"q": rows[1]["external_id"]}, headers=owner_headers)
    ).json()["total"] == 1
    # The record list names the engine that actually served the latest run, so
    # a republished agent does not retroactively relabel its own history. A row
    # without any run stays empty rather than borrowing the agent's engine.
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text(
                """INSERT INTO runtime_runs(id,conversation_id,tenant_id,input,config,status,queue_expires_at)
                VALUES(gen_random_uuid(),:cid,:tenant,'probe',
                '{"agent":{"config":{"engine":{"engine_id":"codex","protocol_id":"cli_exec"}}}}'::jsonb,
                'completed',now())"""
            ),
            {"cid": rows[0]["id"], "tenant": _settings.tenant_id},
        )
    listed = (await client.get(endpoint + "?source=business", headers=owner_headers)).json()[
        "items"
    ][0]
    assert listed["last_engine_id"] == "codex" and listed["last_engine_protocol"] == "cli_exec"
    assert listed["session_mode"] == "ephemeral"
    unrun = (await client.get(endpoint + "?source=playground", headers=owner_headers)).json()[
        "items"
    ][0]
    assert unrun["last_engine_id"] is None and unrun["last_engine_protocol"] is None
    cid = rows[1]["id"]
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("""INSERT INTO conversation_messages(id,conversation_id,role,content)
            SELECT gen_random_uuid(),:cid,'user','message-' || n FROM generate_series(1,225) AS n"""),
            {"cid": cid},
        )
    history = []
    before = None
    while True:
        response = await client.get(
            f"/api/v1/conversations/{cid}/history",
            params={"before": before} if before else {},
            headers=owner_headers,
        )
        assert response.status_code == 200, response.text
        data = response.json()
        history = data["items"] + history
        if not data["has_more"]:
            break
        before = data["items"][0]["seq"]
    assert len(history) == 225 and len({x["id"] for x in history}) == 225
    assert [x["seq"] for x in history] == sorted(x["seq"] for x in history)
    with pytest.raises(DomainError) as exc:
        await runtime.groups.business.conversations.history("other-tenant", cid)
    assert exc.value.status == 404
    with pytest.raises(DomainError) as exc:
        await runtime.groups.business.conversations.agent_records("other-tenant", agent["id"])
    assert exc.value.status == 404
    viewer = {"Authorization": "Bearer platform-viewer"}
    assert (await client.get(endpoint, headers=viewer)).status_code == 200
    assert (
        await client.post(
            "/api/v1/conversations",
            headers=viewer,
            json={"external_id": str(uuid4()), "agent_id": agent["id"], "source": "playground"},
        )
    ).status_code == 403


async def test_playground_requires_available_published_agent(platform):
    client, _, _ = platform
    from test_access_control import activate, invite

    # A playground conversation is a console chat, so it is only usable when a
    # human principal owns it. Every accepted case below signs in.
    member = await invite(client, "playground-requester", "operator")
    _, headers = await activate(client, "playground-requester", member["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, _ = await create_agent(client, publish=False)
    body = {"external_id": str(uuid4()), "agent_id": agent["id"], "source": "playground"}
    assert (
        await client.post("/api/v1/conversations", headers=headers, json=body)
    ).status_code == 409
    assert (
        await client.post(
            "/api/v1/conversations",
            headers=headers,
            json={"external_id": str(uuid4()), "source": "playground"},
        )
    ).status_code == 422
    assert (
        await client.post(
            "/api/v1/conversations", headers=headers, json={**body, "source": "unknown"}
        )
    ).status_code == 422
    # Service tokens and service credentials resolve no principal. Such a row
    # would carry a NULL owner, and the ownership gate never treats an unowned
    # playground row as shared, so the row could be created but never reopened.
    denied = await client.post("/api/v1/conversations", json=body)
    assert denied.status_code == 403, denied.text
    assert denied.json()["detail"] == "playground_owner_required"
    await client.post(f"/api/v1/agents/{agent['id']}/publish", json={"revision": 1})
    assert (
        await client.post("/api/v1/conversations", headers=headers, json=body)
    ).status_code == 201
    await client.patch(
        f"/api/v1/agents/{agent['id']}/archive", json={"archived": True, "revision": 1}
    )
    assert (
        await client.post(
            "/api/v1/conversations",
            headers=headers,
            json={**body, "external_id": str(uuid4())},
        )
    ).status_code == 409


async def test_workspace_history_scoped_to_creator(platform):
    client, _, _ = platform
    agent, _ = await create_agent(client)
    headers = {"X-Workspace-ID": "default"}
    body = {"external_id": str(uuid4()), "agent_id": agent["id"], "channel": "workspace"}
    created = await client.post("/api/v1/conversations", json=body, headers=headers)
    assert created.status_code == 201, created.text
    path = "/api/v1/conversations?workspace_history=true"
    history = (await client.get(path, headers=headers)).json()
    assert history["total"] == 1 and history["items"][0]["id"] == created.json()["id"]
    other = await client.get(path, headers={**headers, "Authorization": "Bearer platform-viewer"})
    assert other.json()["total"] == 0
