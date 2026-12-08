"""Exact, two-person emergency authorization with tamper-resistant evidence."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.explorer import _utc_now
from agent_platform.core_platform.authorization.governance import (
    GovernanceOperation,
    audit_operation,
    require_operator,
)
from agent_platform.core_platform.authorization.governance_alerts import GovernanceAlerts
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.extension_contracts import BusinessScope

_REQUIRED = "EMERGENCY_APPROVAL_REQUIRED"
EventKind = Literal["approved", "used", "revoked", "reviewed"]


class EmergencyIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    resource_id: str = Field(min_length=1, max_length=255)
    resource_version: str = Field(min_length=1, max_length=64)
    action: str = Field(pattern=r"^[A-Z][A-Z0-9_]{0,31}$")
    reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{0,127}$")


@dataclass(frozen=True, slots=True)
class StepUpProof:
    """Created only by the registered phishing-resistant step-up verifier."""

    session_id: str
    user_id: str
    authenticated_at: datetime

    def matches(self, actor: Principal, now: datetime) -> bool:
        return (
            self.session_id == actor.session_id
            and self.user_id == actor.user_id
            and self.authenticated_at.utcoffset() is not None
            and timedelta(0) <= now - self.authenticated_at < timedelta(minutes=5)
        )


StepUpVerifier = Callable[[Principal, BusinessScope], Awaitable[StepUpProof | None]]
MandatoryBoundaries = Callable[
    [AsyncConnection, BusinessScope, Principal, EmergencyIntent], Awaitable[bool]
]


@dataclass(frozen=True, slots=True)
class EmergencyAdapters:
    """Release-owned adapters registered explicitly by a trusted entrypoint."""

    verifier: StepUpVerifier
    boundaries: MandatoryBoundaries

    def __post_init__(self) -> None:
        if not callable(self.verifier) or not callable(self.boundaries):
            raise TypeError("Emergency governance requires both trusted adapters")


class EmergencyGovernance:
    def __init__(
        self,
        engine: AsyncEngine,
        verifier: StepUpVerifier,
        boundaries: MandatoryBoundaries,
        *,
        clock: Callable[[], datetime] = _utc_now,
        enrolled_scope: BusinessScope | None = None,
    ) -> None:
        self.engine = engine
        self.verify = verifier
        self.boundaries = boundaries
        self.clock = clock
        self.enrolled_scope = enrolled_scope

    @asynccontextmanager
    async def _operation(
        self,
        scope: BusinessScope,
        actor: Principal,
        operation: GovernanceOperation,
        *,
        stepped_up: bool = False,
    ) -> AsyncIterator[tuple[AsyncConnection, UUID, StepUpProof | None]]:
        if self.enrolled_scope is not None and scope != self.enrolled_scope:
            raise DomainError(_REQUIRED, 404)
        proof = await self.verify(actor, scope) if stepped_up else None
        if stepped_up and (proof is None or not proof.matches(actor, self.clock())):
            raise DomainError(_REQUIRED, 403)
        try:
            async with self.engine.begin() as conn:
                user = await require_operator(conn, scope, actor, operation, _REQUIRED)
                yield conn, user, proof
        except SQLAlchemyError:
            raise DomainError("LEDGER_WRITE_FAILED", 503) from None

    @staticmethod
    async def _request_row(conn: AsyncConnection, scope: BusinessScope, identifier: UUID) -> dict:
        row = await one(
            conn,
            """SELECT requester,resource_id,resource_version,action,reason
                FROM authorization_emergency_requests
                WHERE id=:id AND tenant_id=:tenant_id AND business_id=:business_id
                    AND workspace_id=:workspace_id FOR UPDATE""",
            **scope.model_dump(),
            id=identifier,
        )
        if row is None:
            raise DomainError(_REQUIRED, 404)
        return row

    @staticmethod
    async def _event(conn: AsyncConnection, identifier: UUID, kind: EventKind) -> dict | None:
        return await one(
            conn,
            """SELECT id,actor,expires_at FROM authorization_emergency_events
                WHERE request_id=:id AND kind=:kind ORDER BY occurred_at DESC,id DESC LIMIT 1""",
            id=identifier,
            kind=kind,
        )

    @staticmethod
    async def _append(
        conn: AsyncConnection,
        identifier: UUID,
        actor: UUID,
        kind: EventKind,
        now: datetime,
        *,
        expires_at: datetime | None = None,
        reviewed_use: UUID | None = None,
    ) -> UUID:
        event_id = uuid4()
        await execute(
            conn,
            """INSERT INTO authorization_emergency_events
                (id,request_id,actor,kind,occurred_at,expires_at,reviewed_use)
                VALUES(:id,:request,:actor,:kind,:at,:expiry,:review)""",
            id=event_id,
            request=identifier,
            actor=actor,
            kind=kind,
            at=now,
            expiry=expires_at,
            review=reviewed_use,
        )
        return event_id

    async def request(
        self, scope: BusinessScope, actor: Principal, intent: EmergencyIntent
    ) -> UUID:
        identifier = uuid4()
        async with self._operation(scope, actor, "emergency.request", stepped_up=True) as context:
            conn, user, proof = context
            if not await self.boundaries(conn, scope, actor, intent):
                raise DomainError(_REQUIRED, 404)
            now = self.clock()
            assert proof is not None
            if not proof.matches(actor, now):
                raise DomainError(_REQUIRED, 403)
            await execute(
                conn,
                """INSERT INTO authorization_emergency_requests
                    (id,tenant_id,business_id,workspace_id,requester,
                        resource_id,resource_version,action,reason,requested_at)
                    VALUES(:id,:tenant_id,:business_id,:workspace_id,:user,
                        :resource_id,:resource_version,:action,:reason,:at)""",
                **scope.model_dump(),
                **intent.model_dump(),
                id=identifier,
                user=user,
                at=now,
            )
            await audit_operation(
                conn, scope, user, "authorization.emergency.request", identifier, "accepted"
            )
        return identifier

    async def approve(self, scope: BusinessScope, actor: Principal, identifier: UUID) -> datetime:
        async with self._operation(scope, actor, "emergency.approve", stepped_up=True) as context:
            conn, user, proof = context
            request = await self._request_row(conn, scope, identifier)
            if (
                request["requester"] == user
                or await self._event(conn, identifier, "approved")
                or await self._event(conn, identifier, "revoked")
            ):
                raise DomainError(_REQUIRED, 403)
            now = self.clock()
            assert proof is not None
            if not proof.matches(actor, now):
                raise DomainError(_REQUIRED, 403)
            expiry = now + timedelta(minutes=15)
            await self._append(conn, identifier, user, "approved", now, expires_at=expiry)
        return expiry

    async def use(
        self, scope: BusinessScope, actor: Principal, identifier: UUID, intent: EmergencyIntent
    ) -> UUID:
        """Internal hook. The protected host supplies its mandatory boundary check."""
        async with self._operation(scope, actor, "emergency.request", stepped_up=True) as context:
            conn, user, proof = context
            row = await self._request_row(conn, scope, identifier)
            if row.pop("requester") != user or row != intent.model_dump():
                raise DomainError(_REQUIRED, 403)
            if await self._event(conn, identifier, "revoked"):
                raise DomainError("EMERGENCY_REVOKED", 403)
            approval = await self._event(conn, identifier, "approved")
            if approval is None or approval["actor"] == user:
                raise DomainError(_REQUIRED, 403)
            if not await self.boundaries(conn, scope, actor, intent):
                raise DomainError(_REQUIRED, 403)
            now = self.clock()
            assert proof is not None
            if not proof.matches(actor, now):
                raise DomainError(_REQUIRED, 403)
            if approval["expires_at"] <= now:
                raise DomainError("EMERGENCY_EXPIRED", 403)
            if await self._event(conn, identifier, "used"):
                raise DomainError("EMERGENCY_ALREADY_USED", 409)
            use_id = await self._append(conn, identifier, user, "used", now)
            await GovernanceAlerts.record(conn, scope, "emergency_use", now, use_id)
            await DecisionLedger(self.engine, "enforce").record(
                principal_id=str(user),
                **scope.model_dump(),
                resource=intent.resource_id,
                correlation_id=use_id,
                reason_code="EMERGENCY_APPROVED",
                action=intent.action,
                allowed=True,
                policy_version="authorization-phase-4-emergency",
                grant_comparison={"resource_version": intent.resource_version},
                connection=conn,
            )
            await audit_operation(
                conn, scope, user, "authorization.emergency.use", use_id, "accepted"
            )
        return use_id

    async def revoke(self, scope: BusinessScope, actor: Principal, identifier: UUID) -> None:
        async with self._operation(scope, actor, "emergency.revoke") as (conn, user, _):
            await self._request_row(conn, scope, identifier)
            if await self._event(conn, identifier, "revoked") is None:
                await self._append(conn, identifier, user, "revoked", self.clock())

    async def review(self, scope: BusinessScope, actor: Principal, identifier: UUID) -> None:
        async with self._operation(scope, actor, "emergency.review") as (conn, user, _):
            request = await self._request_row(conn, scope, identifier)
            approval = await self._event(conn, identifier, "approved")
            if approval is None or user in {request["requester"], approval["actor"]}:
                raise DomainError(_REQUIRED, 403)
            use = await one(
                conn,
                """SELECT u.id FROM authorization_emergency_events u WHERE u.request_id=:id
                    AND u.kind='used' AND NOT EXISTS (
                        SELECT 1 FROM authorization_emergency_events r WHERE r.reviewed_use=u.id
                    ) ORDER BY u.occurred_at,u.id LIMIT 1""",
                id=identifier,
            )
            if use is None:
                raise DomainError(_REQUIRED, 404)
            await self._append(
                conn, identifier, user, "reviewed", self.clock(), reviewed_use=use["id"]
            )
