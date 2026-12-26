"""CLI and App Server through the real RuntimeHost.

App Server also has an opt-in pinned binary test with a loopback Responses fixture.

The CLI target is the repository's deterministic fake Codex fixture: it reproduces
the CLI wire format exactly (bounded JSONL on stdout, exit 0) and nothing more.
This proves the *integration chain* - gate, ProcessSpec, trusted target,
process group, bounded stdout, event mapping, usage extraction, terminal state,
durable process record - and it deliberately **cannot** prove Codex provider
compatibility, credentials, or production security. Those stay `pending_env` in
the test report.

A PostgreSQL database is required because the Host's process registry is
durable and ``runtime_host_processes.run_id`` references a real Run. The fixture
creates a throwaway database and migrates it to head, the same way the Phase 4
orchestration suite does.
"""

import asyncio
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from test_ticket_migrations import migrate

from agent_platform.core_platform.agent_execution.adapters.codex.adapter import (
    CodexCliAdapter,
)
from agent_platform.core_platform.agent_execution.adapters.codex.app_server_adapter import (
    APP_SERVER_ARGV,
    APP_SERVER_ID,
    CodexAppServerAdapter,
)
from agent_platform.core_platform.agent_execution.adapters.codex.cli_exec import (
    CODEX_CLI_EXECUTABLE_ID,
    CODEX_CLI_FIXED_ARGV,
)
from agent_platform.core_platform.agent_execution.adapters.codex.config import (
    CodexConfig,
    CodexProtocol,
    CodexStageGate,
)
from agent_platform.core_platform.agent_execution.contracts import (
    AdapterExecutionError,
    ExecutionErrorCode,
    ExecutionRequest,
)
from agent_platform.core_platform.agent_execution.host.host_models import ResourcePolicy
from agent_platform.core_platform.agent_execution.host.local_sandbox_provider import (
    LocalSandboxProvider,
)
from agent_platform.core_platform.agent_execution.host.process_registry import ProcessRegistry
from agent_platform.core_platform.agent_execution.host.process_runner import (
    ProcessRunner,
    TrustedTargetDescriptor,
    TrustedTargetRegistry,
)
from agent_platform.core_platform.agent_execution.host.process_supervisor import ProcessSupervisor
from agent_platform.core_platform.agent_execution.host.resource_manager import ResourceManager
from agent_platform.core_platform.agent_execution.host.runtime_host import RuntimeHost

pytestmark = pytest.mark.postgres

TENANT = "phase5-codex"
FAKE_CODEX = Path(__file__).resolve().parent.parent / "fixtures" / "codex_fake" / "fake_codex.py"
BOOT_ID = "boot-" + uuid.uuid4().hex

_POLICY = ResourcePolicy(
    cpu_seconds=60,
    memory_bytes=536_870_912,
    max_processes=64,
    workdir_total_bytes=67_108_864,
    workdir_file_bytes=16_777_216,
    wall_seconds=60,
    output_max_bytes_per_stream=1_048_576,
)

_GATE = CodexStageGate(
    allowed_versions=("0.169.0",),
    trusted_tenants=(TENANT,),
)


@pytest.fixture(scope="module")
def codex_database():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a PostgreSQL role with CREATEDB")
    url = url.replace("postgresql+asyncpg://", "postgresql://")
    parts = urlsplit(url)
    name = "phase5_codex_" + uuid.uuid4().hex

    async def admin(statement):
        conn = await asyncpg.connect(url)
        try:
            await conn.execute(statement)
        finally:
            await conn.close()

    asyncio.run(admin(f'CREATE DATABASE "{name}"'))
    target = urlunsplit(parts._replace(path="/" + name))
    migrate(target, "head")
    try:
        yield target
    finally:
        asyncio.run(admin(f'DROP DATABASE "{name}" WITH (FORCE)'))


