import asyncio
import logging
from collections.abc import Awaitable, Callable, Mapping
from math import isfinite
from time import monotonic
from uuid import uuid4

from agent_platform.core_platform.agent_execution.events.envelope import from_agent_event
from agent_platform.core_platform.agent_execution.events.step_context import branches
from agent_platform.core_platform.agent_execution.orchestration.execution_context import (
    build_execution_context,
    enforce_execution_rollout,
)
from agent_platform.core_platform.agent_runtime import execution_steps as steps
from agent_platform.core_platform.agent_runtime.notify import QUEUE_CHANNEL
from agent_platform.core_platform.agent_runtime.schemas import (
    RuntimeFault,
    assistant_profile_fingerprint,
    skill_query_fingerprint,
)
from agent_platform.core_platform.authorization.assistant import assistant_run, run_allowed
from agent_platform.core_platform.authorization.bindings import (
    RunBinding,
    restore_binding,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.managed import (
    bind_snapshot,
    effective,
    reset_snapshot,
)
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.extension_contracts import (
    DEFAULT_BUSINESS_ID,
    DEFAULT_WORKSPACE_ID,
    BusinessScope,
    MemoryInjectionPort,
)

logger = logging.getLogger(__name__)


class RuntimeWorker:
    def __init__(
        self,
        repository,
        runtime,
        settings,
        fingerprint,
        notifier=None,
        listener=None,
        memory: MemoryInjectionPort | None = None,
        orchestrator=None,
        cleanup_confirmation=None,
        *,
        protected_run_check: Callable[[Mapping, RunBinding | None], Awaitable[Mapping | None]]
        | None = None,
    ):
        self.repository, self.runtime, self.settings = repository, runtime, settings
        self.fingerprint = fingerprint
        self.owner = uuid4()
        self.tasks = set()
        self.stopping = asyncio.Event()
        self.notifier = notifier
        self.listener = listener
        # Injected by the application composition root. The Runtime never
        # constructs a memory implementation itself.
        self.memory = memory
        self.orchestrator = orchestrator
        # T-09 seam: an injected Host/Workspace confirmation is awaited before
        # any cancellation reports ``cancelled``. Unset keeps pre-0069 behavior
        # for legacy tests; composition wires the real confirmation in T-10.
        self.cleanup_confirmation = cleanup_confirmation
        self.protected_run_check = protected_run_check
        self._recovery_coordinator = None

    def _log_orchestrator_terminal(self, row, status, started_at):
        selector = getattr(self.orchestrator, "selector", None)
        execution_tuple = (
            "/".join(selector)
            if isinstance(selector, tuple) and all(isinstance(item, str) for item in selector)
            else "unavailable"
        )
        duration_ms = (monotonic() - started_at) * 1000.0
        if not isfinite(duration_ms) or duration_ms < 0:
            duration_ms = 0.0
        if status == "failed":
            logger.info(
                "Run %s execution path=orchestrator tuple=%s status=failed "
                "error=execution_failed duration_ms=%.3f",
                row["id"],
                execution_tuple,
                duration_ms,
            )
        else:
            logger.info(
                "Run %s execution path=orchestrator tuple=%s status=%s duration_ms=%.3f",
                row["id"],
                execution_tuple,
                status,
                duration_ms,
            )

    async def _execute(self, row):
        started_at = monotonic()
        monitor_failure = False
        scope = BusinessScope(
            tenant_id=row["tenant_id"],
            business_id=row.get("business_id") or DEFAULT_BUSINESS_ID,
            workspace_id=row.get("workspace_id") or DEFAULT_WORKSPACE_ID,
        )
        scope_token = bind_scope(scope)
        # The claim's database-owned Fencing tuple. None only on the pre-0068
        # legacy shape; production always carries it after the 0068 claim.
        lease_epoch = row.get("lease_epoch")
        # Only the post-0068 production row carries the tuple. Omitting the
        # keyword for the legacy shape keeps old test/compat repository seams
        # callable while production always sends it.
        epoch_kwargs = {} if lease_epoch is None else {"lease_epoch": lease_epoch}

        async def emit(kind, data):
            if kind == "model.delta":
                # Transient best-effort telemetry; never touches the durable log.
                if self.notifier is not None:
                    await self.notifier.send(row["id"], {"k": "delta", **data})
                return
            await self.repository.append(row["id"], self.owner, kind, data, **epoch_kwargs)

        append_event = getattr(self.repository, "append_event", None)

        async def emit_envelope(event):
            """Persist one AgentEvent through the deduplicating Repository path."""
            if event.event_type == "model.delta":
                # Transient telemetry stays outside the durable cursor.
                if self.notifier is not None:
                    await self.notifier.send(row["id"], {"k": "delta", **event.payload})
                return
            if not callable(append_event):
                # Legacy/compat repository seam without the T-04 method keeps
                # the two-argument path (including its pre-migration shape).
                await emit(event.event_type, event.payload)
                return
            await append_event(
                row["id"],
                self.owner,
                from_agent_event(event),
                **epoch_kwargs,
            )

        class _WorkerEventSink:
            async def __call__(self, kind, data):
                return await emit(kind, data)

            async def emit_event(self, event):
                token = steps.branch.set(indexes.pop(event.event_id, None))
                try:
                    return await emit_envelope(event)
                finally:
                    steps.branch.reset(token)

        async def private_step(kind: str, number: int, index: int | None) -> None:
            await emit("execution.step", {"kind": kind, "round": number, "index": index})

        indexes = {}
        branches_token = branches.set(indexes if lease_epoch is not None else None)
        step_token = steps.recorder.set(private_step if lease_epoch is not None else None)
        event_sink = _WorkerEventSink()

        async def monitor(task):
            nonlocal monitor_failure
            while True:
                await asyncio.sleep(1)
                try:
                    stop = await self.repository.heartbeat(
                        row["id"],
                        self.owner,
                        self.settings.lease_seconds,
                        **epoch_kwargs,
                    )
                except Exception:  # noqa: BLE001 - isolate failures at the worker boundary
                    stop = "lost"  # Fail closed if lease ownership cannot be established.
                if stop != "ok":
                    monitor_failure = stop == "lost"
                    task.cancel()
                    return

        # The compared triple is the production registration, never
        # ``orchestrator.selector``: a double-injected selector is a test seam
        # for an Engine-specific adapter, and treating a published React row as
        # a mismatch under that seam would refuse the legacy path P2-IT-14
        # freezes. The refusal R-11/AC-10 requires is of a published
        # configuration that does not name the engine this deployment
        # registered (R-50).
        #
        # Which path serves the Run is decided once, here, and kept in a local:
        # the orchestrator serves every ordinary Run, while a protected knowledge
        # Run carries its own ``ProtectedKnowledgeModel`` harness from the guard
        # and therefore runs on the Runtime engine loop. Both decisions are
        # structural (is an orchestrator wired, did the guard attach a harness),
        # never a mutable settings read, so a mid-Run change cannot re-decide a
        # claimed row (03 §4.3, R-11/R-48).
        execution = None
        watcher = None
        authorization_denied = False
        # Bound before the first decision so every failure path below - including
        # the guard denial, which re-raises out of the inner block - reads a
        # local instead of hitting an unbound name (R-50).
        protected = False
        orchestrated = self.orchestrator is not None
        settings_token = None
        try:
            settings_token = await bind_snapshot(
                getattr(self.repository, "engine", None), self.settings, ("conversation", "memory")
            )
            try:
                binding = None
                if any(
                    row.get(key) is not None
                    for key in (
                        "authorization_binding",
                        "authorization_owner_id",
                        "conversation_authorization_owner_id",
                    )
                ):
                    binding = restore_binding(row)
                    if binding.principal_id != row.get("conversation_authorization_owner_id"):
                        raise DomainError("RUN_SCOPE_CONFLICT", 403)
                if binding is None and assistant_run(row):
                    raise DomainError("IDENTITY_MISMATCH", 403)
                if self.protected_run_check is not None:
                    prepared = await self.protected_run_check(row, binding)
                    if prepared is not None:
                        row = prepared
                if binding is not None:
                    async with self.repository.engine.connect() as connection:
                        if not await run_allowed(connection, binding, row):
                            raise DomainError("IAM_DENY", 403)
            except DomainError as exc:
                authorization_denied = True
                try:
                    await self.repository.authorization_ledger.record(
                        principal_id=row.get("authorization_owner_id"),
                        tenant_id=row["tenant_id"],
                        business_id=row.get("business_id"),
                        workspace_id=row.get("workspace_id"),
                        resource="runtime:run",
                        action="RESTORE",
                        correlation_id=row["id"],
                        reason_code=exc.code,
                    )
                except DomainError as ledger_error:
                    raise RuntimeFault(ledger_error.code) from None
                raise RuntimeFault(exc.code) from None
            # Fixed once for this claim, from structure rather than settings.
            protected = row.get("_knowledge_runtime") is not None
            orchestrated = orchestrated and not protected
            # Only a snapshot barrier needs a published agent. A standalone
            # orchestrator can serve legacy rows and still owns usage, lease
            # loss and cancellation. Never route a persistent run as legacy.
            config = row.get("config")
            has_snapshot = isinstance(config, Mapping) and config.get("agent") is not None
            if not has_snapshot and getattr(self.orchestrator, "phase3_enabled", False):
                orchestrated = False
            expected_fingerprint = self.fingerprint
            if row["config"].get("assistant_profile"):
                expected_fingerprint = assistant_profile_fingerprint(expected_fingerprint)
            if "query_skill_version" in row["config"]:
                expected_fingerprint = skill_query_fingerprint(expected_fingerprint)
            if row["config"]["fingerprint"] != expected_fingerprint:
                raise RuntimeFault("configuration_changed")
            enforce_execution_rollout(row, fault=RuntimeFault)
            # The protected harness owns its own model loop, so an engine
            # session (a persistent Codex conversation) has no owner there.
            if row.get("session_mode") == "persistent" and (
                not has_snapshot or protected or not orchestrated or lease_epoch is None
            ):
                raise RuntimeFault("persistent_session_execution_unavailable")
            if has_snapshot and not protected and self.orchestrator is None:
                raise RuntimeFault("execution_error")
            if orchestrated:
                engine_session = None
                if row.get("session_mode") == "persistent":
                    if lease_epoch is None:
                        raise RuntimeFault("persistent_session_execution_unavailable")
                    try:
                        engine_session = await self.repository.prepare_engine_session(
                            row["id"], self.owner, lease_epoch
                        )
                    except DomainError as exc:
                        raise RuntimeFault(exc.code) from None
                    row = {
                        **row,
                        "engine_session_storage_key": engine_session.storage_key,
                        "engine_session_id": (
                            str(engine_session.native_session_id)
                            if engine_session.native_session_id is not None
                            else None
                        ),
                    }
                context = build_execution_context(
                    row,
                    history=row["history"],
                    summary_message=self._summary_message(row),
                    customer_memory=await self._customer_memory(row),
                    trace_id=row.get("trace_id"),
                    timeout_seconds=effective(self.settings).run_timeout_seconds,
                    owner=self.owner,
                    lease_epoch=lease_epoch,
                    scope=scope,
                )
                execution = asyncio.create_task(self.orchestrator.execute(context, event_sink))
                watcher = asyncio.create_task(monitor(execution))
                outcome = await execution
                # Unknown/absent usage stays unknown: omit the keyword instead
                # of writing an empty ledger entry, and keep the legacy call
                # shape byte-identical when the Adapter reported no usage.
                usage_kwargs = {"usage": outcome.usage} if outcome.usage else {}
                if outcome.status == "completed":
                    session_kwargs = (
                        {
                            "native_session_id": outcome.native_session_id,
                            "native_session_storage_key": outcome.native_session_storage_key,
                            "previous_session_storage_key": engine_session.storage_key,
                        }
                        if engine_session is not None
                        else {}
                    )
                    await self.repository.finish(
                        row["id"],
                        self.owner,
                        "completed",
                        output=outcome.output,
                        history=outcome.history,
                        completion=self._memory_context(row, outcome.dropped),
                        **epoch_kwargs,
                        **usage_kwargs,
                        **session_kwargs,
                    )
                else:
                    await self.repository.finish(
                        row["id"],
                        self.owner,
                        outcome.status,
                        error=outcome.legacy_error_code,
                        **epoch_kwargs,
                        **usage_kwargs,
                    )
                self._log_orchestrator_terminal(row, outcome.status, started_at)
            else:
                # Protected knowledge Run, or a legacy row with no published
                # Agent snapshot: both carry their own model loop, so the
                # Runtime engine loop is the only place they can run.
                runtime = (
                    await self.runtime.for_run(row, emit)
                    if hasattr(self.runtime, "for_run")
                    else self.runtime
                )
                execution = asyncio.create_task(
                    runtime.run(
                        row["input"],
                        row["history"],
                        emit,
                        summary_message=self._summary_message(row),
                        customer_memory=await self._customer_memory(row),
                    )
                )
                watcher = asyncio.create_task(monitor(execution))
                output, history, dropped = await execution
                await self.repository.finish(
                    row["id"],
                    self.owner,
                    "completed",
                    output=output,
                    history=history,
                    completion=self._memory_context(row, dropped),
                    **epoch_kwargs,
                )
        except asyncio.CancelledError:
            if execution:
                execution.cancel()
            cleanup_confirmed = True
            if self.cleanup_confirmation is not None:
                try:
                    cleanup_confirmed = bool(await self.cleanup_confirmation(row))
                except Exception:  # noqa: BLE001 - unconfirmed cleanup fails closed.
                    cleanup_confirmed = False
            status = "cancelled" if (not monitor_failure and cleanup_confirmed) else "failed"
            error = (
                "worker_lost"
                if monitor_failure
                else None
                if status == "cancelled"
                else "cancellation_unconfirmed"
            )
            if orchestrated:
                self._log_orchestrator_terminal(row, status, started_at)
            # ``finish`` defaults to a confirmed cleanup; only an unconfirmed
            # result needs to be passed so the existing call shape (and its
            # Phase 2/3 compatibility evidence) stays unchanged.
            await self.repository.finish(
                row["id"],
                self.owner,
                status,
                error=error,
                **({} if cleanup_confirmed else {"cleanup_confirmed": False}),
                **epoch_kwargs,
            )
        except RuntimeFault as exc:
            if orchestrated:
                self._log_orchestrator_terminal(row, "failed", started_at)
            await self.repository.finish(
                row["id"],
                self.owner,
                "failed",
                error=exc.code,
                **({"authorization_denied": True} if authorization_denied else {}),
                **epoch_kwargs,
            )
        except TimeoutError:
            cleanup_confirmed = True
            if self.cleanup_confirmation is not None:
                try:
                    cleanup_confirmed = bool(await self.cleanup_confirmation(row))
                except Exception:  # noqa: BLE001 - unconfirmed cleanup fails closed.
                    cleanup_confirmed = False
            if orchestrated:
                self._log_orchestrator_terminal(row, "failed", started_at)
            await self.repository.finish(
                row["id"],
                self.owner,
                "failed",
                error="run_timeout" if cleanup_confirmed else "cleanup_failed",
                **({} if cleanup_confirmed else {"cleanup_confirmed": False}),
                **epoch_kwargs,
            )
        except Exception:  # noqa: BLE001 - isolate failures at the worker boundary
            # Provider errors may contain credentials or customer data; never expose raw messages.
            if orchestrated:
                self._log_orchestrator_terminal(row, "failed", started_at)
            else:
                logger.error("Run %s failed", row["id"])
            await self.repository.finish(
                row["id"],
                self.owner,
                "failed",
                error="execution_error",
                **epoch_kwargs,
            )
        finally:
            if watcher:
                watcher.cancel()
                await asyncio.gather(watcher, return_exceptions=True)
            if execution:
                await asyncio.gather(execution, return_exceptions=True)
            if settings_token is not None:
                reset_snapshot(settings_token)
            branches.reset(branches_token)
            steps.recorder.reset(step_token)
            reset_scope(scope_token)

    async def _customer_memory(self, row):
        if self.memory is None or row.get("_skip_memory"):
            return None
        return await self.memory.customer_memory(row, effective(self.settings))

    def _summary_message(self, row):
        if self.memory is None or row.get("_skip_memory"):
            return None
        return self.memory.render_summary(row.get("summary"))

    def _memory_context(self, row, dropped):
        if self.memory is None or row.get("_skip_memory"):
            return None
        return self.memory.memory_context(row, dropped, effective(self.settings))

    def _done(self, task):
        self.tasks.discard(task)
        if not task.cancelled() and task.exception():
            logger.error("Worker could not persist final state; lease reaper will recover it")

    async def _reap_expired(self, tenant: str, cleanup) -> None:
        """Confirmed recovery for the live reaper (R-19).

        Uses RecoveryCoordinator so unconfirmed cancellation never reports
        cancelled, instead of the legacy terminal-cancel/fail reaper.
        """
        if self._recovery_coordinator is None:
            from agent_platform.core_platform.agent_execution.reliability.recovery import (
                RecoveryCoordinator,
            )

            self._recovery_coordinator = RecoveryCoordinator(self.repository, cleanup)
        else:
            self._recovery_coordinator._cleanup = cleanup
        await self._recovery_coordinator.recover_expired(tenant)

    async def serve(self):
        # A submitted run is claimed as soon as it is queued rather than at the next
        # poll, which removes most of the queue wait a customer sits through. The
        # timeout stays as the safety net for a missed notification.
        wake = asyncio.Event()

        def notified(_payload):
            wake.set()

        if self.listener is not None:
            await self.listener.on(QUEUE_CHANNEL, notified)
        try:
            while not self.stopping.is_set():
                # Cleared before claiming so a run queued while we are claiming still
                # wakes the wait below.
                wake.clear()
                try:
                    if self.cleanup_confirmation is not None:
                        await self._reap_expired(self.settings.tenant_id, self.cleanup_confirmation)
                    else:
                        await self.repository.reap(self.settings.tenant_id)
                    while len(self.tasks) < self.settings.worker_concurrency:
                        row = await self.repository.claim(
                            self.owner, self.settings.lease_seconds, self.settings.tenant_id
                        )
                        if row is None:
                            break
                        task = asyncio.create_task(self._execute(row))
                        self.tasks.add(task)
                        task.add_done_callback(self._done)
                except Exception:  # noqa: BLE001 - isolate failures at the worker boundary
                    logger.error("Runtime database unavailable; retrying dispatcher")
                # Wake on a queue notification, on stop, or after the safety-net
                # timeout. Cancelling an Event waiter is safe: the set flag persists.
                pending = {
                    asyncio.ensure_future(wake.wait()),
                    asyncio.ensure_future(self.stopping.wait()),
                }
                _done, waiting = await asyncio.wait(
                    pending, timeout=0.5, return_when=asyncio.FIRST_COMPLETED
                )
                for task in waiting:
                    task.cancel()
                await asyncio.gather(*waiting, return_exceptions=True)
        finally:
            if self.listener is not None:
                await self.listener.off(QUEUE_CHANNEL, notified)
            tasks = list(self.tasks)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    def stop(self):
        self.stopping.set()
