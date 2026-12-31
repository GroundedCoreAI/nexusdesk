import asyncio
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from agent_platform.core_platform.agent_execution.contracts.snapshots import (
    SNAPSHOT_COLUMNS,
    ExecutionSnapshotError,
    deserialize_execution_snapshots,
)
from agent_platform.core_platform.agent_execution.events.envelope import (
    AgentEventWrite,
    EventWriteResult,
)
from agent_platform.core_platform.agent_execution.events.usage import (
    TERMINAL_USAGE_EVENT_ID,
    TERMINAL_USAGE_SOURCE,
    normalize_usage,
)
from agent_platform.core_platform.agent_execution.reliability.ownership import (
    ExecutionOwnership,
    FencingDenial,
    FencingDenialRecorder,
    OwnershipDenied,
)
from agent_platform.core_platform.agent_execution.reliability.retry import (
    RetryInput,
    classify_retry,
)
from agent_platform.core_platform.agent_runtime import execution_steps as steps
from agent_platform.core_platform.agent_runtime.hooks import RuntimePersistenceHooks
from agent_platform.core_platform.agent_runtime.lineage import RunOrigin, build_lineage
from agent_platform.core_platform.agent_runtime.notify import QUEUE_CHANNEL, channel
from agent_platform.core_platform.agent_runtime.schemas import (
    TERMINAL,
    BusyError,
    CapacityError,
    ExecutionSnapshotPayloads,
    SnapshotWriteOutcome,
    SnapshotWriteResult,
)
from agent_platform.core_platform.authorization.assistant import run_allowed
from agent_platform.core_platform.authorization.bindings import (
    RunBinding,
    RunIdentity,
    assistant_version,
    check_owner,
    restore_binding,
)
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    one,
    transaction,
)
from agent_platform.core_platform.platform_services.platform_settings.managed import (
    tenant_overrides,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    resolve_scope,
    scope_predicate,
)
from agent_platform.extension_contracts import BusinessScope


def _now_utc():
    from datetime import UTC, datetime

    return datetime.now(UTC)


def _denial_reason(
    current: Mapping[str, object] | None,
    owner,
    lease_epoch: int | None,
    *,
    terminal: bool = False,
) -> str | None:
    """Classify one stale write strictly from the locked row, never payload."""
    if current is None:
        return "run_missing"
    if terminal or current.get("status") in TERMINAL:
        return "run_terminal"
    if lease_epoch is not None and current.get("lease_epoch") != lease_epoch:
        return "stale_epoch"
    if current.get("owner") != owner:
        return "owner_mismatch"
    if current.get("lease_valid") is False:
        return "lease_lost"
    return None


@dataclass(frozen=True, slots=True)
class EngineSessionBinding:
    storage_key: UUID
    native_session_id: UUID | None