def _wrapper(root: Path, scenario: str) -> Path:
    """A test-only launcher that runs the fake Codex with one scenario.

    The Host executes ``(executable_path, *argv)`` and requires ``argv`` to start
    with the fixed prefix, so the fixture cannot be the process itself: this
    wrapper pins the interpreter and the scenario, and the argv the adapter
    builds lands in ``"$@"`` where the fake script ignores it. The wrapper is
    itself the trusted target, which keeps the allowlist code-constant.
    """
    path = root / f"fake-codex-{scenario}"
    path.write_text(
        "#!/bin/sh\n"
        "export FAKE_CODEX_MODE=cli\n"
        f"export FAKE_CODEX_SCENARIO={scenario}\n"
        f'exec "{sys.executable}" "{FAKE_CODEX}" "$@"\n',
        encoding="utf-8",
    )
    path.chmod(0o755)
    return path


def _host(
    engine, root: Path, scenario: str, *, target: TrustedTargetDescriptor | None = None
) -> RuntimeHost:
    provider = LocalSandboxProvider(enforcement_required=False)
    return RuntimeHost(
        enabled=True,
        host_id="worker-codex",
        runner=ProcessRunner(
            TrustedTargetRegistry(
                (
                    target
                    or TrustedTargetDescriptor(
                        executable_id=CODEX_CLI_EXECUTABLE_ID,
                        executable_path=str(_wrapper(root, scenario)),
                        fixed_prefix=CODEX_CLI_FIXED_ARGV,
                    ),
                )
            )
        ),
        supervisor=ProcessSupervisor(cancel_grace_seconds=0.5, kill_timeout_seconds=0.5),
        registry=ProcessRegistry(
            engine, host_id="worker-codex", host_instance_id=BOOT_ID, sandbox_provider="local/v1"
        ),
        wall_timeout_seconds=30,
        resource_manager=ResourceManager(provider, sample_interval_seconds=0.2),
    )


def _engine(url):
    from agent_platform.core_platform.platform_services.persistence.database import (
        create_engine,
    )
    from agent_platform.core_platform.platform_services.platform_settings.settings import (
        Settings,
    )

    return create_engine(
        Settings(
            _env_file=None,
            database_url=url.replace("postgresql://", "postgresql+asyncpg://"),
            tenant_id=TENANT,
            embedded_worker=False,
        )
    )


async def _submit_run(engine) -> uuid.UUID:
    """Pending rows need a real Run: the FK is genuine, not a test artifact."""
    from agent_platform.applications.platform_runtime.runtime_hooks import (
        BusinessRuntimePersistenceHooks,
    )
    from agent_platform.core_platform.agent_runtime.repository import RunRepository
    from agent_platform.core_platform.agent_runtime.schemas import RunRequest

    repository = RunRepository(engine, BusinessRuntimePersistenceHooks())
    row = await repository.submit(
        TENANT,
        RunRequest(conversation_id=f"conv-{uuid.uuid4()}", message="codex stage a"),
        {"fingerprint": "phase5-codex"},
        100,
        100,
        120,
    )
    return uuid.UUID(str(row["id"]))


def _request(root: Path, execution_id: uuid.UUID, *, prompt: str = "run the fake codex fixture"):
    relative = f"aa11/{execution_id}"
    (root / relative).mkdir(parents=True, exist_ok=True, mode=0o700)
    return ExecutionRequest(
        execution_id=execution_id,
        engine_id="codex",
        protocol_id="cli_exec",
        adapter_version="v1",
        tenant_id=TENANT,
        agent_id=uuid.uuid4(),
        input=prompt,
        execution_workdir=relative,
    )


def _adapter(host, root: Path) -> CodexCliAdapter:
    return CodexCliAdapter(
        host,
        config=CodexConfig(version="0.169.0"),
        gate=_GATE,
        workdir_root=root,
        resource_policy=_POLICY,
        history=[{"role": "user", "content": "earlier turn"}],
    )


