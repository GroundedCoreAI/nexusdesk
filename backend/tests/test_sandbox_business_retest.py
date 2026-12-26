"""F6 application regressions. Normal pytest never contacts an execution server."""

import asyncio
import hashlib
import json
import secrets
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from opensandbox.exceptions.sandbox import SandboxApiException
from pydantic import SecretStr
from sqlalchemy import text
from test_access_control import activate, invite
from test_platform_postgres import create_agent
from test_skill_library_api_postgres import (
    build_package,
    create_with_definition,
    make_definition,
    package_storage,
    skill_platform,
    skill_platform_base,
    upload_package,
)

from agent_platform.business_capabilities.skill_library import sandbox
from agent_platform.core_platform.platform_services.integrations.sandbox.opensandbox_client import (
    Sandbox,
    SandboxManager,
)

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio]
__all__ = ["package_storage", "skill_platform", "skill_platform_base"]
FIXTURE = Path(__file__).resolve().parents[2] / "qa/opensandbox/fixture"
SCRIPT_HASH = "97b5f6c813f8f8dea5364bc307ff5d7180d7709e3df377f89648a88f08243a71"
STAGES = [
    "accepted",
    "creating",
    "created",
    "writing",
    "running",
    "validated",
    "destroying",
    "verified",
    "succeeded",
]


def _offline_sdk(monkeypatch, settings, script):
    """Replace only the provider boundary. Check actual file writes and argv, never run Python."""
    settings.opensandbox_endpoint = "https://offline.invalid"
    settings.opensandbox_image = "offline.invalid/python@sha256:" + "a" * 64
    settings.opensandbox_qualification = "b" * 64
    settings.opensandbox_api_key = SecretStr(secrets.token_hex(32))
    inventory = {}

    async def inspect(handle):
        if handle not in inventory:
            raise SandboxApiException(status_code=404)
        return inventory[handle]

    async def create(**kwargs):
        assert not inventory
        now = datetime.now(UTC)
        handle = str(uuid4())
        inventory[handle] = SimpleNamespace(
            id=handle,
            metadata=kwargs["metadata"],
            created_at=now,
            expires_at=now + kwargs["timeout"],
            image=SimpleNamespace(image=kwargs["image"]),
        )
        files = {}

        async def write(path, data, mode):
            files[path] = data

        async def run(args, handlers, opts):
            assert args == ["python3", "-I", "scripts/main.py"]
            assert opts.working_directory == "/workspace"
            assert files["/workspace/scripts/main.py"] == script
            assert json.loads(files["/workspace/input.json"]) == {"items": [1250, 1250]}
            line = SimpleNamespace(text='{"total_cents":2500}')
            await handlers.on_stdout(line)
            return SimpleNamespace(
                exit_code=0, error=None, logs=SimpleNamespace(stdout=[line], stderr=[])
            )

        return SimpleNamespace(
            id=handle,
            get_info=AsyncMock(return_value=inventory[handle]),
            files=SimpleNamespace(write_file=write),
            commands=SimpleNamespace(run=run),
            destroy=AsyncMock(side_effect=lambda: inventory.pop(handle)),
            close=AsyncMock(),
        )

    manager = SimpleNamespace(get_sandbox_info=inspect, close=AsyncMock())
    monkeypatch.setattr(Sandbox, "create", create)
    monkeypatch.setattr(SandboxManager, "create", AsyncMock(return_value=manager))
    return inventory


