"""Line C. Independent transactions on a migrated, disposable PostgreSQL database."""

import asyncio
import json
import os
import secrets
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.applications.platform_runtime.api.sandbox_gateway import (
    Destinations,
    private_apps,
)
from agent_platform.core_platform.agent_execution.credentials.broker import (
    ExecutionCredentialBroker,
)
from agent_platform.core_platform.agent_execution.credentials.repository import (
    ExecutionCredentialRepository,
)
from agent_platform.core_platform.agent_execution.credentials.sandbox import (
    GrantPlan,
    SandboxAuthority,
)
from agent_platform.core_platform.agent_execution.credentials.vault import ExecutionCredentialVault
from agent_platform.core_platform.authorization import bindings
from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import (
    Attempt,
    Claim,
    CodexRuns,
)
from agent_platform.core_platform.platform_services.model_gateway.codex_route import (
    CodexProviderResolver,
)
from agent_platform.core_platform.platform_services.model_gateway.sandbox import SandboxInference
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.policy_harness.service import ExecutionPolicy
from agent_platform.core_platform.tool_gateway.sandbox import Invocation, SandboxTools, Tool

dest = Destinations(model="10.2.0.5", mcp="10.2.0.6")
plan = GrantPlan(
    mode="live",
    runtime_epoch=0,
    profile_id=uuid4(),
    profile_version=1,
    tools=("change",),
    request_limit=1,
    output_limit=16,
)
body = {"model": "fixture", "stream": True, "input": "hello", "max_output_tokens": 16}


async def test_defaults():
    assert not Settings(_env_file=None).opensandbox_codex_gateways_enabled
    assert dest.policy().default_action == "deny"
    assert [(r.target, r.ports) for r in dest.policy().egress] == [
        (str(dest.model), [443]),
        (str(dest.mcp), [443]),
    ]
    for mode in ("simulation", "replay"):
        with pytest.raises(ValueError):
            GrantPlan.model_validate(plan.model_dump() | {"mode": mode})
    with pytest.raises(ValueError):
        Destinations(model=dest.model, mcp=dest.model)


class Business:
    tool = Tool(
        name="change",
        version="1",
        target="fixture/A",
        risk="write",
        parameters={
            "type": "object",
            "properties": {"amount": {"type": "integer"}},
            "required": ["amount"],
            "additionalProperties": False,
        },
    )
    lost = False
    allowed = True

    def __init__(self):
        self.effects = []

    async def enabled(self, tenant, name):
        return self.allowed and name == "change"

    async def resolve(self, scope, name):
        return self.tool

    async def authorize(self, scope, tool, args):
        return self.allowed and args["amount"] > 0

    async def dispatch(self, scope, tool, call):
        self.effects.append(call.operation_id)
        if self.lost:
            raise TimeoutError
        return "completed"