def _run(url, flow, roots: Path, scenario: str):
    async def main() -> None:
        engine = _engine(url)
        host = _host(engine, roots, scenario)
        try:
            await flow(host, roots, engine)
        finally:
            await host.close()
            await engine.dispose()

    asyncio.run(main())


def test_cli_success_end_to_end_through_the_real_host(codex_database, tmp_path) -> None:
    async def flow(host, root, engine) -> None:
        run_id = await _submit_run(engine)
        adapter = _adapter(host, root)
        handle = await adapter.start(_request(root, run_id))

        assert handle.process_id is None  # R-4b survives the real Host path
        assert handle.execution_id == run_id
        events = [event async for event in adapter.stream_events(handle)]
        # The fixture now emits the measured real-CLI shape (thread/turn/
        # item.completed/turn.completed), so the mapped names follow it.
        assert [event.event_type for event in events] == [
            "codex.thread.started",
            "codex.turn.started",
            "codex.item.completed",
            "codex.turn.completed",
        ]
        assert [event.sequence for event in events] == [1, 2, 3, 4]
        assert all(event.source == "engine_native" for event in events)
        assert all(event.engine_session_id == handle.provider_session_id for event in events)

        outcome = await adapter.collect_outcome(handle)
        assert outcome.status == "completed"
        assert outcome.output == "fake codex result"
        assert outcome.history == [
            {"role": "user", "content": "earlier turn"},
            {"role": "assistant", "content": "fake codex result"},
        ]
        assert outcome.dropped == []
        assert outcome.usage == {
            "input_tokens": 3,
            "output_tokens": 5,
            "total_tokens": 8,
        }

        # The durable process record reached a terminal state owned by the Host.
        pending = await host.registry.fetch_pending(batch_size=16)
        assert all(row.run_id != run_id for row in pending)
        assert host.health().active_count == 0

    _run(codex_database, flow, tmp_path, "success")


def test_malformed_cli_output_is_a_bounded_protocol_error(codex_database, tmp_path) -> None:
    async def flow(host, root, engine) -> None:
        run_id = await _submit_run(engine)
        adapter = _adapter(host, root)
        handle = await adapter.start(_request(root, run_id))

        with pytest.raises(AdapterExecutionError) as caught:
            async for _ in adapter.stream_events(handle):
                pass
        assert caught.value.error.code is ExecutionErrorCode.PROTOCOL_ERROR

        result = await adapter.collect_result(handle)
        assert result.status == "failed"
        assert result.error is not None
        assert result.error.code is ExecutionErrorCode.PROTOCOL_ERROR
        assert "{" not in str(result.error)

    _run(codex_database, flow, tmp_path, "malformed")


def test_cancellation_terminates_the_real_process_group(codex_database, tmp_path) -> None:
    async def flow(host, root, engine) -> None:
        run_id = await _submit_run(engine)
        adapter = _adapter(host, root)
        handle = await adapter.start(_request(root, run_id))

        await asyncio.sleep(0.3)  # let the group start and block
        await adapter.cancel(handle)
        await adapter.cancel(handle)  # idempotent

        result = await adapter.collect_result(handle)
        assert result.status == "cancelled"
        assert (await adapter.collect_outcome(handle)).status == "cancelled"
        assert result.output is None
        assert result.error is None
        # No survivor: the Host reaped the group and closed its record.
        pending = await host.registry.fetch_pending(batch_size=16)
        assert all(row.run_id != run_id for row in pending)
        health = host.health()
        assert health.active_count == 0

    _run(codex_database, flow, tmp_path, "hang")


