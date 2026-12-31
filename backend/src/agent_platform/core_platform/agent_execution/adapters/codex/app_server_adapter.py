"""Controlled single-run Codex App Server adapter. Session files and process ownership remain Host-scoped."""

import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from ....platform_services.persistence.store import DomainError
from ...contracts import (
    AdapterExecutionError,
    AgentEvent,
    EngineCapabilities,
    ExecutionErrorCategory,
    ExecutionErrorCode,
    ExecutionHandle,
    ExecutionRequest,
    ExecutionResult,
)
from ...host.process_supervisor import SupervisorStateError
from .adapter import CodexCliAdapter, _configuration_error, _failed
from .app_server import AppServerProtocolError
from .app_server_transport import AppServerConnection
from .app_server_turn import AppServerTurn, identity
from .config import CodexProtocol
from .events import CodexEventMapper
from .interactions import TurnControls, TurnMailbox

APP_SERVER_ID = "codex-app-server"
APP_SERVER_ARGV = ("app-server", "--listen", "stdio://")
_RPC_ERRORS = (
    SQLAlchemyError,
    DomainError,
    OSError,
    TimeoutError,
    ValueError,
    TypeError,
    KeyError,
    SupervisorStateError,
    AdapterExecutionError,
)


class CodexAppServerAdapter(CodexCliAdapter):
    """Share CLI admission, private home, broker and Host supervision only."""

    _duplex = True
    _mailbox: TurnMailbox | None = None

    @staticmethod
    def declared() -> EngineCapabilities:
        return EngineCapabilities(
            streaming=True,
            cancellation=True,
            native_events=True,
            workspace_required=True,
            interactive_input=True,
            human_approval=True,
            terminal_execution=True,
            persistent_session=True,
            session_resume=True,
        )

    async def get_capabilities(self) -> EngineCapabilities:
        return self.declared()

    def bind_controls(self, mailbox: TurnMailbox) -> None:
        if self._request is not None:
            raise _configuration_error(ExecutionErrorCode.INVALID_ADAPTER_STATE)
        self._mailbox = mailbox

    @property
    def protocol_id(self) -> str:
        return CodexProtocol.APP_SERVER.value

    def _command(self) -> tuple[str, tuple[str, ...]]:
        return APP_SERVER_ID, APP_SERVER_ARGV

    async def start(self, request: ExecutionRequest) -> ExecutionHandle:
        if (
            self._config.protocol is not CodexProtocol.APP_SERVER
            or self._persistent_session != (self._config.session_mode == "persistent")
            or (
                self._persistent_session
                and (
                    not request.conversation_id
                    or not request.effective_capabilities.get("persistent_session")
                )
            )
            or (
                self._prior_session is not None
                and (
                    not self._persistent_session
                    or not request.effective_capabilities.get("session_resume")
                )
            )
            or (self._mailbox is not None and self._mailbox.run_id != request.execution_id)
        ):
            raise _configuration_error(ExecutionErrorCode.INVALID_REQUEST)
        handle = await super().start(request)
        assert self._managed_id is not None
        self._cancelling = False
        self._rpc = AppServerConnection(self._host, self._managed_id, self._config)
        self._turn = AppServerTurn(
            CodexEventMapper(
                execution_id=handle.execution_id,
                engine_id=self.engine_id,
                protocol_id=self.protocol_id,
                adapter_version=self.adapter_version,
                engine_session_id=handle.provider_session_id,
                trace_id=request.trace_id,
                clock=self._clock,
                id_factory=self._id_factory,
                diagnostics=self._diagnostics,
            )
        )
        self._stop_stream = self._host.output_pump(self._managed_id).stop_requested
        self._driver = asyncio.create_task(self._drive(handle))
        self._driver.add_done_callback(lambda _: self._turn.changed.set())
        return handle

    async def _execute(self, reader: asyncio.Task[None]) -> None:
        assert self._request is not None
        flags = self._request.effective_capabilities
        self._rpc.interactive = self._mailbox is not None and (
            flags.get("interactive_input", False) or flags.get("human_approval", False)
        )
        await self._rpc.initialize()
        approval = (
            self._rpc.interactive
            and flags.get("human_approval", False)
            and self._config.approval_mode == "on-request"
        )
        assert self._private_home is not None
        options = {
            "approvalPolicy": "on-request" if approval else "never",
            "sandbox": "read-only",
            "cwd": str(self._private_home.parent),
        }
        if self._rpc.interactive and getattr(self._host, "artifact_tools", None):
            options["dynamicTools"] = self._host.artifact_tools
        if self._prior_session:
            response = await self._rpc.call(
                "thread/resume", {**options, "threadId": str(self._prior_session[1])}
            )
        else:
            response = await self._rpc.call(
                "thread/start", {**options, "ephemeral": not self._persistent_session}
            )
        self._turn.thread = identity(response["thread"]["id"])
        if self._persistent_session:
            self._native_session_id = UUID(self._turn.thread)
            if self._prior_session and self._native_session_id != self._prior_session[1]:
                raise AppServerProtocolError("session identity mismatch")
        response = await self._rpc.call(
            "turn/start",
            {
                "threadId": self._turn.thread,
                "input": [{"type": "text", "text": self._stdin_payload(self._request).decode()}],
            },
        )
        self._turn.bind_turn(response["turn"]["id"])
        finished = asyncio.create_task(self._turn.finished.wait())
        tasks = {finished}
        if self._mailbox and self._rpc.interactive:
            controls = TurnControls(
                self._mailbox,
                self._rpc,
                self._turn,
                flags,
                approval,
                min(self._config.timeout_seconds, 300),
                str(self._private_home.parent),
            )
            tasks.add(asyncio.create_task(controls.serve()))
        try:
            done, _ = await asyncio.wait({reader, *tasks}, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            if not self._turn.finished.is_set():
                raise AppServerProtocolError("missing terminal notification")
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if self._mailbox and self._rpc.interactive:
                await self._mailbox.close()

    async def _drive(self, handle: ExecutionHandle) -> ExecutionResult:
        assert self._managed_id is not None and self._stop_stream is not None
        reader = asyncio.create_task(self._rpc.read(self._lines(handle), self._turn.notify))
        fault = False
        try:
            await self._execute(reader)
            if not reader.done():
                self._host.close_input(self._managed_id)
                await asyncio.wait_for(asyncio.shield(reader), timeout=5)
            await reader
        except _RPC_ERRORS:
            fault = True
        finally:
            if not reader.done() or self._process_result is None:
                self._stop_stream.set()
            await asyncio.gather(reader, return_exceptions=True)
            result = await self._wait(handle)
        if result.final_state == "cleanup_failed" or result.reason_code not in (
            "runtime_host_exited",
            "runtime_host_cancelled",
        ):
            terminal = self._map_result(handle, result)
        elif self._turn.status == "interrupted" or (self._cancelling and not self._turn.status):
            terminal = ExecutionResult(
                execution_id=handle.execution_id,
                engine_id=self.engine_id,
                protocol_id=self.protocol_id,
                adapter_version=self.adapter_version,
                status="cancelled",
            )
        elif fault or not self._turn.status:
            terminal = _failed(
                handle.execution_id,
                ExecutionErrorCategory.PROTOCOL_ERROR,
                ExecutionErrorCode.PROTOCOL_ERROR,
            )
        elif self._turn.status == "failed" or result.exit_code != 0:
            terminal = _failed(
                handle.execution_id,
                ExecutionErrorCategory.ENGINE_UNAVAILABLE,
                ExecutionErrorCode.ENGINE_UNAVAILABLE,
            )
        else:
            terminal = ExecutionResult(
                execution_id=handle.execution_id,
                engine_id=self.engine_id,
                protocol_id=self.protocol_id,
                adapter_version=self.adapter_version,
                status="completed",
                output=self._turn.output,
                usage=self._turn.usage,
            )
        return terminal.model_copy(update={"protocol_id": self.protocol_id})

    async def _stream(self, handle: ExecutionHandle) -> AsyncIterator[AgentEvent]:
        self._execution_for(handle)
        while True:
            self._turn.changed.clear()
            while self._turn.events:
                yield self._turn.events.popleft()
            if self._driver.done():
                self._driver.result()
                return
            await self._turn.changed.wait()

    async def collect_result(self, handle: ExecutionHandle) -> ExecutionResult:
        self._execution_for(handle)
        return await asyncio.shield(self._driver)

    async def cancel(self, handle: ExecutionHandle) -> None:
        self._execution_for(handle)
        if not self._driver.done() and not self._cancelling and not self._turn.status:
            self._cancelling = True
            try:
                async with asyncio.timeout(3):
                    if self._turn.turn:
                        await self._rpc.call(
                            "turn/interrupt",
                            {"threadId": self._turn.thread, "turnId": self._turn.turn},
                        )
                        await self._turn.finished.wait()
            except _RPC_ERRORS:
                pass
            if not self._turn.finished.is_set():
                assert self._stop_stream is not None
                self._stop_stream.set()
        await asyncio.shield(self._driver)
