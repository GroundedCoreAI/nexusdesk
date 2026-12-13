from uuid import uuid4

import pytest
from sqlalchemy import text
from test_platform_postgres import create_agent, execute_next
from test_platform_postgres import platform as _platform

from agent_platform.core_platform.platform_services.persistence.store import DomainError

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


async def test_ai_team_persists_members_and_dispatches_to_current_executor(platform):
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
    response = await client.post(base, json=body)
    assert response.status_code == 201, response.text
    team = response.json()
    endpoint = f"{base}/{team['id']}"
    task_input = {"id": str(uuid4()), "content": "Hello"}
    try:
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
        response = await client.post(endpoint + "/tasks", json=task_input)
        assert response.status_code == 202, response.text
        task = response.json()
        assert task["status"] == "queued"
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
        completed = await execute_next(runtime, settings)
        assert str(completed["id"]) == task["run_id"]
        records = (await client.get(endpoint + "/tasks")).json()
        completed_task = next(row for row in records if row["id"] == task_input["id"])
        assert completed_task["status"] == "completed"
        assert completed_task["output"]
        activity = (await client.get(f"/api/v1/agents/{second['id']}/activity")).json()
        assert activity["summary"]["completed"] == 1
        assert activity["items"][0]["id"] == task["run_id"]
    finally:
        async with runtime.repository.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM ai_teams WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )


async def test_agent_records_sources_and_full_history(platform):
    client, runtime, _settings = platform
    from test_access_control import activate, invite

    member = await invite(client, "playground-owner", "operator")
    _, owner_headers = await activate(client, "playground-owner", member["temporary_password"])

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
    listed = (await client.get(endpoint + "?source=business", headers=owner_headers)).json()["items"][0]
    assert listed["last_engine_id"] == "codex" and listed["last_engine_protocol"] == "cli_exec"
    assert listed["session_mode"] == "ephemeral"
    unrun = (await client.get(endpoint + "?source=playground", headers=owner_headers)).json()["items"][0]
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