def test_prompt_is_consumed_from_stdin_end_to_end(codex_database, tmp_path) -> None:
    """08 R18: the answer is the digest of exactly the bytes the Host delivered.

    The fixture reads stdin before emitting anything, so this cannot pass on a
    prompt that merely sat in the pipe buffer: the child must have consumed the
    payload and seen EOF (``codex exec … -`` semantics).
    """

    async def flow(host, root, engine) -> None:
        run_id = await _submit_run(engine)
        adapter = _adapter(host, root)
        prompt = "summarise the workspace inventory, please"
        handle = await adapter.start(_request(root, run_id, prompt=prompt))

        await adapter.stream_events(handle).__anext__()
        outcome = await adapter.collect_outcome(handle)
        assert outcome.status == "completed"
        expected = "stdin=" + str(len(prompt.encode("utf-8")))
        assert outcome.output is not None
        assert outcome.output.startswith(expected + ":")
        # The same bytes the request carried, no truncation and no re-encoding.
        assert outcome.output.split(":", 1)[1] == hashlib.sha256(prompt.encode()).hexdigest()[:16]

        pending = await host.registry.fetch_pending(batch_size=16)
        assert all(row.run_id != run_id for row in pending)
        assert host.health().active_count == 0

    _run(codex_database, flow, tmp_path, "prompt-digest")


def _server_adapter(host, root, prepare=None, *, persistent=False, prior=None):
    return CodexAppServerAdapter(
        host,
        persistent_session=persistent,
        prior_session=prior,
        config=CodexConfig(
            version="0.177.0",
            protocol=CodexProtocol.APP_SERVER,
            session_mode="persistent" if persistent else "ephemeral",
        ),
        gate=CodexStageGate(
            allowed_versions=("0.177.0",), trusted_tenants=(TENANT,), app_server_validation=True
        ),
        workdir_root=root,
        resource_policy=_POLICY.model_copy(update={"memory_bytes": 1_073_741_824}),
        prepare_skills=prepare,
    )


def _server_target(path: str) -> TrustedTargetDescriptor:
    return TrustedTargetDescriptor(
        executable_id=APP_SERVER_ID,
        executable_path=path,
        fixed_prefix=APP_SERVER_ARGV,
        max_parameters=0,
        duplex=True,
    )