@pytest_asyncio.fixture
async def env(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires migrated TEST_DATABASE_URL")
    engine = create_async_engine(url)
    a = Attempt(
        tenant_id=uuid4().hex,
        business_id="b",
        workspace_id="w",
        actor=str(uuid4()),
        run_id=uuid4(),
        execution_id=uuid4(),
        attempt=1,
        fingerprint="e" * 64,
        deployment=uuid4().hex * 2,
        image="fixture.invalid/codex@sha256:" + "a" * 64,
        policy=dest.digest(),
        deadline=datetime.now(UTC) + timedelta(minutes=2),
    )
    binding = RunBinding(
        principal_id=a.actor,
        role="operator",
        run_id=a.run_id,
        conversation_id=uuid4(),
        tenant_id=a.tenant_id,
        business_id="b",
        workspace_id="w",
        assistant_version="a:1",
    )
    config = {
        "agent": {
            "id": "a",
            "version": 1,
            "config": {
                "engine": {"engine_id": "codex"},
                "codex": {"model_profile_id": str(plan.profile_id), "model_profile_version": 1},
                "tool_names": ["change"],
            },
        }
    }
    actions = {"runtime.run", "tool.invoke"}

    async def access(conn, tenant, uid, scope):
        assert tenant == a.tenant_id and str(uid) == a.actor
        return "operator", frozenset(actions)

    monkeypatch.setattr(bindings, "live_access", access)
    async with engine.begin() as conn:
        await execute(
            conn,
            """INSERT INTO runtime_conversations(id,tenant_id,external_id,business_id,workspace_id)
        VALUES(:id,:tenant,:external,'b','w')""",
            id=binding.conversation_id,
            tenant=a.tenant_id,
            external=uuid4().hex,
        )
        await execute(
            conn,
            """INSERT INTO runtime_runs(id,conversation_id,tenant_id,business_id,workspace_id,
            input,config,status,lease_until,queue_expires_at,authorization_owner_id,authorization_binding)
            VALUES(:id,:cid,:t,'b','w','',CAST(:config AS jsonb),'running',:until,:until,:actor,CAST(:b AS jsonb))""",
            id=a.run_id,
            cid=binding.conversation_id,
            t=a.tenant_id,
            config=json.dumps(config),
            until=a.deadline,
            actor=a.actor,
            b=binding.model_dump_json(),
        )
    runs = CodexRuns(engine, a.deployment)
    await runs.submit(a)
    claim = Claim.from_row(await runs.dequeue(a.image, a.policy))
    handle = uuid4().hex
    await runs.bind(claim, handle)
    await runs.command(claim)
    settings = Settings(
        opensandbox_codex_gateways_enabled=True,
        opensandbox_codex_image=a.image,
        model_gateway_allowed_hosts=["fixture.invalid"],
    )
    auth = SandboxAuthority(runs, settings, a.policy)
    for key, value in [("tenant_id", "other"), ("attempt", 2)]:
        with pytest.raises(DomainError):
            await auth.issue(a.model_copy(update={key: value}), claim, handle, plan)
    tickets = await auth.issue(a, claim, handle, plan)
    mt = tickets.model.get_secret_value()
    tt = tickets.mcp.get_secret_value()
    assert mt not in repr(tickets)
    path = tmp_path / "master"
    path.write_bytes(secrets.token_bytes(32))
    vault = ExecutionCredentialVault(path)
    marker = secrets.token_hex(32)
    record = await ExecutionCredentialRepository(engine, vault).create(
        tenant_id=a.tenant_id,
        name="fixture",
        credential_type="api_key",
        secret=marker,
        allowed_engines=("codex",),
        allowed_workspaces=("w",),
    )

    class Catalog:
        async def resolve(self, tenant, pid, version, conn):
            assert (tenant, pid, version) == (a.tenant_id, plan.profile_id, 1)
            return {
                "spec": {"operation": "chat"},
                "routes": [
                    {
                        "model": {"model_name": "fixture", "tool_calling": True},
                        "connection": {
                            "name": "fixture",
                            "base_url": "https://fixture.invalid/v1",
                            "execution_credential_ref": record.credential_ref,
                        },
                    }
                ],
            }

        async def validate_effective_address(self, tenant, spec):
            assert spec["base_url"] == "https://fixture.invalid/v1"

    calls = []

    async def provider(request):
        assert request.headers["authorization"] == "Bearer " + marker
        assert "x-tenant" not in request.headers
        calls.append(str(request.url))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream", "x-internal": marker},
            text='data: {"type":"response.output_text.delta","delta":"ok"}\n\ndata: {"type":"response.completed","response":{"usage":{"input_tokens":3,"output_tokens":1}}}\n\n',
        )

    inference = SandboxInference(
        auth,
        CodexProviderResolver(engine, settings, Catalog()),
        ExecutionCredentialBroker(engine, vault),
        httpx.MockTransport(provider),
    )
    business = Business()
    tools = SandboxTools(auth, business, ExecutionPolicy(business))
    model, mcp = private_apps(dest, inference, tools)
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=model),
            base_url=f"https://{dest.model}",
            headers={"authorization": "Bearer " + mt},
        ) as client,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=mcp),
            base_url=f"https://{dest.mcp}",
            headers={"authorization": "Bearer " + tt},
        ) as other,
    ):

        async def rpc(method, params=None):
            return await other.post(
                "/mcp", json={"jsonrpc": "2.0", "method": method, "id": 1, "params": params or {}}
            )

        try:
            yield SimpleNamespace(**locals())
        finally:
            # This fixture inserts a synthetic live run outside the worker.
            # Release its global queue slot even when the assertion fails.
            try:
                async with engine.begin() as conn:
                    await execute(
                        conn,
                        """UPDATE runtime_runs SET status='cancelled',finished_at=now()
                        WHERE id=:id AND tenant_id=:tenant AND status IN ('queued','running')""",
                        id=a.run_id,
                        tenant=a.tenant_id,
                    )
            finally:
                await engine.dispose()


pytestmark = [pytest.mark.postgres, pytest.mark.asyncio]