@pytest_asyncio.fixture
async def trial(skill_platform, package_storage, monkeypatch, request):
    api, services, settings = skill_platform
    monkeypatch.setattr(sandbox, "S3Archive", package_storage)
    script = (FIXTURE / "scripts/main.py").read_bytes()
    assert hashlib.sha256(script).hexdigest() == SCRIPT_HASH
    fixture = json.loads((FIXTURE / "input.json").read_bytes())
    assert fixture == {"items": [1250, 1250]}
    driver = getattr(request.config, "nexusdesk_retest", None)
    if driver and driver.live:
        driver.configure(settings)
        inventory = {}
    else:
        inventory = _offline_sdk(monkeypatch, settings, script)
    name = "trial-" + uuid4().hex[:10]
    member = await invite(api, name, "admin")
    _, headers = await activate(api, name, member["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, body = await create_agent(api, publish=False)
    config = body["config"]
    skill = await create_with_definition(
        api,
        make_definition(
            instructions="Calculate the two synthetic order lines.",
            dependencies={
                "model_profile_id": config["model_profile_id"],
                "model_profile_version": 1,
            },
        ),
    )
    archive = build_package(
        {
            "SKILL.md": b"---\nname: offline-sum\ndescription: Add synthetic order lines.\n"
            b"entrypoint: scripts/main.py\n---\n\nAdd cents.\n",
            "scripts/main.py": script,
        }
    )
    upload = await upload_package(api, skill["key"], archive)
    assert upload.status_code == 200
    skill = upload.json()
    digest = "sha256:" + hashlib.sha256(archive).hexdigest()
    assert skill["package"]["digest"] == digest
    approval = {
        "tenant": settings.tenant_id,
        "business": "customer-service",
        "workspace": "default",
        "actor": member["member"]["id"],
        "skill": skill["key"],
        "digest": digest,
        "endpoint": settings.opensandbox_endpoint,
        "image": settings.opensandbox_image,
        "access_profile": "docker-server-proxy-v1",
        "qualification": settings.opensandbox_qualification,
    }
    settings.skill_sandbox_approvals = []
    adapter = services.groups.business.skill_sandbox.jobs.client
    execute = adapter.execute
    created = asyncio.Event()
    resume = asyncio.Event()
    starts = []

    async def controlled(correlation, source, items, deadline, stage):
        if source != script or items != [1250, 1250]:
            raise ValueError("unreviewed fixture")
        starts.append(correlation)
        if driver:
            driver.intent(correlation)

        async def observe(phase, instance):
            await stage(phase, instance)
            if phase == "created":
                created.set()
                await asyncio.wait_for(resume.wait(), 10)

        return await execute(correlation, source, items, deadline, observe)

    monkeypatch.setattr(adapter, "execute", controlled)
    try:
        yield SimpleNamespace(
            api=api,
            services=services,
            settings=settings,
            headers=headers,
            name=name,
            agent=agent,
            config=config,
            skill=skill,
            approval=approval,
            fixture=fixture,
            starts=starts,
            driver=driver,
            created=created,
            resume=resume,
            objects=package_storage.objects,
        )
    finally:
        resume.set()
        settings.skill_sandbox_approvals = []
        assert not inventory


async def _history(trial, path):
    items = []
    params = {"limit": 2}
    for _ in range(32):
        page = await trial.api.get(path, headers=trial.headers, params=params)
        assert page.status_code == 200
        data = page.json()
        assert data["coverage"] == "complete"
        assert data["watermark"] == params.setdefault("watermark", data["watermark"])
        items.extend(data["items"])
        if not data["has_more"]:
            break
        params["after"] = data["next_after"]
    assert [s["step_seq"] for s in items] == list(range(1, params["watermark"] + 1))
    assert "1250" not in str([s["facts"] for s in items])
    return items


async def _jobs(trial):
    async with trial.services.repository.engine.connect() as conn:
        rows = (
            (
                await conn.execute(
                    text("""
            SELECT id, request_id, run_id, origin, status, cleanup, total_cents,
                   correlation_id, round, tool_index, handle, digest
            FROM sandbox_jobs WHERE tenant_id=:tenant ORDER BY created_at
        """),
                    {"tenant": trial.settings.tenant_id},
                )
            )
            .mappings()
            .all()
        )
    return [dict(row) for row in rows]


async def _finish(trial, url):
    async with asyncio.timeout(35):
        while True:
            response = await trial.api.get(url, headers=trial.headers)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            data = response.json()
            if data["cleanup"] != "pending":
                assert data["cleanup"] == "verified"
                return data
            await asyncio.sleep(0.1)


async def _other_workspace(t):
    """Synthetic fixture in the disposable test tenant, with no default membership."""
    from test_authorization_phase_0 import _seed_workspace

    user = await invite(t.api, "foreign-member", None)
    async with t.services.repository.engine.begin() as conn:
        await _seed_workspace(conn, t.settings.tenant_id, workspace_id="isolated")
        await conn.execute(
            text("SELECT assign_builtin_role(:uid,'operator','customer-service','isolated')"),
            {"uid": UUID(user["member"]["id"])},
        )
    _, headers = await activate(t.api, "foreign-member", user["temporary_password"])
    me = await t.api.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    assert [w["workspace_id"] for w in me.json()["eligible_workspaces"]] == ["isolated"]
    return headers | {"X-Workspace-ID": "isolated"}


async def _ownership_checks(t, location, other, outsider):
    matrix = []
    wrong = location.replace("/skills/" + t.skill["key"] + "/", "/skills/other-skill/")
    assert wrong != location
    for actor, headers in [
        ("owner", t.headers),
        ("colleague", other),
        ("X", outsider),
        ("X-default", outsider | {"X-Workspace-ID": "default"}),
    ]:
        for path in (location, wrong):
            if actor == "owner" and path == location:
                continue
            for operation, method, suffix in (
                ("status", "GET", ""),
                ("steps", "GET", "/steps"),
                ("cancel", "DELETE", ""),
            ):
                response = await t.api.request(method, path + suffix, headers=headers)
                assert response.status_code in {403, 404}
                assert not any(
                    value in response.text
                    for value in (
                        "total_cents",
                        "2500",
                        "step_seq",
                        "sandbox.",
                        '"status"',
                        '"cleanup"',
                        location.rsplit("/", 1)[1],
                    )
                )
                matrix.append(
                    {
                        "actor": actor,
                        "replaced": path == wrong,
                        "operation": operation,
                        "http": response.status_code,
                    }
                )
    return matrix


async def test_skill_order_retry_and_cancel(trial) -> None:
    """F6-01..05, 14. Block at created instead of guessing the race window."""
    t = trial
    url = f"/api/v1/skills/{t.skill['key']}/sandbox-runs"
    body = {
        "request_id": str(uuid4()),
        "revision": t.skill["draft_revision"],
        "digest": t.approval["digest"],
        "input": t.fixture,
    }

    async def send(**overrides):
        return await t.api.post(url, headers=t.headers, json={**body, **overrides})

    assert (await send()).status_code == 403
    t.settings.skill_sandbox_approvals = [
        dict(t.approval, origin="skill_test", revision=body["revision"])
    ]
    assert (await send(digest="sha256:" + "0" * 64)).status_code == 403
    assert (await send(revision=body["revision"] + 1)).status_code == 403
    (key,) = t.objects
    previous = t.objects[key]
    t.objects[key] = previous[:-1] + bytes([previous[-1] ^ 1])
    assert (await send()).status_code == 422
    t.objects[key] = previous
    assert not t.starts
    colleague = await invite(t.api, "other-reader", "admin")
    _, other = await activate(t.api, "other-reader", colleague["temporary_password"])
    other["X-Workspace-ID"] = "default"
    outsider = await _other_workspace(t)
    accepted = await send()
    assert accepted.status_code == 202
    location = accepted.headers["location"]
    assert location == url + "/" + body["request_id"]
    await asyncio.wait_for(t.created.wait(), 25)
    try:
        owner = await t.api.get(location, headers=t.headers)
        assert owner.status_code == 200 and owner.json()["status"] == "created"
        matrix = await _ownership_checks(t, location, other, outsider)
        reread = await t.api.get(location, headers=t.headers)
        assert reread.status_code == 200 and reread.json() == owner.json()
        assert (await send()).status_code == 202
        second = str(uuid4())
        busy = await send(request_id=second)
        assert busy.status_code == 429 and busy.json()["detail"] == "sandbox_capacity"
        assert len(t.starts) == 1
    finally:
        t.resume.set()
    final = await _finish(t, location)
    assert final["status"] == "succeeded" and final["total_cents"] == 2500
    assert (await send()).json()["total_cents"] == 2500
    conflict = await send(input={"items": [1250, 1251]})
    assert conflict.status_code == 409 and conflict.json()["detail"] == "sandbox_request_conflict"
    steps = await _history(t, location + "/steps")
    assert [s["kind"] for s in steps] == ["sandbox." + s for s in STAGES]
    assert len(t.starts) == 1
    t.created.clear()
    t.resume.clear()
    cancel = await send(request_id=second)
    assert cancel.status_code == 202
    await asyncio.wait_for(t.created.wait(), 25)
    target = cancel.headers["location"]
    deleted = await t.api.delete(target, headers=t.headers)
    assert deleted.status_code == 200
    stopped = await _finish(t, target)
    assert (
        stopped["cancelled"] and stopped["status"] == "cancelled" and stopped["total_cents"] is None
    )
    rows = await _jobs(t)
    assert len(rows) == len(t.starts) == 2
    assert all(r["origin"] == "skill_test" and r["run_id"] is None for r in rows)
    if t.driver:
        t.driver.append(
            {
                "event": "IT-1B-04",
                "request_id": body["request_id"],
                "job_id": rows[0]["id"],
                "owner_http": owner.status_code,
                "owner_after_http": reread.status_code,
                "owner_final": final["status"],
                "checks": matrix,
            }
        )
        t.driver.record(rows[:1], steps)
        t.driver.record(rows[1:], await _history(t, target + "/steps"))


async def _publish(t):
    from test_agent_config_execution_compat import _snapshot, _update_and_publish
    from test_skill_library_api_postgres import run_skill_test

    assert (await run_skill_test(t.api, t.skill, {}))["status"] == "passed"
    result = await t.api.post(
        f"/api/v1/skills/{t.skill['key']}/publish",
        json={"revision": t.skill["draft_revision"], "bump": "minor", "release_notes": "QA"},
    )
    assert result.status_code == 200
    t.config["skill_refs"] = [{"id": t.skill["id"], "version": 1}]
    await _update_and_publish(t.api, t.agent, t.config, 1)
    snap = await _snapshot(t.services, t.settings.tenant_id, t.agent["id"])
    assert snap["sandbox_pin"] == {
        "skill": t.skill["key"],
        "revision": 1,
        "digest": t.approval["digest"],
    }


async def _grant(t):
    from datetime import timedelta

    now = datetime.now(UTC)
    path = "/api/v1/authorization/grants"
    payload = {
        "subject_type": "USER",
        "subject_id": t.approval["actor"],
        "resource_type": "TOOL",
        "action": "INVOKE",
        "resource_id": "tool:skill.calculate",
        "resource_version": "v1",
        "effect": "ALLOW",
        "reason": "SANDBOX_TRIAL",
        "effective_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=3)).isoformat(),
    }
    denied = await t.api.post(path, headers=t.headers, json=payload)
    assert denied.status_code == 404 and denied.json()["detail"] == "RESOURCE_UNAVAILABLE"
    t.settings.skill_sandbox_approvals = [
        dict(t.approval, origin="live_run", agent_id=t.agent["id"], agent_version=1, revision=1)
    ]
    result = await t.api.post(path, headers=t.headers, json=payload)
    assert result.status_code == 201
    return path + "/" + result.json()["id"]


async def _conversation(t):
    from test_platform_postgres import execute_next

    key = str(uuid4())
    result = await t.api.post(
        "/api/v1/conversations",
        headers=t.headers,
        json={"external_id": key, "agent_id": t.agent["id"]},
    )
    assert result.status_code == 201
    response = await t.api.post(
        "/api/v1/runs",
        headers=t.headers,
        json={"conversation_id": key, "message": "Total two synthetic items in cents."},
    )
    assert response.status_code == 202
    row = await execute_next(t.services, t.settings)
    assert str(row["id"]) == response.json()["id"]
    assert row["status"] == "completed", row["error_code"]
    return row


async def test_employee_order_grant_replay_and_revocation(trial, monkeypatch) -> None:
    """Force a tool attempt even after revocation. A completed parent alone proves nothing."""
    from langchain_core.messages import AIMessage, ToolMessage
    from test_access_control import login

    from agent_platform.applications.platform_runtime.runtime_factory import RuntimeFactory

    t = trial
    await _publish(t)
    grant = await _grant(t)
    feedback = []

    async def infer(messages):
        if isinstance(messages[-1], ToolMessage):
            observation = json.loads(messages[-1].content)
            feedback.append(observation)
            if not observation["ok"]:
                return AIMessage(content="Unavailable")
            cents = observation["data"]["total_cents"]
            return AIMessage(content=f"CNY {cents // 100}.{cents % 100:02d}")
        return AIMessage(
            content="", tool_calls=[{"name": "sandbox_calculate", "args": t.fixture, "id": "order"}]
        )

    monkeypatch.setattr(
        RuntimeFactory, "bound_model", lambda *a, **kw: SimpleNamespace(ainvoke=infer)
    )
    t.resume.set()
    row = await _conversation(t)
    assert row["output"] == "CNY 25.00"
    assert row["config"]["agent"]["version"] == 1
    assert feedback[-1]["ok"] and feedback[-1]["data"] == {"total_cents": 2500}
    url = f"/api/v1/observability/runs/{row['id']}/steps"
    steps = await _history(t, url)
    expected = [
        "run.queued",
        "run.started",
        "model.started",
        "model.completed",
        "route.tools",
        "tool.requested",
        "tool.dispatched",
        "tool.started",
        *("sandbox." + s for s in STAGES),
        "tool.completed",
        "feedback.inserted",
        "model.started",
        "feedback.consumed",
        "model.completed",
        "route.final",
        "run.completed",
    ]
    assert [step["kind"] for step in steps] == expected
    assert [s["round"] for s in steps if s["kind"] == "model.started"] == [1, 2]
    jobs = await _jobs(t)
    (job,) = jobs
    assert job["origin"] == "live_run" and job["run_id"] == row["id"]
    assert (job["round"], job["tool_index"]) == (1, 1)
    assert job["total_cents"] == 2500 and job["cleanup"] == "verified"
    assert all(
        s["facts"]["job_id"] == str(job["id"]) for s in steps if s["kind"].startswith("sandbox.")
    )
    assert (await t.api.delete(grant, headers=t.headers)).status_code == 204
    denied = await _conversation(t)
    assert denied["output"] == "Unavailable" and feedback[-1]["error"] == "GRANT_DENY"
    _, t.headers = await login(t.api, t.name)
    t.headers["X-Workspace-ID"] = "default"
    assert await _history(t, url) == steps
    assert await _jobs(t) == jobs and len(t.starts) == 1
    if t.driver:
        t.driver.record(jobs, steps)

    # A separate approved run loses authorization between creation and the first file write.
    t.settings.skill_sandbox_approvals = []
    grant = await _grant(t)
    t.created.clear()
    t.resume.clear()
    async with asyncio.TaskGroup() as group:
        running = group.create_task(_conversation(t))
        await asyncio.wait_for(t.created.wait(), 25)
        # Read through another connection while the provider is paused in created().
        prior, paused = await _jobs(t)
        assert prior == job and paused["status"] == "created" and paused["handle"]
        async with t.services.repository.engine.connect() as conn:
            checkpoint = (
                (
                    await conn.execute(
                        text("""
                SELECT s.step_seq, s.kind, s.created_at FROM execution_steps s
                JOIN execution_step_streams st ON st.id=s.stream_id
                WHERE st.run_id=:run AND s.facts->>'job_id'=:job
                ORDER BY s.step_seq DESC LIMIT 1
            """),
                        {"run": paused["run_id"], "job": str(paused["id"])},
                    )
                )
                .mappings()
                .one()
            )
        assert checkpoint["kind"] == "sandbox.created"
        revoked = await t.api.delete(grant, headers=t.headers)
        assert revoked.status_code == 204
        revoked_at = datetime.now(UTC)
        assert (await _jobs(t))[-1] == paused and not t.resume.is_set()
        resumed_at = datetime.now(UTC)
        t.resume.set()
    interrupted = running.result()
    assert interrupted["output"] == "Unavailable"
    failure_steps = await _history(t, f"/api/v1/observability/runs/{interrupted['id']}/steps")
    kinds = [s["kind"] for s in failure_steps]
    assert "sandbox.failed" in kinds and "sandbox.running" not in kinds
    assert "sandbox.validated" not in kinds
    rows = await _jobs(t)
    assert len(rows) == len(t.starts) == 2
    assert rows[-1]["status"] == "failed" and rows[-1]["total_cents"] is None
    assert rows[-1]["cleanup"] == "verified"
    if t.driver:
        t.driver.record(rows[-1:], failure_steps)
    failed = rows[-1]
    assert failed["id"] == paused["id"] and failed["run_id"] == interrupted["id"]
    assert failed["handle"] == paused["handle"]
    if t.driver:
        t.driver.append(
            {
                "event": "F6-16",
                "run_id": failed["run_id"],
                "job_id": failed["id"],
                "handle": failed["handle"],
                "checkpoint": dict(checkpoint),
                "revoke_http": revoked.status_code,
                "revoked_at": revoked_at,
                "resumed_at": resumed_at,
                "status": failed["status"],
                "total_cents": failed["total_cents"],
                "cleanup": failed["cleanup"],
                "stages": [k for k in kinds if k.startswith("sandbox.")],
            }
        )

    # Republish the employee, leaving the authorization pinned to version one.
    from test_agent_config_execution_compat import _snapshot, _update_and_publish

    t.settings.skill_sandbox_approvals = []
    grant = await _grant(t)
    newer = {**t.config, "system_prompt": "Revised synthetic order calculation."}
    await _update_and_publish(t.api, t.agent, newer, 2)
    old, latest = [
        await _snapshot(t.services, t.settings.tenant_id, t.agent["id"], version)
        for version in (1, 2)
    ]
    (approval,) = t.settings.skill_sandbox_approvals
    assert approval["agent_version"] == old["version"] == 1 and latest["version"] == 2
    assert old["sandbox_pin"] == latest["sandbox_pin"] == row["config"]["agent"]["sandbox_pin"]
    assert old["sandbox_pin"]["digest"] == approval["digest"] == job["digest"]
    new_run = await _conversation(t)
    assert new_run["config"]["agent"]["version"] == 2
    assert new_run["output"] == "Unavailable"
    assert new_run["config"]["agent"]["sandbox_pin"] == latest["sandbox_pin"]
    assert await _jobs(t) == rows and len(t.starts) == 2
    assert await _history(t, url) == steps
    if t.driver:
        t.driver.append(
            {
                "event": "F6-11",
                "approved_version": approval["agent_version"],
                "digest": approval["digest"],
                "original": {
                    "version": old["version"],
                    "run_id": row["id"],
                    "job_id": job["id"],
                    "status": job["status"],
                    "replay_unchanged": True,
                },
                "published": {
                    "version": latest["version"],
                    "run_id": new_run["id"],
                    "jobs_created": len(await _jobs(t)) - len(rows),
                    "result": "unavailable",
                },
            }
        )
    assert (await t.api.delete(grant, headers=t.headers)).status_code == 204


async def test_scripted_order_is_not_a_calculation(trial) -> None:
    """Same total as F6-01 and F6-08, but only a synthetic effect and no job."""
    from test_service_application_v2_services import _add_http_connection, _create_application

    t = trial
    agent, _ = await create_agent(t.api, ["ticket_lookup"])
    app = await _create_application(t.api, agent)
    await _add_http_connection(t.api, app["key"])
    path = "/api/v1/service-apps/" + app["key"]
    created = await t.api.post(
        path + "/skills",
        json={
            "key": "ticket_lookup",
            "name": "Order lookup",
            "type": "query",
            "connection_key": "orders",
            "parameters": {"type": "object", "additionalProperties": False, "properties": {}},
            "result_schema": {"type": "object", "additionalProperties": True},
        },
    )
    assert created.status_code == 201, created.text
    path += "/simulations"
    snapshot = await t.api.get(path + "/snapshot", headers=t.headers)
    assert snapshot.status_code == 200
    result = await t.api.post(
        path,
        headers=t.headers,
        json={"scenario": "lookup-v1", "mode": "scripted", "digest": snapshot.json()["digest"]},
    )
    assert result.status_code == 200
    data = result.json()
    assert data["status"] == "completed" and data["effects"] == ["simulated_read"]
    assert data["fixture_result"]["total_cents"] == 2500
    assert not t.starts and not await _jobs(t)
    steps = await _history(t, "/api/v1" + data["steps_url"])
    assert not any(step["kind"].startswith("sandbox.") for step in steps)
    if t.driver:
        t.driver.record([], steps)
