"""Coalesce authorization signals within an exact, enrolled workspace."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.governance import require_operator
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.directory import ScopedDirectoryBinding
from agent_platform.core_platform.platform_services.persistence.store import execute, many
from agent_platform.extension_contracts import BusinessScope

AlertTrigger = Literal[
    "repeated_denials", "broad_grant", "readiness_change", "projection_failure", "emergency_use"
]

_SCOPE = "tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id"
_BUCKET = "date_bin(interval '10 minutes', created_at, TIMESTAMPTZ '1970-01-01 00:00:00+00')"
_LOOKBACK = "created_at>=clock_timestamp()-interval '1 hour'"


def alert_window_start(at: datetime) -> datetime:
    at = at.astimezone(UTC)
    return at.replace(second=0, microsecond=0) - timedelta(minutes=at.minute % 10)


class GovernanceAlert(BaseModel):
    trigger: AlertTrigger
    window_start: datetime
    occurred_at: datetime
    correlation_id: UUID


class GovernanceAlerts:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    @staticmethod
    async def record(
        conn: AsyncConnection,
        scope: BusinessScope,
        trigger: AlertTrigger,
        at: datetime,
        correlation: UUID,
    ) -> None:
        window = alert_window_start(at)
        await execute(
            conn,
            """INSERT INTO authorization_governance_alerts
                (tenant_id,business_id,workspace_id,trigger,window_start,occurred_at,correlation_id)
                VALUES (:tenant_id,:business_id,:workspace_id,:trigger,:window,:at,:correlation)
                ON CONFLICT DO NOTHING""",
            **scope.model_dump(),
            trigger=trigger,
            window=window,
            at=at,
            correlation=correlation,
        )

    async def collect(self, scope: BusinessScope, directory: ScopedDirectoryBinding | None) -> None:
        # Project committed sources rather than coupling ordinary authorization
        # to a monitoring outage. Emergency use records its alert synchronously.
        async with self.engine.begin() as conn:
            rows = await many(
                conn,
                f"""WITH recent_denials AS (
                        SELECT id, created_at, correlation_id,
                            lag(created_at,4) OVER (ORDER BY created_at,id) AS fourth_prior
                        FROM authorization_decision_records WHERE {_SCOPE}
                            AND created_at>=statement_timestamp()-interval '70 minutes'
                            AND decision->>'decision'='deny'
                    ), denial_alerts AS (
                        SELECT DISTINCT ON ({_BUCKET}) created_at,correlation_id
                        FROM recent_denials
                        WHERE {_LOOKBACK} AND fourth_prior>created_at-interval '10 minutes'
                        ORDER BY {_BUCKET},created_at,id
                    )
                    SELECT 'repeated_denials' AS trigger,created_at AS at,
                        correlation_id AS correlation FROM denial_alerts
                    UNION ALL
                    SELECT 'broad_grant',min(created_at),gen_random_uuid() FROM resource_grants
                    WHERE {_SCOPE} AND {_LOOKBACK} AND subject_type='ROLE' AND effect='ALLOW'
                    GROUP BY {_BUCKET}
                    UNION ALL
                    SELECT 'broad_grant',min(created_at),gen_random_uuid()
                    FROM knowledge_acl_bindings WHERE {_SCOPE} AND {_LOOKBACK}
                        AND subject_type IN ('ROLE','ORGANIZATION','DEPARTMENT') AND effect='ALLOW'
                    GROUP BY {_BUCKET}
                    UNION ALL
                    SELECT 'readiness_change',min(created_at),gen_random_uuid()
                    FROM audit_records WHERE {_SCOPE} AND {_LOOKBACK}
                        AND action IN ('authorization.readiness.prepare','authorization.readiness.clear')
                        AND details->>'outcome'='accepted'
                    GROUP BY {_BUCKET}""",
                **scope.model_dump(),
            )
            if directory and (directory.tenant, directory.business_id, directory.workspace_id) == (
                scope.tenant_id,
                scope.business_id,
                scope.workspace_id,
            ):
                rows.extend(
                    await many(
                        conn,
                        f"""SELECT 'projection_failure' AS trigger,min(created_at) AS at,
                            gen_random_uuid() AS correlation
                        FROM directory_sync_audit WHERE tenant_id=:tenant AND namespace=:namespace
                            AND stream=:stream AND {_LOOKBACK} AND reason NOT IN ('APPLIED','IDEMPOTENT','REPLAY')
                        GROUP BY {_BUCKET}""",
                        tenant=directory.tenant,
                        namespace=directory.namespace,
                        stream=directory.stream,
                    )
                )
            for row in rows:
                await self.record(conn, scope, row["trigger"], row["at"], row["correlation"])

    async def list(self, scope: BusinessScope, actor: Principal) -> list[GovernanceAlert]:
        async with self.engine.begin() as conn:
            await require_operator(conn, scope, actor, "explorer.read", "AUDIT_NOT_AVAILABLE")
            rows = await many(
                conn,
                f"""SELECT trigger,window_start,occurred_at,correlation_id
                    FROM authorization_governance_alerts WHERE {_SCOPE}
                    ORDER BY window_start DESC,trigger LIMIT 100""",
                **scope.model_dump(),
            )
        return [GovernanceAlert.model_validate(row) for row in rows]