async def test_stream(env, caplog):
    async def send(payload, **headers):
        return await env.client.post("/v1/responses", json=payload, headers=headers)

    assert (await send(body, authorization="Bearer " + env.tt)).status_code == 403
    for extra in (
        {"model": "other"},
        {"tenant": "other"},
        {"base_url": "https://other.invalid"},
        {"tools": [{"type": "web_search"}]},
    ):
        assert (await send(body | extra)).status_code in {400, 403}
    assert (await send(body | {"max_output_tokens": 17})).status_code == 429
    assert not env.calls
    results = await asyncio.gather(send(body, **{"x-tenant": "other"}), send(body))
    assert sorted(r.status_code for r in results) == [200, 429]
    success = next(r for r in results if r.status_code == 200)
    assert "response.completed" in success.text
    home = dest.home("fixture")
    assert "fixture.invalid" not in home and env.mt not in home and env.tt not in home
    assert set(dest.environment(env.tickets).values()) == {env.mt, env.tt}
    assert env.marker not in home + repr(dest.environment(env.tickets))
    assert env.marker not in success.text + str(success.headers) + caplog.text
    assert env.calls == ["https://fixture.invalid/v1/responses"]
    async with env.engine.connect() as conn:
        timings = await one(
            conn,
            "SELECT phase_ms FROM codex_sandbox_runs WHERE correlation_id=:id",
            id=env.claim.correlation_id,
        )
        assert timings["phase_ms"].keys() >= {
            "queue_ms",
            "allocation_ms",
            "first_text_ms",
            "run_first_text_ms",
            "first_delta_ms",
        }
        assert all(type(v) is int and v >= 0 for v in timings["phase_ms"].values())
        assert await one(
            conn,
            """SELECT requests,input_used,output_used FROM codex_gateway_grants
            JOIN codex_sandbox_runs USING(correlation_id) WHERE run_id=:id""",
            id=env.a.run_id,
        ) == {"requests": 1, "input_used": 3, "output_used": 1}


@pytest.mark.parametrize("lost", [False, True])
async def test_operation(env, lost):
    env.business.lost = lost
    assert (await env.rpc("initialize")).status_code == 200
    assert (await env.rpc("tools/list")).json()["result"]["tools"][0]["name"] == "change"
    call = Invocation(name="change", operation_id=uuid4(), arguments={"amount": 3})

    async def send(op):
        return await env.rpc(
            "tools/call",
            {"name": op.name, "arguments": op.model_dump(mode="json", exclude={"name"})},
        )

    assert (await send(call)).status_code == 403
    scope = await env.auth.check(env.tt, "mcp")
    approval = uuid4()
    await env.tools.approve(scope, env.business.tool, call, approval)
    original = env.business.tool
    env.business.tool = original.model_copy(update={"target": "fixture/B"})
    assert (await send(call)).status_code == 403
    env.business.tool = original
    assert (await send(call.model_copy(update={"arguments": {"amount": 4}}))).status_code == 403
    assert not env.business.effects
    await asyncio.gather(send(call), send(call))
    assert env.business.effects == [call.operation_id]
    if lost:
        assert "unknown" in (await send(call)).text
        await env.tools.reconcile(env.a.tenant_id, call.operation_id, approval, "completed")
    assert "completed" in (await send(call)).text
    env.business.allowed = False
    assert (await send(call)).status_code == 403
    assert env.business.effects == [call.operation_id]


@pytest.mark.parametrize("method", ["expiry", "membership", "revoke", "rollback"])
async def test_withdrawal(env, method):
    if method == "expiry":
        async with env.engine.begin() as conn:
            await execute(
                conn,
                "UPDATE codex_gateway_grants SET expires_at=now() WHERE correlation_id=:id",
                id=env.claim.correlation_id,
            )
    elif method == "membership":
        env.actions.clear()
    elif method == "rollback":
        env.settings.opensandbox_codex_gateways_enabled = False
    else:
        await env.auth.revoke(env.a)
    assert (await env.rpc("tools/list")).status_code == 403
    assert (await env.client.post("/v1/responses", json=body)).status_code == 403
    assert (await env.runs.progress(env.a)).status == "cancelled"
    with pytest.raises(DomainError):
        await env.runs.finish(env.claim, "succeeded")
    assert not env.calls and not env.business.effects


@pytest.mark.parametrize("step", ["heartbeat", "finish"])
async def test_silent_withdrawal(env, step):
    env.actions.clear()
    with pytest.raises(DomainError, match="codex_revoked"):
        if step == "heartbeat":
            await env.runs.heartbeat(env.claim)
        else:
            await env.runs.finish(env.claim, "succeeded")
    assert (await env.runs.progress(env.a)).status == "cancelled"


async def test_midstream(env):
    from agent_platform.core_platform.platform_services.model_gateway.sandbox import Inference

    request = Inference.model_validate(body)
    row, route = await env.inference.prepare(env.mt, request)
    events = env.inference.stream(env.mt, request, row, route)
    assert b"delta" in await anext(events)
    await env.auth.revoke(env.a)
    with pytest.raises(DomainError):
        await anext(events)
    assert len(env.calls) == 1
    assert (await env.rpc("tools/list")).status_code == 403


