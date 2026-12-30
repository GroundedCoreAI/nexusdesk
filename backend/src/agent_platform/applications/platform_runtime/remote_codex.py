"""A single-use OpenSandbox transport for the two Codex protocol decoders."""

import asyncio
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from opensandbox.models.execd import ExecutionHandlers, RunCommandOpts

from agent_platform.core_platform.agent_execution.adapters.codex.adapter import (
    CodexCliAdapter,
    ExecutionHandle,
    ensure_request_identity,
)
from agent_platform.core_platform.agent_execution.adapters.codex.app_server_adapter import (
    CodexAppServerAdapter,
)
from agent_platform.core_platform.agent_execution.credentials.sandbox import (
    GrantPlan,
    SandboxAuthority,
)
from agent_platform.core_platform.agent_execution.host.host_models import ProcessResult
from agent_platform.core_platform.agent_execution.host.process_runner import _StreamRecorder
from agent_platform.core_platform.agent_execution.reliability.ownership import ExecutionOwnership
from agent_platform.core_platform.agent_runtime.controls import TurnMailbox
from agent_platform.core_platform.authorization.bindings import restore_binding
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_lifecycle import (
    CodexWorker,
    Limits,
)
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import Attempt

from .attachment_tools import TOOLS
from .sandbox_deployment import configured_client, destinations, qualified_client, verify_listeners
from .sandbox_exports import Exports
from .sandbox_files import SandboxFiles

PROJECT = Path("/workspace/project")
LAUNCH = ["/usr/bin/python3", "-I", "/opt/toolchain/remote.py"]
BUDGET = 100 * 1024**2


def start_recovery(engine, settings):
    client = configured_client(settings)
    if client:
        stop = asyncio.Event()
        return stop, asyncio.create_task(CodexWorker(engine, settings, client).recovery_loop(stop))
    return None


def remote_adapter(engine, settings, context, config, gate, resolver, policy, collector):
    client = qualified_client(settings)
    row = context.row
    snapshot = row["config"]["agent"]["config"]
    if (
        not client
        or row["config"].get("simulation")
        or row["config"].get("replay")
        or not context.owner
        or context.lease_epoch is None
        or not config.model_profile_id
        or config.session_mode != "ephemeral"
        or row.get("session_mode") == "persistent"
        or snapshot.get("skill_refs")
        or row["config"].get("attachment_ids")
        and not settings.opensandbox_artifacts_enabled
    ):
        raise RuntimeError("Unsupported remote Codex configuration")
    run = RemoteRun(engine, settings, context, client, resolver, config)
    duplex = config.protocol.value == "app_server"
    adapter = (RemoteServer if duplex else RemoteCLI)(
        run,
        config=config,
        gate=gate,
        workdir_root=PROJECT,
        resource_policy=policy,
        history=context.history,
        diagnostics=collector,
        initial_instructions=snapshot.get("system_prompt"),
    )
    if duplex:
        if not row.get("authorization_owner_id"):
            raise RuntimeError("Missing control binding")
        adapter.bind_controls(
            TurnMailbox(
                engine, ExecutionOwnership(context.execution_id, context.owner, context.lease_epoch)
            )
        )
    return adapter


class RemoteStart:
    async def _start(self, request):
        ensure_request_identity(request, self)
        if self._request or self._gate.denial(
            self._config.protocol, version=self._config.version, tenant_id=request.tenant_id
        ):
            raise RuntimeError("Remote execution denied")
        self._request = request
        self._private_home = PROJECT / ".codex"
        self._managed_id = uuid4()
        self._handle = ExecutionHandle(
            execution_id=request.execution_id,
            engine_id=self.engine_id,
            protocol_id=self.protocol_id,
            adapter_version=self.adapter_version,
            provider_session_id=str(self._managed_id),
            process_id=None,
        )
        payload = self._stdin_payload(request) if self.protocol_id == "cli_exec" else None
        self._host.launch(self._managed_id, request, payload, self._wall_seconds())
        return self._handle


class RemoteCLI(RemoteStart, CodexCliAdapter):
    pass


class RemoteServer(RemoteStart, CodexAppServerAdapter):
    async def _execute(self, reader):
        # The launch task owns the overall deadline, including capacity waits.
        # Only start the individual RPC timeout once the relay has started.
        await self._host.ready.wait()
        if self._host.closed:
            raise BrokenPipeError
        await super()._execute(reader)

    @staticmethod
    def declared():
        return CodexAppServerAdapter.declared().model_copy(
            update={"persistent_session": False, "session_resume": False}
        )