async def _launch_server(engine, root, adapter, *, steer=False):
    run_id = await _submit_run(engine)
    if steer:
        from sqlalchemy import text

        from agent_platform.core_platform.agent_execution.reliability.ownership import (
            ExecutionOwnership,
        )
        from agent_platform.core_platform.agent_runtime.controls import TurnMailbox

        owner = uuid.uuid4()
        async with engine.begin() as conn:
            await conn.execute(
                text("""UPDATE runtime_runs SET owner=:owner,lease_until=now()+interval '60 seconds',
                lease_epoch=1,status='running',authorization_owner_id='fixture-owner' WHERE id=:id"""),
                {"owner": owner, "id": run_id},
            )
        adapter.bind_controls(TurnMailbox(engine, ExecutionOwnership(run_id, owner, 1)))
    request = _request(root, run_id, prompt="Answer exactly pong").model_copy(
        update={
            "protocol_id": "app_server",
            "conversation_id": "fixture-conversation",
            "effective_capabilities": {
                "persistent_session": True,
                "session_resume": True,
                "interactive_input": steer,
            },
        }
    )
    return await adapter.start(request)


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "interrupt",
        "malformed",
        "disconnect",
        "failed",
        "timeout",
        "wrong_version",
        "stalled_interrupt",
    ],
)
def test_app_server_duplex_host(codex_database, tmp_path, scenario):
    async def flow():
        engine = _engine(codex_database)
        script = tmp_path / "server"
        script.write_text(
            f"#!{sys.executable}\nscenario={scenario!r}\n"
            + r"""
import json,sys
def send(**value):
    print(json.dumps(value),flush=True)
def notify(method, **data):
    send(method=method,params={"threadId":"th","turnId":"tu",**data})
ready=False
for line in sys.stdin:
    req=json.loads(line)
    assert "jsonrpc" not in req
    if scenario=="timeout":
        import time
        time.sleep(30)
    if scenario=="malformed":
        print("bad",flush=True)
        break
    if scenario=="disconnect":
        break
    method=req["method"]
    if method=="initialize":
        send(id=req["id"],result=dict(userAgent="codex/0.169.0" if scenario=="wrong_version" else "codex/0.177.0",codexHome="/private",
            platformFamily="unix",platformOs="linux"))
    elif method=="initialized":
        ready=True
    elif method=="thread/start":
        assert ready and req["params"]["sandbox"]=="read-only"
        send(id=req["id"],result={"thread":{"id":"th"}})
    elif method=="turn/start":
        assert req["params"]["input"][0]["text"]=="Answer exactly pong"
        send(id=req["id"],result={"turn":{"id":"tu"}})
        notify("turn/started",turn={"id":"tu"})
        if scenario in ("interrupt","stalled_interrupt"):
            continue
        notify("item/agentMessage/delta",delta="po")
        notify("item/completed",item={"type":"agentMessage","text":"pong"})
        notify("thread/tokenUsage/updated",tokenUsage={"total":{"inputTokens":3,"outputTokens":1}})
        notify("turn/completed",turn={"id":"tu","status":"failed" if scenario=="failed" else "completed"})
    elif method=="turn/interrupt":
        if scenario=="stalled_interrupt": continue
        assert req["params"]=={"threadId":"th","turnId":"tu"}
        send(id=req["id"],result={})
        notify("turn/completed",turn={"id":"tu","status":"interrupted"})
""",
            encoding="utf8",
        )
        script.chmod(0o700)
        host = _host(engine, tmp_path, scenario, target=_server_target(str(script)))
        try:
            adapter = _server_adapter(host, tmp_path)
            if scenario == "timeout":
                adapter._resource_policy = _POLICY.model_copy(update={"wall_seconds": 1})
            handle = await _launch_server(engine, tmp_path, adapter)
            stream = adapter.stream_events(handle)
            if scenario in ("interrupt", "stalled_interrupt"):
                assert (await anext(stream)).event_type == "codex.turn.started"
                await adapter.cancel(handle)
                await adapter.cancel(handle)
            events = [event async for event in stream]
            result = await adapter.collect_result(handle)
            assert result.protocol_id == "app_server"
            assert all(
                e.protocol_id == "app_server" and "/private" not in e.model_dump_json()
                for e in events
            )
            if scenario == "success":
                assert result.status == "completed" and result.output == "pong"
                assert result.usage == {"input_tokens": 3, "output_tokens": 1}
                assert [e.sequence for e in events] == [1, 2, 3, 4]
                assert events[1].event_type == "model.delta"
                assert events[1].payload["text"] == "po"
            elif scenario == "timeout":
                assert result.error.code is ExecutionErrorCode.EXECUTION_TIMEOUT
            elif scenario == "stalled_interrupt":
                assert result.status == "cancelled"
            elif scenario == "interrupt":
                assert result.status == "cancelled"
                assert events[-1].event_type == "codex.turn.interrupted"
            else:
                assert result.status == "failed" and result.output is None
            assert not host.health().active_count
        finally:
            await host.close()
            await engine.dispose()

    asyncio.run(asyncio.wait_for(flow(), 30))