async def test_drain(env):
    env.settings.opensandbox_codex_gateways_enabled = False
    assert await env.auth.drain() == 1
    assert await env.auth.drain() == 0
    env.settings.opensandbox_codex_gateways_enabled = True
    assert (await env.rpc("tools/list")).status_code == 403
    assert (await env.runs.progress(env.a)).status == "cancelled"


async def test_runtime_takeover(env):
    async with env.engine.begin() as conn:
        await execute(
            conn, "UPDATE runtime_runs SET lease_epoch=lease_epoch+1 WHERE id=:id", id=env.a.run_id
        )
    assert (await env.rpc("tools/list")).status_code == 403
    assert (await env.runs.progress(env.a)).status == "cancelled"


async def test_read(env):
    env.business.tool = env.business.tool.model_copy(update={"risk": "read"})
    params = {"name": "change", "arguments": {"arguments": {"amount": 1}}}
    assert (await env.rpc("tools/call", params)).status_code == 200
    assert env.business.effects == [None]
    env.business.allowed = False
    assert (await env.rpc("tools/list")).json()["result"]["tools"] == []
    assert (await env.rpc("tools/call", params)).status_code == 403
    assert env.business.effects == [None]


async def test_reasoning_stream_keeps_tool_and_usage(env):
    private = {"type": "reasoning", "content": [{"type": "reasoning_text", "text": "hidden-text"}]}
    tool = {"type": "function_call", "name": "lookup_sample", "arguments": "{}"}
    events = [
        {"type": "response.output_item.added", "output_index": 0, "item": private},
        {"type": "response.content_part.added", "output_index": 0, "part": private["content"][0]},
        {"type": "response.reasoning_text.delta", "output_index": 0, "delta": "hidden-text"},
        {"type": "response.reasoning_text.done", "output_index": 0, "text": "hidden-text"},
        {"type": "response.output_item.done", "output_index": 0, "item": private},
        {"type": "response.output_item.added", "output_index": 1, "item": tool},
        {"type": "response.function_call_arguments.done", "output_index": 1, "arguments": "{}"},
        {"type": "response.output_item.done", "output_index": 1, "item": tool},
        {
            "type": "response.completed",
            "response": {
                "output": [private, tool],
                "usage": {"input_tokens": 3, "output_tokens": 1},
            },
        },
    ]
    env.inference.transport = httpx.MockTransport(
        lambda _: httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text="".join("data: " + json.dumps(x) + "\n\n" for x in events),
        )
    )
    response = await env.client.post("/v1/responses", json=body)
    assert "hidden-text" not in response.text and "reasoning" not in response.text
    visible = [
        json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")
    ]
    assert [x["output_index"] for x in visible[:-1]] == [0, 0, 0]
    assert visible[-1]["response"] == {
        "output": [tool],
        "usage": {"input_tokens": 3, "output_tokens": 1},
    }


async def test_operations_summary(env):
    from agent_platform.core_platform.authorization.bindings import RunIdentity
    from agent_platform.core_platform.platform_services.identity.permissions import ROLE_PERMISSIONS
    from agent_platform.core_platform.platform_services.observability.service import (
        ObservabilityService,
    )

    assert "sandbox.audit" in ROLE_PERMISSIONS["admin"]
    assert all("sandbox.audit" not in ROLE_PERMISSIONS[r] for r in ("viewer", "operator"))
    service = ObservabilityService(env.engine)
    identity = RunIdentity(
        principal_id=str(uuid4()),
        role="admin",
        tenant_id=env.a.tenant_id,
        business_id="b",
        workspace_id="w",
    )
    for key in ("tenant_id", "business_id", "workspace_id"):
        assert (
            await service.sandbox_summary(env.a.run_id, identity.model_copy(update={key: "other"}))
            is None
        )
    summary = await service.sandbox_summary(env.a.run_id, identity)
    assert summary["phase"] == "preparing"
    assert set(summary) == {
        "status",
        "error_code",
        "phase",
        "cleanup",
        "revoked",
        "outcome",
        "artifact_count",
        "timing_ms",
    }
    assert not summary["revoked"] and summary["artifact_count"] == 0
    await env.runs.mark_ready(env.claim, 3, 4)
    assert (await service.sandbox_summary(env.a.run_id, identity))["phase"] == "executing"
    await env.runs.cancel(env.a)
    ended = await service.sandbox_summary(env.a.run_id, identity)
    assert ended["revoked"] and ended["outcome"] == "cancelled"
