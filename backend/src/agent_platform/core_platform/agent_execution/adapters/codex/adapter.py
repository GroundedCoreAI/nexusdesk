"""Stage A Codex CLI engine adapter (Phase 5, 02 FR-1-FR-6).

The adapter is a thin protocol translation layer:

* :meth:`CodexCliAdapter.start` consults the deployment gate, builds one
  :class:`~...host.host_models.ProcessSpec`, and hands it to the injected
  :class:`~...host.runtime_host.RuntimeHost`. It never spawns, signals, or reaps a
  process itself (an AST pin test enforces the absence of ``subprocess``,
  ``signal``, ``os.kill`` and ``Popen``).
* The public :class:`~...contracts.ExecutionHandle` keeps ``process_id=None``
  (Phase 4 08 R-4b); OS identity stays inside the Host's private models.
* :meth:`CodexCliAdapter.stream_events` maps the Host's bounded stdout through
  :class:`~.events.CodexEventMapper`.
* :meth:`CodexCliAdapter.collect_outcome` returns the private outcome including
  Memory history. A completed Run must never carry an empty ``history``: the
  Repository hands it to ``on_completed``, which overwrites
  ``runtime_conversations.history`` with whatever it receives.

Prompt delivery
---------------
The prompt travels on the Host's opt-in stdin channel (08 R18): :meth:`start`
encodes ``request.input`` to UTF-8 and hands the bytes to ``ProcessSpec`` as
``stdin_payload``. ``ProcessRunner`` writes it and closes the pipe, which is
what makes ``codex exec … -`` start its turn. The prompt never enters ``argv``,
the environment, a filename, metadata, an event payload, a log line or an
exception message, and it is outside ``command_digest`` (which stays
executable id + argv). Encoding happens here, once, because a failure has a
defined semantic: an unencodable prompt is ``INVALID_REQUEST``.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, AsyncExitStack, aclosing
from pathlib import Path
from uuid import UUID, uuid4

from ...contracts import (
    AdapterExecutionError,
    AgentEvent,
    ConfigurationError,
    EngineCapabilities,
    ExecutionError,
    ExecutionErrorCategory,
    ExecutionErrorCode,
    ExecutionHandle,
    ExecutionRequest,
    ExecutionResult,
    ensure_handle_identity,
    ensure_request_identity,
)
from ...events.diagnostics import ParserDiagnosticCollector
from ...host.host_models import (
    MAX_STDIN_PAYLOAD_BYTES,
    ProcessResult,
    ProcessSpec,
    ResourcePolicy,
)
from ...host.runtime_host import HostStartError, RuntimeHost
from ...orchestration.execution_lifecycle import ExecutionOutcome
from ...workspace.execution_workdir import WorkdirOperationError, ensure_private_engine_home
from ...workspace.workspace_policy import WorkspacePathError, normalize_relative_path
from .cli_exec import (
    CODEX_CLI_EXECUTABLE_ID,
    CODEX_CLI_FIXED_ARGV,
    CODEX_CLI_RESUME_EXECUTABLE_ID,
    CODEX_CLI_RESUME_PREFIX,
    CODEX_CLI_START_ARGV,
    CODEX_CLI_START_EXECUTABLE_ID,
    CODEX_CLI_STDIN_ARGV,
)
from .config import (
    GATE_DENIED_PROTOCOL,
    GATE_DENIED_TENANT,
    GATE_DENIED_VERSION,
    CodexConfig,
    CodexProtocol,
    CodexStageGate,
)
from .events import CodexEventMapper, CodexEventParser, native_thread_id, parse_usage
from .home_config import CodexEngineHomeConfig, write_private_engine_config
from .session_storage import persist_codex_rollout, restore_codex_rollout
from .workspace_bridge import WorkspaceBridge

ENGINE_ID = "codex"
PROTOCOL_ID = "cli_exec"
ADAPTER_VERSION = "v1"

# Stage A declares exactly what the Composition root registers. The
# Orchestrator's ``_assert_declared`` compares these two objects field by field,
# so this constant is the single declaration for both sides.
DECLARED_CAPABILITIES = EngineCapabilities(
    streaming=True,
    cancellation=True,
    native_events=True,
    workspace_required=True,
)

_GATE_CODES: dict[str, ExecutionErrorCode] = {
    GATE_DENIED_VERSION: ExecutionErrorCode.ADAPTER_DISABLED,
    GATE_DENIED_TENANT: ExecutionErrorCode.ADAPTER_DISABLED,
    GATE_DENIED_PROTOCOL: ExecutionErrorCode.PROTOCOL_DISABLED,
}


def declared_capabilities() -> EngineCapabilities:
    """The one Stage A declaration shared by Registry metadata and the instance."""
    return DECLARED_CAPABILITIES


def _configuration_error(code: ExecutionErrorCode) -> ConfigurationError:
    return ConfigurationError(
        ExecutionError(category=ExecutionErrorCategory.CONFIGURATION_ERROR, code=code)
    )


def _bounded_error(
    category: ExecutionErrorCategory, code: ExecutionErrorCode
) -> AdapterExecutionError:
    return AdapterExecutionError(ExecutionError(category=category, code=code))


def _failed(
    execution_id: UUID,
    category: ExecutionErrorCategory,
    code: ExecutionErrorCode,
) -> ExecutionResult:
    return ExecutionResult(
        execution_id=execution_id,
        engine_id=ENGINE_ID,
        protocol_id=PROTOCOL_ID,
        adapter_version=ADAPTER_VERSION,
        status="failed",
        error=ExecutionError(category=category, code=code),
    )


def _answer_text(value: dict) -> str | None:
    """One assistant answer from either measured transcript shape, or ``None``.

    ``item.*`` (real CLI) is checked first: ``item.completed`` carries an
    ``item`` object whose ``type`` is ``agent_message`` for an answer and
    ``error`` for a diagnostic. The flat shape is the fixture contract.
    """
    item = value.get("item")
    event_type = value.get("type")
    if isinstance(item, dict):
        item_type = item.get("type")
        item_text = item.get("text")
        if (
            item_type == "agent_message"
            and isinstance(item_text, str)
            and isinstance(event_type, str)
            and event_type.endswith("completed")
        ):
            return item_text
        return None
    text = value.get("text")
    if (
        isinstance(text, str)
        and isinstance(event_type, str)
        and event_type.endswith("completed")
        and "usage" not in value
    ):
        return text
    return None


class CodexCliAdapter:
    """Single-execution Stage A adapter over one injected RuntimeHost."""

    _duplex = False

    def __init__(
        self,
        host: RuntimeHost,
        *,
        config: CodexConfig,
        gate: CodexStageGate,
        workdir_root: Path,
        resource_policy: ResourcePolicy,
        history: Sequence[Mapping[str, object]] = (),
        ownership: object | None = None,
        credential_broker: object | None = None,
        credential_ref: object | None = None,
        engine_home_config: CodexEngineHomeConfig | None = None,
        clock: object | None = None,
        id_factory: object | None = None,
        provider_resolver: object | None = None,
        path_env: str | None = None,
        diagnostics: ParserDiagnosticCollector | None = None,
        persistent_session: bool = False,
        prior_session: tuple[UUID, UUID] | None = None,
        initial_instructions: str | None = None,
        workspace_bridge: WorkspaceBridge | None = None,
        prepare_inputs: Callable[[Path], AbstractAsyncContextManager[None]] | None = None,
        prepare_skills: Callable[[Path], Awaitable[None]] | None = None,
    ) -> None:
        self._host = host
        # Internal Fencing evidence captured from the claimed ExecutionContext;
        # never serialized into the public handle or request.
        self._ownership = ownership
        # R-18(a): the Host consumes the grant before spawn; the adapter passes
        # the credential reference and audience so the Host binds it to this Run.
        # ``credential_ref`` is the optional deployment-level override; the
        # published Codex block remains the legacy fallback.
        self._credential_broker = credential_broker
        self._credential_ref = credential_ref
        self._engine_home_config = engine_home_config
        # Q3: injected ModelGateway provider resolver (None keeps the legacy
        # lane). Q5: deployment-owned PATH wins over the published path_env.
        self._provider_resolver = provider_resolver
        self._path_env = path_env
        self._diagnostics = diagnostics
        self._persistent_session = persistent_session
        self._prior_session = prior_session
        self._prepare_inputs = prepare_inputs
        self._inputs = AsyncExitStack()
        self._prepare_skills = prepare_skills
        self._initial_instructions = initial_instructions
        self._workspace_bridge = workspace_bridge
        self._saved_storage_key: UUID | None = None
        self._config = config
        self._gate = gate
        self._root = workdir_root
        self._resource_policy = resource_policy
        # The claimed row's retained history arrives through the composition
        # factory (the frozen ``ExecutionRequest`` carries no history field).
        self._history = [dict(item) for item in history]
        self._clock = clock
        self._id_factory = id_factory
        self._request: ExecutionRequest | None = None
        self._handle: ExecutionHandle | None = None
        self._managed_id: UUID | None = None
        self._private_home: Path | None = None
        # Host ``wait``/``cancel`` untrack a record once it reaches a terminal
        # result, so a second call would raise SupervisorStateError. The first
        # terminal observation is cached here and every later read serves it.
        self._process_result: ProcessResult | None = None
        self._live_wait: asyncio.Task[ProcessResult] | None = None
        self._stop_stream: asyncio.Event | None = None
        self._native_session_id: UUID | None = None
        self._terminal: ExecutionResult | None = None
        self._stream_claimed = False

    # -- identity ---------------------------------------------------------

    @property
    def engine_id(self) -> str:
        return ENGINE_ID

    @property
    def protocol_id(self) -> str:
        return PROTOCOL_ID

    @property
    def adapter_version(self) -> str:
        return ADAPTER_VERSION

    async def get_capabilities(self) -> EngineCapabilities:
        return declared_capabilities()

    @property
    def timeout_seconds(self) -> int:
        """Configured ceiling; the Run deadline and Host wall stay authoritative."""
        return self._config.timeout_seconds

    # -- lifecycle --------------------------------------------------------

    async def start(self, request: ExecutionRequest) -> ExecutionHandle:
        try:
            return await self._start(request)
        except BaseException:
            await self._inputs.aclose()
            if self._workspace_bridge is not None:
                await self._workspace_bridge.close()
            raise

    def _command(self) -> tuple[str, tuple[str, ...]]:
        executable_id, argv = CODEX_CLI_EXECUTABLE_ID, CODEX_CLI_FIXED_ARGV
        if self._persistent_session:
            executable_id, argv = CODEX_CLI_START_EXECUTABLE_ID, CODEX_CLI_START_ARGV
            if self._prior_session is not None:
                executable_id = CODEX_CLI_RESUME_EXECUTABLE_ID
                argv = (
                    *CODEX_CLI_RESUME_PREFIX,
                    str(self._prior_session[1]),
                    *CODEX_CLI_STDIN_ARGV,
                )
        return executable_id, argv

    async def _start(self, request: ExecutionRequest) -> ExecutionHandle:
        """Gate, then start exactly one Host-managed process group."""
        if not isinstance(request, ExecutionRequest):
            raise _configuration_error(ExecutionErrorCode.INVALID_REQUEST)
        ensure_request_identity(request, self)
        if self._request is not None:
            raise _configuration_error(ExecutionErrorCode.INVALID_ADAPTER_STATE)
        if self._config.protocol.value != self.protocol_id:
            raise _configuration_error(ExecutionErrorCode.PROTOCOL_DISABLED)
        denial = self._gate.denial(
            CodexProtocol(self.protocol_id),
            version=self._config.version,
            tenant_id=request.tenant_id,
        )
        if denial is not None:
            raise _configuration_error(_GATE_CODES[denial])

        # Resolve the launch plan. Gateway lane (Q3): the published profile's
        # primary route supplies both the per-run home config and the credential
        # reference, and no DeepSeek or legacy reference participates. Legacy
        # lane: deployment-global home config plus the constructor-provided
        # deployment credential reference, falling back to the published one.
        home_config: CodexEngineHomeConfig | None = self._engine_home_config
        credential_ref: UUID | None = None
        if self._config.model_profile_id is not None and self._provider_resolver is not None:
            try:
                plan = await self._provider_resolver.resolve(
                    request.tenant_id,
                    self._config.model_profile_id,
                    self._config.model_profile_version,
                    str(request.workspace_id),
                )
            except Exception:  # noqa: BLE001 - resolver crosses a DB/allowlist boundary.
                # CodexRouteError (and any resolver/DB failure) must not escape as
                # a raw exception: _safe_legacy_code would sanitize it to the
                # opaque "execution_error". INVALID_REQUEST mirrors the React
                # adapter's mapping of Gateway resolution faults, so the Run
                # carries a classified, secret-free configuration code instead.
                raise _configuration_error(ExecutionErrorCode.INVALID_REQUEST) from None
            home_config = plan.home_config
            credential_ref = plan.credential_ref
        else:
            # P6/G5: both references carry only UUIDs, never secret values. Parse
            # the effective legacy one here and hand an explicit audience to the
            # Host; never let the Host fall back to "native"/"default", which
            # would broaden credential reuse.
            raw_credential_ref: object | None = self._credential_ref
            if raw_credential_ref is None:
                raw_credential_ref = self._config.credential_ref
            if raw_credential_ref is not None:
                try:
                    credential_ref = (
                        raw_credential_ref
                        if isinstance(raw_credential_ref, UUID)
                        else UUID(str(raw_credential_ref))
                    )
                except (TypeError, ValueError, AttributeError):
                    raise _bounded_error(
                        ExecutionErrorCategory.ENGINE_UNAVAILABLE,
                        ExecutionErrorCode.ENGINE_UNAVAILABLE,
                    ) from None

        broker_audience: dict[str, str] = {}
        if credential_ref is not None:
            if (
                self._credential_broker is None
                or home_config is None
                or request.workspace_id is None
            ):
                raise _bounded_error(
                    ExecutionErrorCategory.ENGINE_UNAVAILABLE,
                    ExecutionErrorCode.ENGINE_UNAVAILABLE,
                )
            broker_audience = {
                "engine_id": self.engine_id,
                "protocol_id": self.protocol_id,
                "workspace_id": str(request.workspace_id),
            }

        # 08 R18: encode once, here, before anything has a side effect. An
        # unencodable or over-ceiling prompt must not create the adhoc Workdir
        # below, and must never reach the Host as a truncated prompt.
        payload = self._stdin_payload(request)

        relative = self._workdir_relative(request)
        working_dir = self._contained_workdir(relative)
        # G3 (08 R-13/C5, Phase 5 stage-A P3): create the per-Execution private
        # CODEX_HOME scaffold inside the validated run workdir. P5 optionally
        # renders a key-free config.toml there and points the typed CODEX_HOME
        # slot at it; P6 owns the typed credential/env injection. A symlink or
        # ownership fault here is a WORKSPACE_ERROR before any Host call.
        try:
            private_home = ensure_private_engine_home(working_dir)
            if self._prepare_inputs:
                await self._inputs.enter_async_context(self._prepare_inputs(working_dir))
            # Q5: the deployment value is the single effective PATH. ``_path_env``
            # is injected by the composition root; the published path_env is only
            # a legacy fallback for callers that did not wire the setting.
            engine_env = {"PATH": self._path_env or self._config.path_env}
            if self._duplex:
                engine_env["CODEX_HOME"] = str(private_home)
            if self._prepare_skills is not None:
                await self._prepare_skills(private_home)
                engine_env["CODEX_HOME"] = str(private_home)
            bridge_config = await self._workspace_bridge.start() if self._workspace_bridge else ""
            if home_config is not None or bridge_config:
                write_private_engine_config(private_home, home_config, bridge_config=bridge_config)
                engine_env["CODEX_HOME"] = str(private_home)
            if self._persistent_session:
                engine_env["CODEX_HOME"] = str(private_home)
                if self._prior_session is not None:
                    previous_storage, previous_session = self._prior_session
                    await asyncio.to_thread(
                        restore_codex_rollout,
                        self._root,
                        previous_storage,
                        previous_session,
                        private_home,
                    )
        except (OSError, WorkdirOperationError):
            raise _bounded_error(
                ExecutionErrorCategory.WORKSPACE_ERROR, ExecutionErrorCode.WORKSPACE_ERROR
            ) from None
        self._private_home = private_home

        executable_id, argv = self._command()
        spec = ProcessSpec(
            executable_id=executable_id,
            argv=argv,
            # 08 R17: the Host starts targets with an empty environment, and the
            # installed CLI is a ``#!/usr/bin/env node`` launcher. Without PATH
            # the kernel fails the exec itself (measured exit 127). PATH and
            # CODEX_HOME are typed, non-secret slots; credentials/proxies/host
            # values have no field to travel in.
            environment=engine_env,
            # P6/G5: a typed, closed-allowlist variable name. The Host binds the
            # Broker secret to it after issue/consume and clears this slot. The
            # resolved plan's env_key (OPENAI_API_KEY in the Gateway lane) is
            # used, never the deployment placeholder's key.
            credential_env_key=(
                home_config.env_key
                if credential_ref is not None and home_config is not None
                else None
            ),
            # 08 R18: the prompt goes to the Host stdin channel, never argv.
            stdin_payload=None if self._duplex else payload,
            duplex=self._duplex,
            workdir_relative_path=relative,
            resource_policy=self._resource_policy,
        )
        try:
            managed = await self._host.start(
                spec,
                run_id=request.execution_id,
                tenant_id=request.tenant_id,
                working_dir=working_dir,
                credential_ref=credential_ref,
                broker_audience=broker_audience,
            )
        except HostStartError:
            # HostStartError is an internal Host failure, not an adapter error:
            # do not let its reason code or exception text escape the public
            # vocabulary (D21). Start failures are engine-unavailable here for
            # the same reason the terminal-result mapper uses that catalog code.
            raise _bounded_error(
                ExecutionErrorCategory.ENGINE_UNAVAILABLE, ExecutionErrorCode.ENGINE_UNAVAILABLE
            ) from None
        self._managed_id = managed.managed_id
        # R-4b: no OS identity crosses into the public handle.
        handle = ExecutionHandle(
            execution_id=request.execution_id,
            engine_id=self.engine_id,
            protocol_id=self.protocol_id,
            adapter_version=self.adapter_version,
            provider_session_id=str(managed.managed_id),
            process_id=None,
        )
        self._request = request
        self._handle = handle
        return handle

    def stream_events(self, handle: ExecutionHandle) -> AsyncIterator[AgentEvent]:
        """One-claim stream; not a coroutine function (contract requirement)."""
        if self._stream_claimed:
            # D17: a second claim would rebuild the mapper and restart the
            # sequence at 1, producing duplicate identities for one execution.
            raise _configuration_error(ExecutionErrorCode.INVALID_ADAPTER_STATE)
        self._stream_claimed = True
        return self._stream(handle)

    async def _lines(self, handle: ExecutionHandle) -> AsyncIterator[bytes]:
        if self._process_result is not None or not hasattr(self._host, "output_pump"):
            for line in (await self._wait(handle)).stdout.splitlines():
                yield line
            return
        assert self._managed_id is not None
        pump = self._host.output_pump(self._managed_id)
        recorder = pump.stdout
        self._stop_stream = pump.stop_requested
        waiter = asyncio.create_task(self._wait(handle))
        self._live_wait = waiter
        waiter.add_done_callback(lambda _: recorder.changed.set())
        pending = bytearray()
        cursor = 0
        try:
            while True:
                recorder.changed.clear()
                while cursor < len(recorder.chunks):
                    parts = recorder.chunks[cursor].split(b"\n")
                    cursor += 1
                    for part in parts[:-1]:
                        pending.extend(part)
                        yield bytes(pending)
                        pending.clear()
                    pending.extend(parts[-1])
                if waiter.done():
                    result = waiter.result()
                    if pending and not result.stdout_truncated:
                        yield bytes(pending)
                    return
                await recorder.changed.wait()
        except asyncio.CancelledError:
            # Closing a reader after one event must still allow collect_outcome.
            # Only task cancellation or an explicit abort should stop the process.
            pump.stop_requested.set()
            await asyncio.shield(waiter)
            raise

    async def _stream(self, handle: ExecutionHandle) -> AsyncIterator[AgentEvent]:
        self._execution_for(handle)
        mapper = CodexEventMapper(
            execution_id=handle.execution_id,
            engine_id=self.engine_id,
            protocol_id=self.protocol_id,
            adapter_version=self.adapter_version,
            engine_session_id=handle.provider_session_id,
            trace_id=self._request.trace_id if self._request is not None else None,
            clock=self._clock,
            id_factory=self._id_factory,
            diagnostics=self._diagnostics,
        )
        try:
            async with aclosing(self._lines(handle)) as lines:
                async for line in lines:
                    if not line.strip():
                        continue
                    for event in mapper.map_lines(
                        (line,),
                        max_line_bytes=self._resource_policy.output_max_bytes_per_stream,
                    ):
                        yield event
        except AdapterExecutionError:
            if self._live_wait is not None and not self._live_wait.done():
                await self.cancel(handle)
            # A malformed native line is a protocol failure of this execution:
            # remember it so the terminal collection reports failure instead of
            # the exit-code-zero "completed" reading.
            self._terminal = _failed(
                handle.execution_id,
                ExecutionErrorCategory.PROTOCOL_ERROR,
                ExecutionErrorCode.PROTOCOL_ERROR,
            )
            raise

    async def cancel(self, handle: ExecutionHandle) -> None:
        """Idempotent: a terminal observation is returned unchanged."""
        self._execution_for(handle)
        if self._process_result is not None or self._managed_id is None:
            return
        if self._live_wait is not None and self._stop_stream is not None:
            self._stop_stream.set()
            await asyncio.shield(self._live_wait)
            return
        if self._workspace_bridge:
            await self._workspace_bridge.close()
        try:
            self._process_result = await self._host.cancel(self._managed_id)
        finally:
            await self._inputs.aclose()

    async def collect_result(self, handle: ExecutionHandle) -> ExecutionResult:
        """Collect the terminal result, validating the transcript first.

        D17: this used to read stdout directly and therefore reported
        ``completed`` for a stream that ``stream_events`` calls a protocol
        error. Both paths now go through the same parser, so a malformed line
        is a `PROTOCOL_ERROR` regardless of which entry point a caller uses.
        """
        self._execution_for(handle)
        if self._terminal is not None:
            return self._terminal
        result = await self._wait(handle)
        try:
            self._validate_transcript(result)
        except AdapterExecutionError:
            self._terminal = _failed(
                handle.execution_id,
                ExecutionErrorCategory.PROTOCOL_ERROR,
                ExecutionErrorCode.PROTOCOL_ERROR,
            )
            return self._terminal
        terminal = self._map_result(handle, result)
        self._terminal = terminal
        return terminal

    def _validate_transcript(self, result: ProcessResult) -> None:
        """Raise the bounded protocol error if any non-empty line is malformed."""
        try:
            events = CodexEventParser(
                max_line_bytes=self._resource_policy.output_max_bytes_per_stream
            ).parse_lines(result.stdout.splitlines())
        except (TypeError, ValueError):
            raise _bounded_error(
                ExecutionErrorCategory.PROTOCOL_ERROR, ExecutionErrorCode.PROTOCOL_ERROR
            ) from None
        try:
            self._native_session_id = native_thread_id(events)
        except ValueError:
            # Older one-off producers may emit non-UUID thread names.
            self._native_session_id = None

    async def collect_outcome(self, handle: ExecutionHandle) -> ExecutionOutcome:
        """Private collection: completed outcomes always carry Memory history."""
        result = await self.collect_result(handle)
        if result.status == "cancelled":
            return ExecutionOutcome.from_result(result)
        if result.status != "completed":
            return ExecutionOutcome.from_result(result, legacy_error_code=self._legacy_code(result))
        if self._persistent_session and self._saved_storage_key is None:
            session_id = self._native_session_id
            if (
                session_id is None
                or self._private_home is None
                or (self._prior_session is not None and session_id != self._prior_session[1])
            ):
                return ExecutionOutcome(
                    status="failed", legacy_error_code="persistent_session_id_mismatch"
                )
            storage_key = uuid4()
            try:
                await asyncio.to_thread(
                    persist_codex_rollout, self._root, storage_key, session_id, self._private_home
                )
            except (OSError, WorkdirOperationError):
                return ExecutionOutcome(
                    status="failed", legacy_error_code="persistent_session_storage_failed"
                )
            self._saved_storage_key = storage_key
        return ExecutionOutcome.from_result(
            result,
            history=[*self._history, {"role": "assistant", "content": result.output or ""}],
            dropped=[],
            native_session_id=self._native_session_id,
            native_session_storage_key=self._saved_storage_key,
        )

    # -- internals --------------------------------------------------------

    def _execution_for(self, handle: ExecutionHandle) -> None:
        if not isinstance(handle, ExecutionHandle) or self._request is None:
            raise _configuration_error(ExecutionErrorCode.INVALID_HANDLE)
        ensure_handle_identity(self._request, handle)
        if self._handle is not None and (
            handle.provider_session_id != self._handle.provider_session_id
        ):
            raise _configuration_error(ExecutionErrorCode.INVALID_HANDLE)

    def _wall_seconds(self) -> float:
        """C6: the effective ceiling is the minimum of config, Run and Host wall."""
        deadline = self._request.timeout_seconds if self._request is not None else None
        candidates = [
            float(self._config.timeout_seconds),
            float(self._resource_policy.wall_seconds),
        ]
        if deadline is not None:
            candidates.append(float(deadline))
        return min(candidates)

    async def _wait(self, handle: ExecutionHandle) -> ProcessResult:
        if self._process_result is not None:
            return self._process_result
        if self._live_wait is not None and self._live_wait is not asyncio.current_task():
            return await asyncio.shield(self._live_wait)
        if self._managed_id is None:
            raise _configuration_error(ExecutionErrorCode.INVALID_HANDLE)
        try:
            self._process_result = await self._host.wait(
                self._managed_id,
                wall_seconds=self._wall_seconds(),
            )
        finally:
            await self._inputs.aclose()
            if self._workspace_bridge:
                await self._workspace_bridge.close()
        return self._process_result

    def _stdin_payload(self, request: ExecutionRequest) -> bytes:
        """The one place a prompt becomes bytes for the Host (08 R18).

        ``ExecutionRequest.input`` is bounded in *characters* by the public
        contract, so an over-ceiling UTF-8 encoding is the only case that can
        reach the byte bound; both rejections are ``INVALID_REQUEST`` before
        any Host call, any directory creation and before the payload could be
        truncated. The error carries a static catalog code only - never the
        prompt text and never the exception text.
        """
        try:
            prompt = request.input
            if self._initial_instructions and (
                self._prior_session is None or self._workspace_bridge is not None
            ):
                prompt = f"{self._initial_instructions}\n\n{prompt}"
            payload = prompt.encode("utf-8")
        except UnicodeEncodeError:
            # A lone surrogate cannot be encoded; it is a malformed request, not
            # an engine failure.
            raise _configuration_error(ExecutionErrorCode.INVALID_REQUEST) from None
        if len(payload) > MAX_STDIN_PAYLOAD_BYTES:
            raise _configuration_error(ExecutionErrorCode.INVALID_REQUEST)
        return payload

    def _workdir_relative(self, request: ExecutionRequest) -> str:
        if request.execution_workdir:
            return str(request.execution_workdir)
        # A caller may run without a prepared Workdir record; the Host still
        # requires an existing directory, so the adapter creates the
        # per-execution one under its own root with owner-only mode. This runs
        # only after the prompt passed its byte/encoding gate (08 R18), so a
        # rejected request never leaves an empty directory behind.
        relative = f"adhoc/{request.execution_id}"
        (self._root / relative).mkdir(parents=True, exist_ok=True, mode=0o700)
        return relative

    def _contained_workdir(self, relative: str) -> Path:
        """Resolve one Workdir strictly beneath the adapter root, or refuse.

        D13: ``(root / relative).resolve()`` alone is not containment - an
        absolute ``execution_workdir`` discards ``root`` entirely and ``..``
        escapes it, both of which merely passed the old ``is_dir()`` check.
        The authoritative validator is the Phase 4 workspace policy
        (``normalize_relative_path``: rejects absolute paths, drive letters,
        ``.``/``..``, encoded separators and non-lowercase components), and the
        resolved path is then re-checked against the root so a symlinked
        directory cannot escape either. Every rejection is ``WORKSPACE_ERROR``
        before any Host call.
        """
        try:
            normalize_relative_path(relative)
        except WorkspacePathError:
            raise _bounded_error(
                ExecutionErrorCategory.WORKSPACE_ERROR, ExecutionErrorCode.WORKSPACE_ERROR
            ) from None
        root = self._root.resolve()
        try:
            candidate = (root / relative).resolve()
        except (OSError, RuntimeError):  # symlink loop, permission fault, ...
            raise _bounded_error(
                ExecutionErrorCategory.WORKSPACE_ERROR, ExecutionErrorCode.WORKSPACE_ERROR
            ) from None
        if not candidate.is_relative_to(root) or candidate == root:
            raise _bounded_error(
                ExecutionErrorCategory.WORKSPACE_ERROR, ExecutionErrorCode.WORKSPACE_ERROR
            )
        if not candidate.is_dir():
            raise _bounded_error(
                ExecutionErrorCategory.WORKSPACE_ERROR, ExecutionErrorCode.WORKSPACE_ERROR
            )
        return candidate

    def _map_result(self, handle: ExecutionHandle, result: ProcessResult) -> ExecutionResult:
        if result.final_state == "cleanup_failed":
            return _failed(
                handle.execution_id,
                ExecutionErrorCategory.RESOURCE_EXHAUSTED,
                ExecutionErrorCode.RESOURCE_EXHAUSTED,
            )
        if result.reason_code == "runtime_host_cancelled":
            return ExecutionResult(
                execution_id=handle.execution_id,
                engine_id=ENGINE_ID,
                protocol_id=PROTOCOL_ID,
                adapter_version=ADAPTER_VERSION,
                status="cancelled",
            )
        if result.reason_code == "runtime_host_wall_timeout":
            return _failed(
                handle.execution_id,
                ExecutionErrorCategory.TIMEOUT,
                ExecutionErrorCode.EXECUTION_TIMEOUT,
            )
        if result.reason_code in (
            "runtime_host_output_limit_exceeded",
            "runtime_host_resource_exceeded",
            "runtime_host_cleanup_race",
        ):
            return _failed(
                handle.execution_id,
                ExecutionErrorCategory.RESOURCE_EXHAUSTED,
                ExecutionErrorCode.RESOURCE_EXHAUSTED,
            )
        if result.reason_code != "runtime_host_exited" or result.exit_code != 0:
            return _failed(
                handle.execution_id,
                ExecutionErrorCategory.ENGINE_UNAVAILABLE,
                ExecutionErrorCode.ENGINE_UNAVAILABLE,
            )
        output, usage = self._completed_output(result)
        return ExecutionResult(
            execution_id=handle.execution_id,
            engine_id=ENGINE_ID,
            protocol_id=PROTOCOL_ID,
            adapter_version=ADAPTER_VERSION,
            status="completed",
            output=output,
            usage=usage,
        )

    @staticmethod
    def _completed_output(result: ProcessResult) -> tuple[str, dict[str, object]]:
        """Extract the final answer and measured usage from bounded stdout.

        Two transcript shapes are accepted because both are real:

        * the measured Codex 0.169.0 CLI shape (D6), where the answer is nested:
          ``{"type":"item.completed","item":{"type":"agent_message","text":"ok"}}``;
          ``item.type == "error"`` is a diagnostic, never an answer;
        * the flat Stage A fixture shape, ``{"type":"message.completed","text":...}``,
          which the earlier contract tests pin.

        Usage stays ``{"status": "unknown"}`` when the provider omitted it; a
        missing counter is never zero-filled, and the measured provider output
        has no ``total_tokens`` at all.
        """
        texts: list[str] = []
        usage: dict[str, object] = {"status": "unknown"}
        for line in result.stdout.splitlines():
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(value, dict):
                continue
            text = _answer_text(value)
            if text is not None:
                texts.append(text)
            parsed = parse_usage(value)
            if parsed.get("status") != "unknown":
                usage = parsed
        return ("\n".join(texts), usage)

    @staticmethod
    def _legacy_code(result: ExecutionResult) -> str:
        if result.error is None:
            return "execution_error"
        if result.error.code is ExecutionErrorCode.EXECUTION_TIMEOUT:
            return "run_timeout"
        if result.error.category is ExecutionErrorCategory.CANCELLED:
            return "execution_cancelled"
        return result.error.code.value


__all__ = [
    "ADAPTER_VERSION",
    "DECLARED_CAPABILITIES",
    "ENGINE_ID",
    "PROTOCOL_ID",
    "CodexCliAdapter",
    "declared_capabilities",
]