class RunRepository:
    def __init__(
        self,
        engine,
        hooks: RuntimePersistenceHooks,
        *,
        prepare_config: Callable[[dict, str], dict] | None = None,
    ):
        self.prepare_config = prepare_config
        # Required, not defaulted: Core cannot persist a conversation or dispatch
        # memory work by itself, so the composition root must supply an adapter.
        self.engine = engine
        self.hooks = hooks
        self.authorization_ledger = DecisionLedger(engine, "enforce")
        # A separate post-rollback transaction (08 R-14): audit failure never
        # turns a denied write into an allowed one.
        self.denials = FencingDenialRecorder(engine)

    async def _audit_denial(
        self,
        run_id,
        operation: str,
        current: Mapping[str, object] | None,
        owner,
        lease_epoch: int | None,
        *,
        terminal: bool = False,
    ) -> None:
        reason = _denial_reason(current, owner, lease_epoch, terminal=terminal)
        if reason is None:
            return
        await self.denials.record(
            FencingDenial(
                run_id=run_id,
                operation=operation,  # type: ignore[arg-type]
                reason=reason,  # type: ignore[arg-type]
                stale_owner=owner if isinstance(owner, UUID) else None,
                stale_lease_epoch=lease_epoch,
                current_owner=current.get("owner") if current is not None else None,
                current_lease_epoch=(current.get("lease_epoch") if current is not None else None),
            )
        )

    async def _event(self, conn, run_id, kind, data):
        seq = await conn.scalar(
            text("""UPDATE runtime_runs SET event_seq=event_seq+1
            WHERE id=:id RETURNING event_seq"""),
            {"id": run_id},
        )
        await conn.execute(
            text("""INSERT INTO runtime_events(run_id,seq,type,data)
            VALUES (:id,:seq,:type,CAST(:data AS jsonb))"""),
            {"id": run_id, "seq": seq, "type": kind, "data": json.dumps(data)},
        )
        await steps.event_pointer(conn, run_id, seq, kind, data)
        # Wake the live console. pg_notify fires on commit, so a rolled-back
        # transaction never produces a phantom notification.
        await conn.execute(
            text("SELECT pg_notify(:ch, :payload)"),
            {
                "ch": channel(run_id),
                "payload": json.dumps({"k": "durable", "seq": seq, "type": kind}),
            },
        )
        if kind == "run.queued":
            # Wake an idle worker so the run does not wait for its next poll. Same
            # transaction, so it fires exactly when the run becomes claimable.
            await conn.execute(text("SELECT pg_notify(:ch, '')"), {"ch": QUEUE_CHANNEL})

    async def record_submission_denial(
        self,
        scope: BusinessScope,
        principal_id: str | None,
        reason_code: str,
        correlation_id: UUID | None = None,
    ) -> None:
        if reason_code in {
            "IDENTITY_MISMATCH",
            "OWNER_UNRESOLVED",
            "CONVERSATION_OWNER_MISMATCH",
            "RUN_SCOPE_MISSING",
        }:
            await self.authorization_ledger.record(
                principal_id=principal_id,
                tenant_id=scope.tenant_id,
                business_id=scope.business_id,
                workspace_id=scope.workspace_id,
                resource="runtime:conversation",
                action="SUBMIT",
                correlation_id=correlation_id or uuid4(),
                reason_code=reason_code,
            )

    async def submit(
        self,
        tenant,
        request,
        config,
        capacity,
        tenant_capacity,
        queue_timeout,
        connection=None,
        scope: BusinessScope | None = None,
        *,
        identity: RunIdentity | None = None,
        origin: RunOrigin | None = None,
    ):
        resolved_scope = persisted_scope(tenant, scope)
        correlation_id = uuid4()
        try:
            if identity and (
                identity.tenant_id != resolved_scope.tenant_id
                or identity.business_id != resolved_scope.business_id
                or identity.workspace_id != resolved_scope.workspace_id
            ):
                raise DomainError("IDENTITY_MISMATCH", 403)
            async with transaction(self.engine, connection) as conn:
                # Serialize only short admission transactions, across API replicas.
                await conn.execute(text("SELECT pg_advisory_xact_lock(71432019)"))
                agent = config.get("agent")
                if isinstance(agent, dict) and "work_enabled" in agent:
                    enabled = await conn.scalar(
                        text("SELECT work_enabled FROM agents WHERE tenant_id=:tenant AND id=:id"),
                        {"tenant": tenant, "id": UUID(str(agent["id"]))},
                    )
                    if enabled is not True:
                        raise DomainError("agent_work_disabled", 409)
                # Legacy unbound submissions also run against historical schemas
                # during migration checks. Persist binding columns only for a
                # trusted identity, in the same transaction as the queued run.
                cid = await conn.scalar(
                    text("""INSERT INTO runtime_conversations
                    (id,tenant_id,business_id,workspace_id,external_id)
                    VALUES (:id,:tenant,:business,:workspace,:external)
                    ON CONFLICT(tenant_id,business_id,workspace_id,external_id)
                    DO NOTHING RETURNING id"""),
                    {
                        "id": uuid4(),
                        "tenant": tenant,
                        "business": resolved_scope.business_id,
                        "workspace": resolved_scope.workspace_id,
                        "external": request.conversation_id,
                    },
                )
                if cid is not None and identity:
                    await conn.execute(
                        text(
                            "UPDATE runtime_conversations SET authorization_owner_id=:owner WHERE id=:id"
                        ),
                        {"id": cid, "owner": identity.principal_id},
                    )
                if cid is None:
                    cid = await conn.scalar(
                        text(
                            """SELECT id FROM runtime_conversations
                            WHERE tenant_id=:tenant AND business_id=:business
                              AND workspace_id=:workspace AND external_id=:external"""
                        ),
                        {
                            "tenant": tenant,
                            "business": resolved_scope.business_id,
                            "workspace": resolved_scope.workspace_id,
                            "external": request.conversation_id,
                        },
                    )
                conversation = (
                    (
                        await conn.execute(
                            text("""SELECT mode,to_jsonb(c)->>'channel' AS channel,to_jsonb(c)->>'authorization_owner_id' AS authorization_owner_id,
                        to_jsonb(c)->>'session_mode' AS session_mode,
                        to_jsonb(c)->'session_execution_config' AS session_execution_config
                        FROM runtime_conversations c WHERE id=:id FOR UPDATE"""),
                            {"id": cid},
                        )
                    )
                    .mappings()
                    .one()
                )
                check_owner(identity, conversation["authorization_owner_id"])
                if conversation["session_mode"] == "persistent":
                    pinned = conversation["session_execution_config"]
                    agent_config = agent.get("config", {}) if isinstance(agent, dict) else {}
                    codex = agent_config.get("codex") or {}
                    if (
                        not isinstance(agent, dict)
                        or pinned
                        != {
                            "agent_version": agent.get("version"),
                            "engine": agent_config.get("engine"),
                            "model_profile_id": codex.get("model_profile_id"),
                            "model_profile_version": codex.get("model_profile_version"),
                        }
                        or codex.get("session_mode") != "persistent"
                    ):
                        raise DomainError("persistent_session_configuration_changed", 409)
                    active = await conn.scalar(
                        text("""SELECT EXISTS (SELECT 1 FROM runtime_runs
                        WHERE conversation_id=:cid AND status IN ('queued','running'))"""),
                        {"cid": cid},
                    )
                    if active:
                        raise DomainError("persistent_session_busy", 409)
                if conversation["mode"] != "bot":
                    raise DomainError("conversation_not_in_bot_mode", 409)
                counts = (
                    (
                        await conn.execute(
                            text("""SELECT count(*) AS total,
                    count(*) FILTER (WHERE tenant_id=:tenant) AS tenant_count
                    FROM runtime_runs WHERE status IN ('queued','running') AND coalesce(config->>'delegation_phase','') NOT IN ('waiting','summarizing')"""),
                            {"tenant": tenant},
                        )
                    )
                    .mappings()
                    .one()
                )
                if counts["total"] >= capacity or counts["tenant_count"] >= tenant_capacity:
                    raise CapacityError()
                run_id = correlation_id
                lineage = await build_lineage(
                    conn, run_id, conversation.get("channel"), identity, origin
                )
                if self.prepare_config:
                    config = self.prepare_config(config, lineage["entry_point"])
                observed_revision = None
                if identity:
                    observed_revision = (
                        await conn.scalar(
                            text(
                                "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:tenant"
                            ),
                            {"tenant": tenant},
                        )
                        or 0
                    )
                binding = (
                    RunBinding(
                        **identity.model_dump(),
                        assistant_version=assistant_version(config),
                        conversation_id=cid,
                        run_id=run_id,
                        authorization_revision=observed_revision,
                        authorized_at=datetime.now(UTC),
                    ).model_dump_json()
                    if identity
                    else None
                )
                row = (
                    (
                        await conn.execute(
                            text("""INSERT INTO runtime_runs
                    (id,conversation_id,tenant_id,business_id,workspace_id,input,config,status,queue_expires_at)
                    VALUES (:id,:cid,:tenant,:business,:workspace,:input,
                    CAST(:config AS jsonb),'queued',
                    now() + :seconds * interval '1 second') RETURNING *"""),
                            {
                                "id": run_id,
                                "cid": cid,
                                "tenant": tenant,
                                "business": resolved_scope.business_id,
                                "workspace": resolved_scope.workspace_id,
                                "input": request.message,
                                "config": json.dumps({**config, "lineage": lineage}),
                                "seconds": (
                                    await tenant_overrides(conn, tenant, "conversation")
                                ).get("queue_timeout_seconds", queue_timeout),
                            },
                        )
                    )
                    .mappings()
                    .one()
                )
                if identity:
                    row = (
                        (
                            await conn.execute(
                                text("""UPDATE runtime_runs
                            SET authorization_owner_id=:owner, authorization_binding=CAST(:binding AS jsonb)
                            WHERE id=:id RETURNING *"""),
                                {"id": run_id, "owner": identity.principal_id, "binding": binding},
                            )
                        )
                        .mappings()
                        .one()
                    )
                await self.hooks.add_message(conn, cid, "user", request.message, run_id)
                await self._event(conn, run_id, "run.queued", {})
                return dict(row)
        except DomainError as exc:
            # An admission caller that supplied a connection records after its
            # transaction has unwound, including with a one-connection pool.
            if connection is None:
                await self.record_submission_denial(
                    resolved_scope,
                    identity.principal_id if identity else None,
                    exc.code,
                    correlation_id,
                )
            raise
        except IntegrityError as exc:
            if "runtime_one_active_conversation" in str(exc.orig):
                raise BusyError() from exc
            raise

    async def get(self, run_id: UUID, tenant: str, scope: BusinessScope | None = None):
        resolved_scope = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved_scope)
        async with self.engine.connect() as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """SELECT *, lease_until>now() AS lease_valid FROM runtime_runs
                            WHERE id=:id AND tenant_id=:tenant AND """
                            + scope_sql
                        ),
                        {
                            "id": run_id,
                            "tenant": tenant,
                            **scope_params,
                        },
                    )
                )
                .mappings()
                .first()
            )
            return dict(row) if row else None

    async def events(self, run_id, tenant, after=0, scope: BusinessScope | None = None):
        resolved_scope = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved_scope, "r")
        async with self.engine.connect() as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT e.* FROM runtime_events e
                JOIN runtime_runs r ON r.id=e.run_id
                WHERE e.run_id=:id AND r.tenant_id=:tenant AND """
                            + scope_sql
                            + """ AND e.seq>:after
                ORDER BY e.seq LIMIT 200"""
                        ),
                        {
                            "id": run_id,
                            "tenant": tenant,
                            **scope_params,
                            "after": after,
                        },
                    )
                )
                .mappings()
                .all()
            )
            return [dict(row) for row in rows]

    async def claim(self, owner, lease_seconds, tenant):
        async with self.engine.begin() as conn:
            row = (
                (
                    await conn.execute(
                        text("""SELECT *, lease_until>now() AS lease_valid FROM runtime_runs
                WHERE status='queued' AND tenant_id=:tenant AND queue_expires_at>now()
                ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1"""),
                        {"tenant": tenant},
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                return None
            row = (
                (
                    await conn.execute(
                        text("""UPDATE runtime_runs SET status='running',
                owner=:owner, started_at=now(), lease_epoch=lease_epoch+1,
                lease_until=now()+:lease * interval '1 second' WHERE id=:id RETURNING *"""),
                        {"id": row["id"], "owner": owner, "lease": lease_seconds},
                    )
                )
                .mappings()
                .one()
            )
            history = (
                (
                    await conn.execute(
                        text(
                            """SELECT history,summary,customer_id,
                            to_jsonb(c)->>'authorization_owner_id' AS authorization_owner_id,
                            to_jsonb(c)->>'session_mode' AS session_mode
                            FROM runtime_conversations c WHERE id=:id"""
                        ),
                        {"id": row["conversation_id"]},
                    )
                )
                .mappings()
                .one()
            )
            await self._event(conn, row["id"], "run.started", {})
            # The rolling summary and the customer link ride along with the
            # claimed run so the engine can inject both without a round-trip.
            return {
                **dict(row),
                "history": history["history"],
                "summary": history["summary"],
                "customer_id": history["customer_id"],
                "conversation_authorization_owner_id": history["authorization_owner_id"],
                "session_mode": history["session_mode"] or "ephemeral",
            }

    async def prepare_engine_session(
        self, run_id: UUID, owner: UUID, lease_epoch: int
    ) -> EngineSessionBinding:
        """Reserve a first session or read the verified binding for a claimed Run."""
        async with self.engine.begin() as conn:
            conversation = await one(
                conn,
                """SELECT c.id,c.authorization_owner_id,c.session_execution_config#>>'{engine,protocol_id}' AS protocol
                FROM runtime_runs r JOIN runtime_conversations c
                  ON c.id=r.conversation_id AND c.tenant_id=r.tenant_id
                  AND c.business_id=r.business_id AND c.workspace_id=r.workspace_id
                WHERE r.id=:id AND c.session_mode='persistent'
                FOR UPDATE OF c""",
                id=run_id,
            )
            if conversation is None or conversation["authorization_owner_id"] is None:
                raise DomainError("persistent_session_not_found", 404)
            run = await one(
                conn,
                """SELECT owner,lease_epoch,status,authorization_owner_id,cancel_requested,
                       lease_until>now() AS lease_valid
                FROM runtime_runs WHERE id=:id FOR UPDATE""",
                id=run_id,
            )
            if (
                run is None
                or run["status"] != "running"
                or not run["lease_valid"]
                or run["cancel_requested"]
                or _denial_reason(run, owner, lease_epoch)
                or run["authorization_owner_id"] != conversation["authorization_owner_id"]
            ):
                raise DomainError("persistent_session_claim_invalid", 409)
            binding = await one(
                conn,
                """SELECT storage_key,engine_session_id,status,updated_at<now()-interval '24 hours' AS expired FROM runtime_engine_sessions
                WHERE conversation_id=:id AND status<>'closed'""",
                id=conversation["id"],
            )
            if binding is not None:
                if conversation["protocol"] == "app_server" and binding["expired"]:
                    raise DomainError("persistent_session_expired", 409)
                if binding["status"] != "ready":
                    raise DomainError("persistent_session_recovery_required", 409)
                return EngineSessionBinding(
                    binding["storage_key"], UUID(binding["engine_session_id"])
                )
            storage_key = uuid4()
            await conn.execute(
                text("""INSERT INTO runtime_engine_sessions (id,conversation_id,storage_key,status)
                VALUES (:id,:cid,:key,'starting')"""),
                {"id": uuid4(), "cid": conversation["id"], "key": storage_key},
            )
            return EngineSessionBinding(storage_key, None)

    async def takeover(self, owner, lease_seconds, tenant):
        """Take over one expired running row with a strictly larger epoch.

        T-09 owns the full recovery decision; this primitive only fences the old
        claim before a new owner may write. The row lock plus the atomic
        ``lease_epoch+1`` make the takeover monotonic across concurrent passes.
        """
        async with self.engine.begin() as conn:
            row = (
                (
                    await conn.execute(
                        text("""SELECT id FROM runtime_runs
                        WHERE tenant_id=:tenant AND status='running'
                        AND (lease_until IS NULL OR lease_until<=now())
                        ORDER BY lease_until ASC NULLS FIRST
                        FOR UPDATE SKIP LOCKED LIMIT 1"""),
                        {"tenant": tenant},
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                return None
            taken = (
                (
                    await conn.execute(
                        text("""UPDATE runtime_runs SET owner=:owner,
                        lease_epoch=lease_epoch+1,
                        lease_until=now()+:lease * interval '1 second'
                        WHERE id=:id RETURNING *"""),
                        {"id": row["id"], "owner": owner, "lease": lease_seconds},
                    )
                )
                .mappings()
                .one()
            )
            return dict(taken)

    async def write_execution_snapshots(
        self,
        run_id: UUID,
        owner: UUID,
        payloads: ExecutionSnapshotPayloads,
        *,
        lease_epoch: int | None = None,
    ) -> SnapshotWriteResult:
        """Write-once barrier for the five Phase 3 startup snapshots (03 §5.3).

        Entry validation first (the payloads are the caller's handiwork, so
        nothing is trusted): every column must be a JSON object string, and the
        startup identity inside the DTO *and* inside each payload must be this
        row's ``run_id`` (R-9: the identity lives in the snapshot, so a foreign
        ``execution_id`` could otherwise be parked in an empty row and read back
        as this run's authorization). A malformed payload raises
        :class:`ExecutionSnapshotError`; an identity that is not this run's is
        reported as ``audit_conflict`` without touching the database.

        The write itself stays one conditional UPDATE in one transaction: the
        row must be a live, running, lease-held claim by this owner and either
        (a) all five snapshot columns are still NULL — the write then lands
        atomically, so a statement or commit failure can never leave a partial
        row — or (b) the row already carries this startup ``execution_id`` and
        the same five payloads, so a retry of the same startup validates and
        reuses without rewriting. Comparison (b) is PostgreSQL ``jsonb`` value
        equality: the stored documents have to carry the same semantics, not the
        same bytes, because ``jsonb`` re-encodes key order and whitespace. The
        SQL enforces the identity invariant from both sides: every incoming
        payload body — ``:config``, ``:declared``, ``:available``,
        ``:effective``, ``:policy`` — is bound to the ``id`` of the row being
        updated, while the stored branch accepts only a row whose
        ``execution_config_snapshot`` already names this startup. The payload
        side is the independent anchor: ``:execution_id`` is itself taken from
        the caller's payloads, so binding to it would prove nothing. With all
        five bodies bound, even a caller that skipped the entry guard cannot
        land a column naming another run, and cannot point a row at another
        run.

        The result is a :class:`SnapshotWriteResult` (D-3), because a plain
        boolean collapsed four different conditions into one word. Mapping for
        the orchestration caller: ``audit_conflict`` -> fail closed with
        ``Adapter.start`` at zero; ``not_claimed`` / ``lease_lost`` -> the
        existing lost-lease / cancellation path, never a configuration error.
        When the UPDATE matches no row a second, read-only statement classifies
        why in the same transaction; that classification only picks the label,
        it never decides whether the write happens. Historical rows keep NULL
        snapshots; reads never backfill.
        """

        bodies = self._validated_snapshot_bodies(payloads)
        if payloads.execution_id != run_id or any(
            body.get("execution_id") != str(run_id) for body in bodies.values()
        ):
            # R-9: the identity inside the snapshot *is* this row's startup
            # identity, so a foreign one is an audit conflict, never a write.
            # This runs before the cleaning gate on purpose: whose row this is
            # stays a controlled outcome (D-3's distinguishable ``audit_conflict``)
            # and must not be re-reported as a payload-shape error.
            return SnapshotWriteResult("audit_conflict")
        # R-51: nothing below this line may reach SQL without the strict gate.
        self._clean_snapshot_payloads(payloads)
        async with self.engine.begin() as conn:
            row = (
                (
                    await conn.execute(
                        text("""WITH target AS (
                SELECT execution_config_snapshot IS NULL
                AND declared_capabilities_snapshot IS NULL
                AND available_capabilities_snapshot IS NULL
                AND effective_capabilities_snapshot IS NULL
                AND execution_policy_snapshot IS NULL AS was_absent
                FROM runtime_runs WHERE id=:id),
                applied AS (
                UPDATE runtime_runs SET execution_config_snapshot=CAST(:config AS jsonb),
                declared_capabilities_snapshot=CAST(:declared AS jsonb),
                available_capabilities_snapshot=CAST(:available AS jsonb),
                effective_capabilities_snapshot=CAST(:effective AS jsonb),
                execution_policy_snapshot=CAST(:policy AS jsonb)
                WHERE id=:id AND owner=:owner AND status='running' AND lease_until>now()
                AND (CAST(:lease_epoch AS BIGINT) IS NULL OR lease_epoch=CAST(:lease_epoch AS BIGINT))
                AND CAST(:config AS jsonb)->>'execution_id'=CAST(id AS TEXT)
                AND CAST(:declared AS jsonb)->>'execution_id'=CAST(id AS TEXT)
                AND CAST(:available AS jsonb)->>'execution_id'=CAST(id AS TEXT)
                AND CAST(:effective AS jsonb)->>'execution_id'=CAST(id AS TEXT)
                AND CAST(:policy AS jsonb)->>'execution_id'=CAST(id AS TEXT)
                AND (execution_config_snapshot IS NULL
                     OR execution_config_snapshot->>'execution_id'=:execution_id)
                AND ((execution_config_snapshot IS NULL
                      AND declared_capabilities_snapshot IS NULL
                      AND available_capabilities_snapshot IS NULL
                      AND effective_capabilities_snapshot IS NULL
                      AND execution_policy_snapshot IS NULL)
                  OR (execution_config_snapshot->>'execution_id'=:execution_id
                      AND execution_config_snapshot=CAST(:config AS jsonb)
                      AND declared_capabilities_snapshot=CAST(:declared AS jsonb)
                      AND available_capabilities_snapshot=CAST(:available AS jsonb)
                      AND effective_capabilities_snapshot=CAST(:effective AS jsonb)
                      AND execution_policy_snapshot=CAST(:policy AS jsonb)))
                RETURNING id)
                SELECT EXISTS(SELECT 1 FROM applied) AS applied,
                (SELECT was_absent FROM target) AS was_absent"""),
                        {
                            "id": run_id,
                            "owner": owner,
                            "lease_epoch": lease_epoch,
                            "execution_id": str(payloads.execution_id),
                            "config": payloads.execution_config_snapshot,
                            "declared": payloads.declared_capabilities_snapshot,
                            "available": payloads.available_capabilities_snapshot,
                            "effective": payloads.effective_capabilities_snapshot,
                            "policy": payloads.execution_policy_snapshot,
                        },
                    )
                )
                .mappings()
                .one()
            )
            classified = None
            if row["applied"]:
                # ``was_absent`` is the state this statement itself saw before
                # writing, so it cannot be shifted by our own UPDATE. A
                # concurrent writer that committed in between can still make
                # both sides report ``written``; the label is diagnostic only
                # and the stored row is identical either way.
                result = SnapshotWriteResult("written" if row["was_absent"] else "reused")
            else:
                classified = (
                    (
                        await conn.execute(
                            text("""SELECT status, owner, lease_epoch, lease_until>now() AS lease_valid
                    FROM runtime_runs WHERE id=:id"""),
                            {"id": run_id},
                        )
                    )
                    .mappings()
                    .first()
                )
                result = SnapshotWriteResult(
                    self._snapshot_write_diagnosis(classified, owner, lease_epoch)
                )
        if result.outcome in ("lease_lost", "not_claimed") and lease_epoch is not None:
            await self._audit_denial(run_id, "snapshot", classified, owner, lease_epoch)
        return result

    @staticmethod
    def _clean_snapshot_payloads(payloads: ExecutionSnapshotPayloads) -> None:
        """The R-51 cleaning gate: strict re-validation, before any SQL.

        Shape checking alone cannot see the two classes 04 P3-IT-08 requires
        refused on their own - a *missing* entry and a *duplicated* one - because
        ``assert_snapshot_payload_clean`` only walks keys and value shapes. Re-
        running the public deserializer per column adds exactly that coverage:
        the denylist and value scans, the strict ``extra="forbid"`` schema with
        full capability coverage, the canonical round-trip (which is what catches
        a de-duplicated or truncated collection) and cross-column identity.

        It stays in Python and in front of ``engine.begin()``, so a refused
        payload performs no statement at all and the row keeps its five NULL
        columns, and it is a domain ``ExecutionSnapshotError`` naming only the
        column, never the rejected content.
        """

        deserialize_execution_snapshots(
            {column: getattr(payloads, column) for column in SNAPSHOT_COLUMNS}
        )

    @staticmethod
    def _validated_snapshot_bodies(payloads: ExecutionSnapshotPayloads) -> dict[str, dict]:
        """Reject non-canonical payload input before it reaches ``CAST(... AS jsonb)``.

        A caller that bypasses ``serialize_execution_snapshots`` would otherwise
        get a database-level ``invalid input syntax for type json`` instead of a
        domain error, and the fail-closed mapping in the orchestrator would never
        see it. Only the column name and a stable code are reported — never the
        offending content.

        This is the shape half of the entry guard; the strict half is
        :meth:`_clean_snapshot_payloads`, which runs after the identity comparison
        so that a foreign startup keeps its own distinguishable outcome.
        """

        bodies: dict[str, dict] = {}
        for column in SNAPSHOT_COLUMNS:
            value = getattr(payloads, column)
            if not isinstance(value, str):
                raise ExecutionSnapshotError("snapshot_payload_type_invalid", (column,)) from None
            try:
                body = json.loads(value)
            except ValueError:
                raise ExecutionSnapshotError("snapshot_field_invalid", (column,)) from None
            if not isinstance(body, dict):
                raise ExecutionSnapshotError("snapshot_field_invalid", (column,)) from None
            bodies[column] = body
        return bodies

    @staticmethod
    def _snapshot_write_diagnosis(
        classified: Mapping[str, object] | None,
        owner: UUID,
        lease_epoch: int | None = None,
    ) -> SnapshotWriteOutcome:
        """Label for a conditional UPDATE that matched no row.

        Read-only and diagnostic only — the write decision was already made by
        the statement's own WHERE. Order matters: an absent or non-running row is
        never a configuration fault, a foreign owner/expired lease is the
        existing lost-lease condition, and only a live owned claim that still
        refused the row means the stored audit disagrees with this startup.
        """

        if classified is None:
            return "not_claimed"
        if classified["status"] != "running":
            return "not_claimed"
        if lease_epoch is not None and classified["lease_epoch"] != lease_epoch:
            return "lease_lost"
        if classified["owner"] != owner or not classified["lease_valid"]:
            return "lease_lost"
        return "audit_conflict"

    async def append(self, run_id, owner, kind, data, *, lease_epoch: int | None = None):
        current = None
        denied = False
        async with self.engine.begin() as conn:
            current = (
                (
                    await conn.execute(
                        text("""SELECT *, lease_until>now() AS lease_valid FROM runtime_runs
                WHERE id=:id FOR UPDATE"""),
                        {"id": run_id},
                    )
                )
                .mappings()
                .first()
            )
            if (
                (
                    current is None
                    or current["status"] != "running"
                    or current["owner"] != owner
                    or (lease_epoch is not None and current["lease_epoch"] != lease_epoch)
                )
                or current["cancel_requested"]
                or not current["lease_valid"]
            ):
                denied = True
            elif kind == "execution.step":
                await steps.write_step(
                    conn,
                    steps.Origin.run(current),
                    data["kind"],
                    data,
                    attempt=max(current["lease_epoch"], 1),
                    index=data["index"],
                )
            else:
                await self._event(conn, run_id, kind, data)
        if denied:
            await self._audit_denial(
                run_id,
                "append",
                current,
                owner,
                lease_epoch,
                terminal=current is not None and current["status"] != "running",
            )
            raise asyncio.CancelledError()

    async def heartbeat(self, run_id, owner, lease_seconds, *, lease_epoch: int | None = None):
        epoch_clause = " AND lease_epoch=:lease_epoch" if lease_epoch is not None else ""
        async with self.engine.begin() as conn:
            cancelled = await conn.scalar(
                text(
                    """UPDATE runtime_runs SET
                lease_until=now()+:lease * interval '1 second'
                WHERE id=:id AND owner=:owner AND status='running' AND lease_until>now()"""
                    + epoch_clause
                    + " RETURNING cancel_requested"
                ),
                {"id": run_id, "owner": owner, "lease": lease_seconds, "lease_epoch": lease_epoch},
            )
        if cancelled is not None:
            return "cancel" if cancelled else "ok"
        async with self.engine.connect() as conn:
            current = (
                (
                    await conn.execute(
                        text("""SELECT *, lease_until>now() AS lease_valid FROM runtime_runs
                        WHERE id=:id"""),
                        {"id": run_id},
                    )
                )
                .mappings()
                .first()
            )
        await self._audit_denial(run_id, "heartbeat", current, owner, lease_epoch)
        return "lost"

    async def finish(
        self,
        run_id,
        owner,
        status,
        output=None,
        error=None,
        history=None,
        completion=None,
        *,
        lease_epoch: int | None = None,
        usage: dict | None = None,
        cleanup_confirmed: bool = True,
        authorization_denied: bool = False,
        native_session_id: UUID | None = None,
        native_session_storage_key: UUID | None = None,
        previous_session_storage_key: UUID | None = None,
        resume_connection=None,
    ):
        denial = None
        row = None
        async with transaction(self.engine, resume_connection) as conn:
            cid = await conn.scalar(
                text("SELECT conversation_id FROM runtime_runs WHERE id=:id"), {"id": run_id}
            )
            # Lock the conversation, but do not read summary/customer_id/source:
            # those are business columns, so the hook adapter loads them itself
            # inside this same transaction.
            session_mode = await conn.scalar(
                text(
                    "SELECT to_jsonb(c)->>'session_mode' FROM runtime_conversations c "
                    "WHERE id=:id FOR UPDATE"
                ),
                {"id": cid},
            )
            row = (
                (
                    await conn.execute(
                        text(
                            "SELECT *, lease_until>now() AS lease_valid FROM runtime_runs WHERE id=:id FOR UPDATE"
                        ),
                        {"id": run_id},
                    )
                )
                .mappings()
                .one()
            )
            if row["status"] in TERMINAL:
                return  # duplicate finish is idempotent; usage is never recounted
            if resume_connection is not None and (
                row["owner"] is not None
                or row["config"].get("delegation_phase") not in {"waiting", "summarizing"}
            ):
                raise DomainError("delegation_inactive", 409)
            denial = _denial_reason(row, owner, lease_epoch)
            if denial is not None:
                row = dict(row)
            else:
                if row["cancel_requested"]:
                    if cleanup_confirmed:
                        status, output, error = "cancelled", None, None
                        cleanup_status = "completed"
                    else:
                        status, output, error = ("failed", None, "cancellation_unconfirmed")
                        cleanup_status = "failed"
                else:
                    cleanup_status = "completed" if cleanup_confirmed else "failed"
                # The submitter may lose access while the model is running.
                # Fence the output, history, business hooks and persistent session
                # in the same transaction as the terminal transition.
                # A revoked gateway grant can also close the relay before
                # completion. Preserve genuine protocol and cleanup failures.
                relay_failure = (
                    status == "failed"
                    and error in {"protocol_error", "engine_unavailable"}
                    and cleanup_confirmed
                    and not row["cancel_requested"]
                )
                if (status == "completed" or relay_failure) and row.get(
                    "authorization_binding"
                ) is not None:
                    try:
                        binding = restore_binding(row)
                        if not await run_allowed(conn, binding, row):
                            raise DomainError("IAM_DENY", 403)
                    except DomainError as exc:
                        status, output, error = "failed", None, exc.code
                        authorization_denied = True
                        await self.authorization_ledger.record(
                            principal_id=row["authorization_owner_id"],
                            tenant_id=row["tenant_id"],
                            business_id=row["business_id"],
                            workspace_id=row["workspace_id"],
                            resource="runtime:run",
                            action="COMPLETE",
                            correlation_id=run_id,
                            reason_code=error,
                            connection=conn,
                        )
                if (
                    status != "completed"
                    and session_mode == "persistent"
                    and resume_connection is None
                ):
                    # A Run that failed or was cancelled before the persistent
                    # session was bound leaves its 'starting' row behind, which
                    # would lock every later Run of the conversation with
                    # persistent_session_recovery_required. Release it so the
                    # next Run can start a fresh session.
                    await conn.execute(
                        text("""UPDATE runtime_engine_sessions
                        SET status='closed',updated_at=now()
                        WHERE conversation_id=:cid AND status='starting'
                          AND engine_session_id IS NULL"""),
                        {"cid": cid},
                    )
                if (
                    status == "completed"
                    and session_mode == "persistent"
                    and resume_connection is None
                ):
                    persisted = await conn.scalar(
                        text("""UPDATE runtime_engine_sessions
                        SET engine_session_id=:session_id,storage_key=:storage_key,
                            status='ready',updated_at=now()
                        WHERE conversation_id=:cid AND storage_key=:previous_key AND (
                            (status='starting' AND engine_session_id IS NULL)
                            OR (status='ready' AND engine_session_id=:session_id)
                        ) AND CAST(:session_id AS text) IS NOT NULL
                          AND CAST(:storage_key AS uuid) IS NOT NULL
                        RETURNING id"""),
                        {
                            "cid": cid,
                            "session_id": str(native_session_id) if native_session_id else None,
                            "storage_key": native_session_storage_key,
                            "previous_key": previous_session_storage_key,
                        },
                    )
                    if persisted is None:
                        await conn.execute(
                            text("""UPDATE runtime_engine_sessions
                            SET status='restore_failed',updated_at=now()
                            WHERE conversation_id=:cid AND storage_key=:previous_key
                              AND status IN ('starting','ready')"""),
                            {"cid": cid, "previous_key": previous_session_storage_key},
                        )
                        status, output, error = "failed", None, "persistent_session_binding_failed"
                if (
                    status == "completed"
                    and row["config"].get("delegations")
                    and resume_connection is None
                ):
                    # The worker has finished its turn. Fence its lease while the
                    # durable coordinator waits, keeping the conversation active.
                    await conn.execute(
                        text("""UPDATE runtime_runs SET owner=NULL,lease_epoch=lease_epoch+1,
                        lease_until=now()+interval '65 minutes',config=config || CAST(:state AS jsonb)
                        WHERE id=:id"""),
                        {
                            "id": run_id,
                            "state": json.dumps(
                                {"delegation_phase": "waiting", "resume_history": history or []}
                            ),
                        },
                    )
                    await self._event(
                        conn,
                        run_id,
                        "delegation.waiting",
                        {"count": len(row["config"]["delegations"])},
                    )
                    if usage is not None:
                        await self._insert_terminal_usage(conn, row, usage)
                    return
                await conn.execute(
                    text("""UPDATE runtime_runs SET status=:status,output=:output,
                    error_code=:error,finished_at=now(),lease_until=NULL,
                    cleanup_status=:cleanup_status,cleanup_updated_at=now(),
                    cancel_confirmed_at=CASE WHEN :status='cancelled'
                        THEN COALESCE(cancel_confirmed_at,now()) ELSE cancel_confirmed_at END
                    WHERE id=:id"""),
                    {
                        "id": run_id,
                        "status": status,
                        "output": output,
                        "error": error,
                        "cleanup_status": cleanup_status,
                    },
                )
                if not authorization_denied:
                    await self.hooks.on_finished(conn, row, status, error)
                if status == "completed":
                    for kind, data in await self.hooks.on_completed(
                        conn, row, cid, output, history, completion
                    ):
                        await self._event(conn, run_id, kind, data)
                await self._event(
                    conn, run_id, "run." + status, {"output": output, "error_code": error}
                )
                if usage is not None:
                    await self._insert_terminal_usage(conn, row, usage)
        if denial is not None:
            await self._audit_denial(run_id, "finish", row, owner, lease_epoch)

    async def append_event(
        self,
        run_id,
        owner,
        event: AgentEventWrite,
        *,
        lease_epoch: int | None = None,
    ) -> EventWriteResult:
        """Persist one AgentEvent with database-owned sequence and dedup.

        Duplicate ``event_id`` (or the optional producer key) returns the
        original durable result and never increments ``event_seq``. The
        AFTER INSERT Outbox trigger queues publishable types in the same
        transaction; internal ``tool.replay`` is excluded by the trigger.
        """
        if not isinstance(event, AgentEventWrite) or event.run_id != run_id:
            raise OwnershipDenied("owner_mismatch", "append")
        current = None
        reason = None
        result: EventWriteResult | None = None
        async with self.engine.begin() as conn:
            current = (
                (
                    await conn.execute(
                        text("""SELECT *, lease_until>now() AS lease_valid FROM runtime_runs
                        WHERE id=:id FOR UPDATE"""),
                        {"id": run_id},
                    )
                )
                .mappings()
                .first()
            )
            reason = _denial_reason(current, owner, lease_epoch)
            if reason is None and (current["cancel_requested"] or current["status"] != "running"):
                reason = "run_terminal" if current["status"] != "running" else "lease_lost"
            if reason is None:
                existing = (
                    (
                        await conn.execute(
                            text("""SELECT seq,event_id FROM runtime_events
                            WHERE run_id=:run_id AND event_id=:event_id"""),
                            {"run_id": run_id, "event_id": event.event_id},
                        )
                    )
                    .mappings()
                    .first()
                )
                if existing is None and event.producer_id is not None:
                    existing = (
                        (
                            await conn.execute(
                                text("""SELECT seq,event_id FROM runtime_events
                                WHERE run_id=:run_id AND producer_id=:producer_id
                                AND producer_event_id=:producer_event_id
                                ORDER BY seq LIMIT 1"""),
                                {
                                    "run_id": run_id,
                                    "producer_id": event.producer_id,
                                    "producer_event_id": event.producer_event_id,
                                },
                            )
                        )
                        .mappings()
                        .first()
                    )
                if existing is not None:
                    result = EventWriteResult(
                        seq=existing["seq"],
                        event_id=existing["event_id"],
                        duplicate=True,
                    )
                else:
                    seq = await conn.scalar(
                        text("""UPDATE runtime_runs SET event_seq=event_seq+1
                        WHERE id=:id RETURNING event_seq"""),
                        {"id": run_id},
                    )
                    if seq is None:
                        reason = "run_missing"
                    else:
                        inserted = (
                            (
                                await conn.execute(
                                    text("""INSERT INTO runtime_events
                                    (run_id,seq,type,data,event_id,schema_version,source,
                                     producer_id,producer_event_id,engine_session_id,trace_id)
                                    VALUES (:run_id,:seq,:type,CAST(:data AS jsonb),
                                    :event_id,:schema_version,:source,:producer_id,
                                    :producer_event_id,:engine_session_id,:trace_id)
                                    ON CONFLICT (event_id) DO NOTHING
                                    RETURNING seq"""),
                                    {
                                        "run_id": run_id,
                                        "seq": seq,
                                        "type": event.event_type,
                                        "data": json.dumps(event.payload),
                                        "event_id": event.event_id,
                                        "schema_version": event.schema_version,
                                        "source": event.source,
                                        "producer_id": event.producer_id,
                                        "producer_event_id": event.producer_event_id,
                                        "engine_session_id": event.engine_session_id,
                                        "trace_id": event.trace_id,
                                    },
                                )
                            )
                            .scalars()
                            .first()
                        )
                        if inserted is None:
                            # The row lock makes this unreachable in practice;
                            # report the durable original instead of counting again.
                            existing = (
                                (
                                    await conn.execute(
                                        text("""SELECT seq,event_id FROM runtime_events
                                        WHERE run_id=:run_id AND event_id=:event_id"""),
                                        {"run_id": run_id, "event_id": event.event_id},
                                    )
                                )
                                .mappings()
                                .first()
                            )
                            result = EventWriteResult(
                                seq=existing["seq"],
                                event_id=existing["event_id"],
                                duplicate=True,
                            )
                        else:
                            await steps.event_pointer(
                                conn, run_id, seq, event.event_type, event.payload
                            )
                            await conn.execute(
                                text(
                                    """SELECT pg_notify(:ch, :payload)""",
                                ),
                                {
                                    "ch": channel(run_id),
                                    "payload": json.dumps(
                                        {"k": "durable", "seq": seq, "type": event.event_type}
                                    ),
                                },
                            )
                            result = EventWriteResult(
                                seq=seq, event_id=event.event_id, duplicate=False
                            )
                            # R-18(c): native usage events also feed the
                            # source-unique ledger in the same transaction,
                            # using stable producer identity for dedup.
                            usage_payload = event.payload.get("usage")
                            if usage_payload is not None and event.producer_id is not None:
                                await self._insert_native_usage(
                                    conn, row=current, event=event, usage=usage_payload
                                )
        if reason is not None or result is None:
            await self._audit_denial(run_id, "append", current, owner, lease_epoch)
            raise OwnershipDenied(reason or "run_missing", "append")
        return result

    async def _insert_native_usage(self, conn, row, event, usage: dict) -> None:
        """Insert one native usage row by stable producer identity (same txn).

        Source = producer_id, source_event_id = producer_event_id. Duplicate
        native delivery is a no-op via the source-unique constraint. Unknown
        stays explicit, never zero-filled.
        """
        if not isinstance(usage, dict):
            return
        await conn.execute(
            text("""INSERT INTO runtime_usage_ledger
            (id,run_id,tenant_id,lease_epoch,source,source_event_id,usage)
            VALUES (:id,:run_id,:tenant_id,:lease_epoch,:source,:source_event_id,
            CAST(:usage AS jsonb))
            ON CONFLICT (run_id,source,source_event_id) DO NOTHING"""),
            {
                "id": uuid4(),
                "run_id": row["id"],
                "tenant_id": row["tenant_id"],
                "lease_epoch": row["lease_epoch"],
                "source": event.producer_id,
                "source_event_id": event.producer_event_id,
                "usage": json.dumps(normalize_usage(usage)),
            },
        )

    async def _insert_terminal_usage(self, conn, row, usage: dict) -> None:
        """Insert one terminal usage row by source uniqueness (same transaction).

        Unknown stays unknown: an empty/absent provider payload is stored as
        ``{"status":"unknown"}`` and never zero-filled. Duplicate finish is
        blocked by the terminal guard above, and the unique key is a second
        idempotency gate.
        """
        payload = normalize_usage(usage)
        await conn.execute(
            text("""INSERT INTO runtime_usage_ledger
            (id,run_id,tenant_id,lease_epoch,source,source_event_id,usage)
            VALUES (:id,:run_id,:tenant_id,:lease_epoch,:source,:source_event_id,
            CAST(:usage AS jsonb))
            ON CONFLICT (run_id,source,source_event_id) DO NOTHING"""),
            {
                "id": uuid4(),
                "run_id": row["id"],
                "tenant_id": row["tenant_id"],
                "lease_epoch": row["lease_epoch"],
                "source": TERMINAL_USAGE_SOURCE,
                "source_event_id": TERMINAL_USAGE_EVENT_ID,
                "usage": json.dumps(payload),
            },
        )

    async def record_usage(
        self,
        *,
        run_id,
        tenant_id,
        ownership: ExecutionOwnership,
        source: str,
        source_event_id: str,
        usage: dict,
        usage_schema_version: str = "v1",
        cost=None,
        is_estimate: bool = False,
        supersedes_id=None,
    ) -> dict | None:
        """Source-unique usage write bound to the current Fencing tuple.

        Duplicate delivery returns the original row without consuming event
        sequence or changing aggregates. A stale owner/epoch writes no ledger
        row and records a separate denial audit.
        """
        if not isinstance(ownership, ExecutionOwnership) or ownership.run_id != run_id:
            raise OwnershipDenied("owner_mismatch", "usage")
        current = None
        inserted = None
        async with self.engine.begin() as conn:
            inserted = (
                (
                    await conn.execute(
                        text("""INSERT INTO runtime_usage_ledger
                        (id,run_id,tenant_id,lease_epoch,source,source_event_id,
                         usage_schema_version,usage,cost,is_estimate,supersedes_id)
                        SELECT :id,r.id,COALESCE(:tenant_id,r.tenant_id),:lease_epoch,
                        :source,:source_event_id,:usage_schema_version,
                        CAST(:usage AS jsonb),:cost,:is_estimate,:supersedes_id
                        FROM runtime_runs r
                        WHERE r.id=:run_id AND r.owner=:owner AND r.lease_epoch=:lease_epoch
                        ON CONFLICT (run_id,source,source_event_id) DO NOTHING
                        RETURNING *"""),
                        {
                            "id": uuid4(),
                            "run_id": run_id,
                            "tenant_id": tenant_id,
                            "owner": ownership.owner,
                            "lease_epoch": ownership.lease_epoch,
                            "source": source,
                            "source_event_id": source_event_id,
                            "usage_schema_version": usage_schema_version,
                            "usage": json.dumps(normalize_usage(usage)),
                            "cost": cost,
                            "is_estimate": is_estimate,
                            "supersedes_id": supersedes_id,
                        },
                    )
                )
                .mappings()
                .first()
            )
            if inserted is not None:
                return dict(inserted)
            existing = (
                (
                    await conn.execute(
                        text("""SELECT * FROM runtime_usage_ledger
                        WHERE run_id=:run_id AND source=:source
                        AND source_event_id=:source_event_id"""),
                        {
                            "run_id": run_id,
                            "source": source,
                            "source_event_id": source_event_id,
                        },
                    )
                )
                .mappings()
                .first()
            )
            if existing is not None:
                return dict(existing)
            current = (
                (
                    await conn.execute(
                        text("""SELECT *, lease_until>now() AS lease_valid
                        FROM runtime_runs WHERE id=:id"""),
                        {"id": run_id},
                    )
                )
                .mappings()
                .first()
            )
        await self._audit_denial(run_id, "usage", current, ownership.owner, ownership.lease_epoch)
        return None

    async def usage_summary(self, run_id, tenant) -> dict[str, int | float]:
        """Rebuildable aggregate over effective ledger leaves only."""
        async with self.engine.connect() as conn:
            row = (
                (
                    await conn.execute(
                        text("""SELECT
                        count(*) AS records,
                        count(*) FILTER (WHERE NOT EXISTS (
                            SELECT 1 FROM runtime_usage_ledger s
                            WHERE s.supersedes_id=u.id)) AS effective_records,
                        count(*) FILTER (WHERE u.usage->>'status'='unknown')
                            AS unknown_records,
                        count(*) FILTER (WHERE NOT EXISTS (
                            SELECT 1 FROM runtime_usage_ledger s
                            WHERE s.supersedes_id=u.id)
                            AND u.usage->>'status'='unknown')
                            AS effective_unknown_records,
                        COALESCE(SUM(CASE WHEN NOT EXISTS (
                            SELECT 1 FROM runtime_usage_ledger s
                            WHERE s.supersedes_id=u.id)
                            AND u.usage->>'total_tokens' ~ '^[0-9]+([.][0-9]+)?$'
                            THEN (u.usage->>'total_tokens')::numeric ELSE 0 END), 0)
                            AS effective_total_tokens
                        FROM runtime_usage_ledger u
                        WHERE u.run_id=:run_id AND u.tenant_id=:tenant"""),
                        {"run_id": run_id, "tenant": tenant},
                    )
                )
                .mappings()
                .one()
            )
        return {
            "records": int(row["records"]),
            "effective_records": int(row["effective_records"]),
            "unknown_records": int(row["unknown_records"]),
            "effective_unknown_records": int(row["effective_unknown_records"]),
            "effective_total_tokens": float(row["effective_total_tokens"]),
        }

    async def cleanup_retention(self, retention_days: int, *, batch: int = 200) -> int:
        """Delete eligible durable events and advance the floor atomically.

        Only rows older than the retention window and without a pending Outbox
        publication are eligible; usage/audit/credential rows are never touched.
        """
        if type(retention_days) is not int or not 1 <= retention_days <= 3650:
            raise ValueError("retention days must be within 1-3650")
        async with self.engine.begin() as conn:
            result = await conn.execute(
                text("""WITH eligible AS (
                    SELECT e.run_id,e.seq
                    FROM runtime_events e
                    JOIN runtime_runs r ON r.id=e.run_id
                    LEFT JOIN system_settings ss ON ss.tenant_id=r.tenant_id AND ss.group_key='retention'
                    WHERE e.created_at < now() - (COALESCE(
                        CAST(ss.overrides->>'execution_event_retention_days' AS integer), :days
                    ) * interval '1 day')
                      AND NOT EXISTS (
                        SELECT 1 FROM runtime_event_outbox o
                        WHERE o.run_id=e.run_id AND o.seq=e.seq
                          AND o.status='pending')
                    ORDER BY e.created_at,e.run_id,e.seq
                    LIMIT :batch)
                , deleted AS (
                    DELETE FROM runtime_events e USING eligible
                    WHERE e.run_id=eligible.run_id AND e.seq=eligible.seq
                    RETURNING e.run_id,e.seq)
                , floors AS (
                    SELECT run_id,max(seq) AS floor FROM deleted GROUP BY run_id)
                UPDATE runtime_runs r
                SET event_retention_floor_seq=GREATEST(
                    r.event_retention_floor_seq, floors.floor)
                FROM floors WHERE r.id=floors.run_id
                RETURNING r.id"""),
                {"days": retention_days, "batch": batch},
            )
            await steps.prune(conn, retention_days, batch)
            return result.rowcount or 0

    async def expired_running(self, tenant: str, *, batch: int = 100) -> list[dict]:
        """Expired running rows for recovery; no cleanup runs in this read."""
        async with self.engine.connect() as conn:
            rows = (
                (
                    await conn.execute(
                        text("""SELECT * FROM runtime_runs
                        WHERE tenant_id=:tenant AND status='running'
                          AND (lease_until IS NULL OR lease_until<=now())
                        ORDER BY lease_until ASC NULLS FIRST LIMIT :batch"""),
                        {"tenant": tenant, "batch": batch},
                    )
                )
                .mappings()
                .all()
            )
        return [dict(row) for row in rows]

    async def fence_expired(self, run_id, *, new_owner) -> dict | None:
        """Fence/take over one expired claim: new epoch + new owner, no terminal.

        Returns the freshly-fenced row, or None if the row is no longer an
        expired running claim (another worker recovered it). Cleanup runs only
        after this returns, under the new ownership (R-19).
        """
        async with self.engine.begin() as conn:
            row = (
                (
                    await conn.execute(
                        text("""UPDATE runtime_runs SET owner=:owner,
                        lease_epoch=lease_epoch+1
                        WHERE id=:id AND status='running'
                          AND (lease_until IS NULL OR lease_until<=now())
                        RETURNING *"""),
                        {"id": run_id, "owner": new_owner},
                    )
                )
                .mappings()
                .first()
            )
        return None if row is None else dict(row)

    async def apply_recovery(self, items, *, new_owner) -> int:
        """Fence each expired row and commit one confirmed terminal state."""
        recovered = 0
        async with self.engine.begin() as conn:
            for item in items:
                row = (
                    (
                        await conn.execute(
                            text("""SELECT * FROM runtime_runs
                            WHERE id=:id FOR UPDATE"""),
                            {"id": item["id"]},
                        )
                    )
                    .mappings()
                    .first()
                )
                if (
                    row is None
                    or row["status"] != "running"
                    or row["lease_until"] is None
                    or row["lease_until"] > _now_utc()
                ):
                    continue
                status, cleanup_status = (
                    ("cancelled", "completed")
                    if row["cancel_requested"] and item["cleanup_confirmed"]
                    else ("failed", "completed")
                    if item["cleanup_confirmed"]
                    else ("failed", "failed")
                )
                error = (
                    None
                    if status == "cancelled"
                    else "cleanup_failed"
                    if not item["cleanup_confirmed"]
                    else "worker_lost"
                )
                await conn.execute(
                    text("""UPDATE runtime_runs SET status=:status,error_code=:error,
                    finished_at=now(),lease_until=NULL,lease_epoch=lease_epoch+1,
                    owner=COALESCE(:owner,owner),cleanup_status=:cleanup,
                    cleanup_updated_at=now(),
                    cancel_confirmed_at=CASE WHEN :status='cancelled'
                        THEN COALESCE(cancel_confirmed_at,now())
                        ELSE cancel_confirmed_at END
                    WHERE id=:id"""),
                    {
                        "id": row["id"],
                        "status": status,
                        "error": error,
                        "owner": new_owner,
                        "cleanup": cleanup_status,
                    },
                )
                await self.hooks.on_finished(conn, row, status, error)
                await self._event(conn, row["id"], "run." + status, {"error_code": error})
                recovered += 1
        return recovered

    async def prepare_retry(self, original_run_id, tenant, *, queue_timeout_seconds: int = 120):
        """Create one correlated retry attempt (Run=one attempt, no Task table)."""
        async with self.engine.begin() as conn:
            original = (
                (
                    await conn.execute(
                        text("""SELECT r.*,c.authorization_owner_id AS conversation_authorization_owner_id
                        FROM runtime_runs r JOIN runtime_conversations c ON c.id=r.conversation_id
                        WHERE r.id=:id AND r.tenant_id=:tenant FOR UPDATE OF r"""),
                        {"id": original_run_id, "tenant": tenant},
                    )
                )
                .mappings()
                .first()
            )
            if original is None or original["status"] != "failed":
                return None
            if original["error_code"] == "cancellation_unconfirmed":
                return None
            # Enforce the approved retry classifier (FR-10): only proven
            # pre-launch, side-effect-free failure (or an explicitly idempotent
            # Outbox) may auto-retry. Ambiguous timeout/disconnect/worker-lost
            # with unknown policy must never auto-retry.
            policy = original["side_effect_policy"]
            phase = "pre_launch"
            if (
                original["error_code"] in {"run_timeout", "external_write_disconnect"}
                or original["error_code"] == "worker_lost"
            ):
                phase = "ambiguous"
            side_effects = policy.get("side_effects") is True if isinstance(policy, dict) else False
            decision = classify_retry(RetryInput(phase, side_effects=side_effects))
            if decision.action != "retry":
                return None
            exists = await conn.scalar(
                text("""SELECT 1 FROM runtime_runs WHERE retry_of_run_id=:id
                AND tenant_id=:tenant"""),
                {"id": original_run_id, "tenant": tenant},
            )
            if exists:
                return None
            new_id = uuid4()
            binding = None
            if any(
                original[key] is not None
                for key in (
                    "authorization_owner_id",
                    "authorization_binding",
                    "conversation_authorization_owner_id",
                )
            ):
                restored = restore_binding(original)
                if restored.principal_id != original["conversation_authorization_owner_id"]:
                    raise DomainError("RUN_SCOPE_CONFLICT", 403)
                binding = restored.model_copy(update={"run_id": new_id}).model_dump_json()
            row = (
                (
                    await conn.execute(
                        text("""INSERT INTO runtime_runs
                        (id,conversation_id,tenant_id,business_id,workspace_id,input,
                         config,status,queue_expires_at,retry_of_run_id,attempt_no,
                         authorization_owner_id,authorization_binding)
                        VALUES (:id,:conversation_id,:tenant,:business,:workspace,
                        :input,CAST(:config AS jsonb),'queued',
                        now()+:seconds * interval '1 second',:retry_of,
                        :attempt_no,:principal,CAST(:binding AS jsonb)) RETURNING *"""),
                        {
                            "id": new_id,
                            "conversation_id": original["conversation_id"],
                            "tenant": tenant,
                            "business": original["business_id"],
                            "workspace": original["workspace_id"],
                            "input": original["input"],
                            "config": json.dumps(
                                {
                                    k: v
                                    for k, v in original["config"].items()
                                    if k
                                    not in {
                                        "delegations",
                                        "delegation_phase",
                                        "resume_history",
                                        "summary_run",
                                    }
                                }
                            ),
                            "seconds": (await tenant_overrides(conn, tenant, "conversation")).get(
                                "queue_timeout_seconds", queue_timeout_seconds
                            ),
                            "retry_of": original_run_id,
                            "attempt_no": int(original["attempt_no"]) + 1,
                            "principal": original["authorization_owner_id"],
                            "binding": binding,
                        },
                    )
                )
                .mappings()
                .one()
            )
            await self._event(conn, new_id, "run.queued", {})
            return dict(row)

    async def cancel(
        self,
        run_id,
        tenant,
        scope: BusinessScope | None = None,
        *,
        connection=None,
        source: Literal["user", "parent"] | None = None,
    ):
        resolved_scope = resolve_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved_scope)
        async with transaction(self.engine, connection) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """SELECT *, lease_until>now() AS lease_valid FROM runtime_runs
                            WHERE id=:id AND tenant_id=:tenant AND """
                            + scope_sql
                            + " FOR UPDATE"
                        ),
                        {
                            "id": run_id,
                            "tenant": tenant,
                            **scope_params,
                        },
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                return None
            if row["status"] not in TERMINAL and not row["cancel_requested"]:
                await conn.execute(
                    text("""UPDATE runtime_runs SET cancel_requested=true,
                    cancel_requested_at=COALESCE(cancel_requested_at,now())
                    WHERE id=:id"""),
                    {"id": run_id},
                )
                if row["status"] == "queued":
                    await conn.execute(
                        text("""UPDATE runtime_runs SET status='cancelled',
                        finished_at=now(), lease_epoch=lease_epoch+1,
                        cancel_confirmed_at=now(),
                        cleanup_status='completed', cleanup_updated_at=now()
                        WHERE id=:id"""),
                        {"id": run_id},
                    )
                    await self.hooks.on_finished(conn, row, "cancelled", None)
                event = "run.cancelled" if row["status"] == "queued" else "run.cancel_requested"
                await self._event(conn, run_id, event, {"cancel_source": source} if source else {})
        if connection is not None:
            return await one(connection, "SELECT * FROM runtime_runs WHERE id=:id", id=run_id)
        return await self.get(run_id, tenant, resolved_scope)

    async def reap(self, tenant):
        async with self.engine.begin() as conn:
            rows = (
                (
                    await conn.execute(
                        text("""SELECT * FROM runtime_runs WHERE tenant_id=:tenant
                AND ((status='running' AND lease_until<now())
                OR (status='queued' AND queue_expires_at<now()))
                FOR UPDATE SKIP LOCKED LIMIT 100"""),
                        {"tenant": tenant},
                    )
                )
                .mappings()
                .all()
            )
            for row in rows:
                status = "cancelled" if row["cancel_requested"] else "failed"
                error = "worker_lost" if row["status"] == "running" else "queue_timeout"
                await conn.execute(
                    text("""UPDATE runtime_runs SET status=:status,error_code=:error,
                    finished_at=now(),lease_until=NULL,
                    lease_epoch=lease_epoch+1 WHERE id=:id"""),
                    {"id": row["id"], "status": status, "error": error},
                )
                await self.hooks.on_finished(conn, row, status, error)
                await self._event(conn, row["id"], "run." + status, {"error_code": error})