class RemoteRun:
    def __init__(self, engine, settings, context, client, resolver, config):
        self.engine = engine
        self.settings = settings
        self.context = context
        self.client = client
        self.resolver = resolver
        self.config = config
        self.worker = CodexWorker(engine, settings, client, admissions=True)
        self.stop_requested = asyncio.Event()
        self.ready = asyncio.Event()
        self.stdout = _StreamRecorder(Limits().output_bytes)
        self.lock = asyncio.Lock()
        self.closed = False
        self.box = None

    def launch(self, managed, request, payload, timeout):
        from .sandbox_deployment import require_validation_scope

        binding = restore_binding(self.context.row)
        require_validation_scope(self.settings, binding)
        if (
            request.tenant_id != binding.tenant_id
            or request.execution_id != binding.run_id
            or request.execution_id != self.context.execution_id
            or request.conversation_id != binding.conversation_id
        ):
            raise ValueError("Run identity mismatch")
        self.managed = managed
        self.payload = payload
        self.started = time.monotonic()
        self.timeout = min(150, timeout)
        self.attempt = Attempt(
            tenant_id=binding.tenant_id,
            business_id=binding.business_id,
            workspace_id=binding.workspace_id,
            actor=binding.principal_id,
            run_id=binding.run_id,
            execution_id=request.execution_id,
            attempt=max(1, self.context.lease_epoch),
            fingerprint=hashlib.sha256(request.model_dump_json().encode()).hexdigest(),
            image=self.client.image,
            deployment=self.client.deployment,
            policy=self.client.policy,
            deadline=datetime.now(UTC) + timedelta(seconds=self.timeout),
        )
        self.task = asyncio.create_task(self.run())

    def output_pump(self, managed_id):
        if managed_id != self.managed:
            raise ValueError("Wrong execution")
        return self

    async def wait(self, managed_id, *, wall_seconds):
        self.output_pump(managed_id)
        return await asyncio.shield(self.task)

    async def cancel(self, managed_id):
        self.output_pump(managed_id)
        self.stop_requested.set()
        return await asyncio.shield(self.task)

    async def run(self):
        success = False
        reason = "runtime_host_exited"
        submitted = False
        try:
            async with asyncio.timeout(self.timeout):
                await self.worker.enqueue(self.attempt)
                submitted = True
                while not self.stop_requested.is_set():
                    claim = await self.worker.allocate(self.attempt)
                    if claim:
                        execution = asyncio.create_task(self.worker.execute(claim, self.command))
                        stopped = asyncio.create_task(self.stop_requested.wait())
                        try:
                            await asyncio.wait(
                                (execution, stopped), return_when=asyncio.FIRST_COMPLETED
                            )
                            if not self.stop_requested.is_set():
                                success = await execution is not None
                        finally:
                            stopped.cancel()
                            if not execution.done():
                                await self.worker.cancel(self.attempt)
                                execution.cancel()
                            await asyncio.gather(execution, stopped, return_exceptions=True)
                        break
                    if (await self.worker.runs.progress(self.attempt)).status != "queued":
                        break
                    await asyncio.sleep(0.25)
        except TimeoutError:
            reason = "runtime_host_wall_timeout"
        except Exception:  # noqa: BLE001 - suppress sensitive transport details
            success = False
        finally:
            self.closed = True
            self.ready.set()
            try:
                if submitted and not success:
                    await self.worker.cancel(self.attempt)
            finally:
                # Keep the command binding through fenced cleanup. A broken
                # stream can leave the guest process alive after box.close().
                if self.box is not None:
                    self.client.commands.pop(self.box.id, None)
        if self.stop_requested.is_set():
            reason = "runtime_host_cancelled"
        return ProcessResult(
            managed_id=self.managed,
            run_id=self.attempt.run_id,
            final_state="exited",
            reason_code=reason,
            exit_code=0 if success else 1,
            stdout=b"".join(self.stdout.chunks),
            stdout_truncated=self.stdout.truncated,
            wall_seconds=time.monotonic() - self.started,
        )

    @property
    def artifact_tools(self):
        return self.exports.tools if hasattr(self, "exports") else []

    async def stage_artifact(self, name, args):
        return await self.exports.stage(name, args)

    async def write_frame(self, managed_id, frame):
        self.output_pump(managed_id)
        async with self.lock, asyncio.timeout(12):
            await self.ready.wait()
            if self.closed or not self.box:
                raise BrokenPipeError
            await self.box.files.write_file(
                "/workspace/tmp/frame", frame.removesuffix(b"\n"), mode=600
            )
            result = await self.box.commands.run([*LAUNCH, "send"])
            if result.error or result.exit_code != 0:
                raise BrokenPipeError

    def close_input(self, managed_id):
        if not self.closed:
            asyncio.create_task(self.end_input(managed_id))

    async def end_input(self, managed_id):
        try:
            await self.write_frame(managed_id, b"")
        except Exception:  # noqa: BLE001 - suppress sensitive transport details
            self.stop_requested.set()

    async def command(self, handle, claim, deadline, output_limit):
        async with self.client.connect(handle) as box:
            if box.id != handle:
                raise ValueError("Instance mismatch")
            await self.client.verify(box)
            await verify_listeners(self.settings, self.client)
            self.box = box
            attempt = self.attempt
            plan = GrantPlan(
                mode="live",
                runtime_epoch=self.context.lease_epoch,
                profile_id=self.config.model_profile_id,
                profile_version=self.config.model_profile_version,
                tools=tuple(
                    sorted(
                        set(
                            self.context.row["config"]["agent"]["config"].get("tool_names") or ()
                        ).intersection(TOOLS)
                    )
                ),
                request_limit=64,
                output_limit=output_limit,
                ttl=150,
            )
            provider = await self.resolver.resolve(
                attempt.tenant_id, plan.profile_id, plan.profile_version, attempt.workspace_id
            )
            authority = SandboxAuthority(self.worker.runs, self.settings, self.client.policy)
            tickets = await authority.issue(attempt, claim, handle, plan)
            target = destinations(self.settings)
            env = target.environment(tickets)
            staging = time.monotonic()
            files = SandboxFiles(self.engine, self.settings, dict(self.context.row), claim, box)
            if self.context.row["config"].get("attachment_ids"):
                await files.stage(BUDGET)
            self.exports = Exports(files)
            if self.settings.opensandbox_artifacts_enabled and self.payload is None:
                await self.exports.prepare(BUDGET)
            input_ms = round((time.monotonic() - staging) * 1000)
            await box.files.write_file(
                "/workspace/tmp/config.toml", target.home(provider.home_config.model), mode=600
            )
            if self.payload:
                await box.files.write_file("/workspace/tmp/prompt", self.payload, mode=600)
            await box.files.write_file("/workspace/tmp/tickets", json.dumps(env), mode=600)
            pending = ""
            completed = False

            async def init(event):
                self.client.commands[handle] = event.id

            async def stdout(event):
                nonlocal pending, completed
                if self.stop_requested.is_set():
                    return
                pending += event.text
                while "\n" in pending:
                    line, pending = pending.split("\n", 1)
                    if (
                        line == "NEXUSDESK_RELAY_READY"
                        and self.payload is None
                        and not self.ready.is_set()
                    ):
                        await self.worker.runs.mark_ready(
                            claim, input_ms, round((time.monotonic() - engine_started) * 1000)
                        )
                        self.ready.set()
                        continue
                    if self.payload is None:
                        frame = json.loads(line)
                        if frame.get("method") == "turn/completed":
                            completed = frame["params"]["turn"]["status"] == "completed"
                    if any(token in line for token in env.values()) or not self.stdout.feed(
                        (line + "\n").encode()
                    ):
                        self.stop_requested.set()
                        return
                if len(pending) > output_limit:
                    self.stop_requested.set()

            try:
                engine_started = time.monotonic()
                result = await box.commands.run(
                    [*LAUNCH, self.config.protocol.value],
                    opts=RunCommandOpts(
                        working_directory=str(PROJECT), timeout=deadline - datetime.now(UTC)
                    ),
                    handlers=ExecutionHandlers(
                        on_init=init, on_stdout=stdout, skip_accumulation=True
                    ),
                )
                if pending or result.error or result.exit_code != 0 or self.stop_requested.is_set():
                    raise OSError("Remote protocol failed")
                if self.payload is None and not completed:
                    raise OSError("App Server turn did not complete")
                if self.settings.opensandbox_artifacts_enabled:
                    return await files.collect_outputs(BUDGET, self.exports)
                return None
            finally:
                self.closed = True
                self.ready.set()
