"""Store a minimal decision before returning data or invoking a protected handler."""

import json
from uuid import UUID

from asyncpg import PostgresError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    transaction,
)


class DecisionLedger:
    def __init__(self, engine: AsyncEngine | None, mode: str):
        self.engine = engine
        self.mode = mode

    async def record(
        self,
        *,
        principal_id: str | None,
        tenant_id: str,
        business_id: str | None,
        workspace_id: str | None,
        resource: str,
        correlation_id: UUID,
        reason_code: str,
        policy_version: str = "authorization-phase-0",
        allowed: bool = False,
        action: str = "INVOKE",
        grant_comparison: dict | None = None,
        connection: AsyncConnection | None = None,
    ) -> None:
        payload = {
            "principal_id": principal_id,
            "tenant_id": tenant_id,
            "business_id": business_id,
            "workspace_id": workspace_id,
            "resource": resource,
            "action": action,
            "decision": "allow" if allowed else "deny",
            "reason_code": reason_code,
            "matched_grant_ids": [],
            "policy_version": policy_version,
            "correlation_id": str(correlation_id),
            "mode": self.mode,
            "grant_evaluation": "unavailable" if self.mode == "shadow" else "off",
        }
        if grant_comparison is not None:
            payload.update(grant_comparison)
        if self.engine is None:
            raise DomainError("LEDGER_WRITE_FAILED", 503)
        try:
            async with transaction(self.engine, connection) as conn:
                await conn.execute(
                    text("""
                        INSERT INTO authorization_decision_records (correlation_id, tenant_id, decision)
                        VALUES (:correlation_id, :tenant_id, CAST(:decision AS jsonb))
                    """),
                    {
                        "correlation_id": correlation_id,
                        "tenant_id": tenant_id,
                        "decision": json.dumps(payload),
                    },
                )
        except (SQLAlchemyError, PostgresError, OSError, TimeoutError):
            raise DomainError("LEDGER_WRITE_FAILED", 503) from None