@pytest.mark.skipif(
    not os.environ.get("NEXUSDESK_TEST_CODEX_BIN"), reason="requires pinned Linux Codex"
)
@pytest.mark.parametrize(
    ("interrupt", "persistent"), [(False, False), (True, False), (False, True)]
)
def test_real_app_server_local_responses(codex_database, tmp_path, interrupt, persistent):
    """Real App Server and Host, loopback Responses fixture, no provider credentials."""

    async def flow():
        received = asyncio.Event()
        release = asyncio.Event()

        async def respond(reader, writer):
            try:
                headers = await reader.readuntil(b"\r\n\r\n")
                if not headers.startswith(b"POST /v1/responses "):
                    writer.write(
                        b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                    )
                    return
                received.set()
                await release.wait()
                if interrupt:
                    return
                writer.write(
                    b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n"
                )
                item = {
                    "type": "message",
                    "id": "msg_1",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "pong"}],
                }
                for event in [
                    {"type": "response.created", "response": {"id": "resp_1"}},
                    {"type": "response.output_item.done", "output_index": 0, "item": item},
                    {
                        "type": "response.completed",
                        "response": {
                            "id": "resp_1",
                            "status": "completed",
                            "usage": {"input_tokens": 3, "output_tokens": 1, "total_tokens": 4},
                        },
                    },
                ]:
                    writer.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
                await writer.drain()
            finally:
                writer.close()

        server = await asyncio.start_server(respond, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]

        async def prepare(home):
            await asyncio.to_thread(
                (home / "config.toml").write_text,
                f'model="gpt-5"\nmodel_provider="fixture"\n[model_providers.fixture]\nname="fixture"\nbase_url="http://127.0.0.1:{port}/v1"\nwire_api="responses"\n',
                encoding="utf8",
            )

        engine = _engine(codex_database)
        host = _host(
            engine, tmp_path, "real", target=_server_target(os.environ["NEXUSDESK_TEST_CODEX_BIN"])
        )
        try:
            adapter = _server_adapter(host, tmp_path, prepare, persistent=persistent)
            handle = await _launch_server(engine, tmp_path, adapter, steer=interrupt)
            stream = adapter.stream_events(handle)
            first = await asyncio.wait_for(anext(stream, None), 20)
            assert first and first.event_type == "codex.turn.started"
            await asyncio.wait_for(received.wait(), 10)
            assert host.health().active_count == 1
            if interrupt:
                from agent_platform.core_platform.agent_runtime.controls import (
                    controls_for_runs,
                    submit_control,
                )

                async def wait_state(state):
                    async with asyncio.timeout(5):
                        while True:
                            async with engine.connect() as conn:
                                rows = await controls_for_runs(conn, [handle.execution_id])
                            for row in rows:
                                if row["state"] == state:
                                    return row
                                assert row["state"] != "failed"
                            await asyncio.sleep(0.05)

                channel = await wait_state("open")
                await submit_control(
                    engine,
                    handle.execution_id,
                    "fixture-owner",
                    channel["turn"],
                    uuid.uuid4(),
                    None,
                    "steer",
                    "Please be concise",
                )
                await wait_state("delivered")
                await adapter.cancel(handle)
                events = [e async for e in stream]
                assert events[-1].event_type == "codex.turn.interrupted"
                assert (await adapter.collect_outcome(handle)).status == "cancelled"
                assert host.health().active_count == 0
                return
            release.set()
            events = [e async for e in stream]
            result = await adapter.collect_result(handle)
            assert result.status == "completed" and result.output == "pong"
            assert events[-1].event_type == "codex.turn.completed"
            assert result.usage["total_tokens"] == 4
            assert host.health().active_count == 0
            if persistent:
                first_result = await adapter.collect_outcome(handle)
                assert first_result.native_session_id and first_result.native_session_storage_key, (
                    first_result
                )
                resumed = _server_adapter(
                    host,
                    tmp_path,
                    prepare,
                    persistent=True,
                    prior=(first_result.native_session_storage_key, first_result.native_session_id),
                )
                second = await _launch_server(engine, tmp_path, resumed)
                resumed_events = [e async for e in resumed.stream_events(second)]
                outcome = await resumed.collect_outcome(second)
                assert outcome.status == "completed" and resumed_events, outcome
                assert outcome.native_session_id == first_result.native_session_id
                assert outcome.native_session_storage_key != first_result.native_session_storage_key
        finally:
            release.set()
            server.close()
            await server.wait_closed()
            await host.close()
            await engine.dispose()

    asyncio.run(asyncio.wait_for(flow(), 45))
