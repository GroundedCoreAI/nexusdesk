"""Private gateway credentials. Only digests leave the launch channel."""

import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from agent_platform.core_platform.authorization.sandbox import live_run
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import (
    Attempt,
    Claim,
    CodexRuns,
    terminal,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


class GrantPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    mode: Literal["live"]
    runtime_epoch: int = Field(ge=0)
    profile_id: UUID
    profile_version: int = Field(gt=0)
    tools: tuple[str, ...] = ()
    request_limit: int = Field(gt=0, le=1000)
    output_limit: int = Field(gt=0, le=1000000)
    ttl: int = Field(default=120, ge=1, le=300)


class Tickets(BaseModel):
    model: SecretStr
    mcp: SecretStr


def fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class SandboxAuthority:
    def __init__(self, runs: CodexRuns, settings: Settings, policy: str) -> None:
        self.runs = runs
        self.settings = settings
        self.policy = policy

    async def issue(self, attempt: Attempt, claim: Claim, handle: str, plan: GrantPlan) -> Tickets:
        if not self.settings.opensandbox_codex_gateways_enabled or plan.mode != "live":
            raise DomainError("gateway_disabled", 403)
        model, mcp = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        async with self.runs.engine.begin() as conn:
            row = await self.runs._locked(conn, claim)
            if (
                row["status"] != "running"
                or row["handle"] != handle
                or row["policy"] != self.policy
                or row["image"] != self.settings.opensandbox_codex_image
                or any(row[k] != v for k, v in attempt.model_dump().items())
                or not await live_run(conn, row | plan.model_dump())
            ):
                raise DomainError("invalid_binding", 403)
            inserted = await one(
                conn,
                """
                INSERT INTO codex_gateway_grants(correlation_id,handle,epoch,runtime_epoch,model_hash,mcp_hash,
                    expires_at,profile_id,profile_version,tools,request_limit,output_limit)
                VALUES (:id,:handle,:epoch,:runtime_epoch,:model,:mcp,
                    least(:deadline,clock_timestamp()+CAST(:duration AS interval)),
                    :profile_id,:profile_version,:tools,:request_limit,:output_limit)
                ON CONFLICT DO NOTHING RETURNING correlation_id
            """,
                id=claim.correlation_id,
                handle=handle,
                epoch=claim.epoch,
                model=fingerprint(model),
                mcp=fingerprint(mcp),
                deadline=attempt.deadline,
                duration=timedelta(seconds=plan.ttl),
                **plan.model_dump(),
            )
            if not inserted:
                raise DomainError("already_issued", 409)
        return Tickets(model=SecretStr(model), mcp=SecretStr(mcp))

    async def revoke(self, attempt: Attempt) -> None:
        await self.runs.cancel(attempt)

    async def drain(self) -> int:
        """After stopping admission on all replicas, fence this deployment's issued grants."""
        if self.settings.opensandbox_codex_gateways_enabled:
            raise DomainError("admissions_active", 409)
        async with self.runs.engine.begin() as conn:
            rows = await many(
                conn,
                """
                SELECT r.correlation_id FROM codex_sandbox_runs r
                JOIN codex_gateway_grants USING(correlation_id)
                WHERE r.deployment=:deployment AND r.status='running'
                ORDER BY r.correlation_id FOR UPDATE OF r
            """,
                deployment=self.runs.deployment,
            )
            for row in rows:
                await terminal(conn, row, "cancelled")
            return len(rows)

    async def check(
        self, token: str, audience: Literal["model", "mcp"], *, reserve: int | None = None
    ) -> dict:
        if audience not in {"model", "mcp"} or not token:
            raise DomainError("invalid_identity", 403)
        async with self.runs.engine.begin() as conn:
            row = await one(
                conn,
                """
                SELECT r.*,g.profile_id,g.profile_version,g.tools,g.expires_at,g.runtime_epoch
                FROM codex_sandbox_runs r JOIN codex_gateway_grants g USING(correlation_id)
                WHERE ((:aud='model' AND g.model_hash=:digest) OR
                       (:aud='mcp' AND g.mcp_hash=:digest))
                AND r.deployment=:deployment AND r.epoch=g.epoch AND r.handle=g.handle
                AND r.status='running' AND r.revoked_at IS NULL
                FOR UPDATE OF r
            """,
                aud=audience,
                digest=fingerprint(token),
                deployment=self.runs.deployment,
            )
            if not row:
                raise DomainError("invalid_identity", 403)
            if (
                not self.settings.opensandbox_codex_gateways_enabled
                or row["policy"] != self.policy
                or row["image"] != self.settings.opensandbox_codex_image
                or not await live_run(conn, row)
                or not await one(
                    conn,
                    "SELECT 1 WHERE clock_timestamp()<:until",
                    until=min(row["expires_at"], row["lease_until"], row["deadline"]),
                )
            ):
                await terminal(conn, row, "cancelled")
            else:
                if reserve is not None and (
                    audience != "model"
                    or reserve <= 0
                    or not await one(
                        conn,
                        """
                        UPDATE codex_gateway_grants SET requests=requests+1,
                            output_reserved=output_reserved+:n
                        WHERE correlation_id=:id AND requests<request_limit
                        AND output_reserved+:n<=output_limit RETURNING requests
                    """,
                        id=row["correlation_id"],
                        n=reserve,
                    )
                ):
                    raise DomainError("budget_exhausted", 429)
                return row
        raise DomainError("authority_withdrawn", 403)

    async def timing(self, row: dict, metrics: dict[str, int]) -> None:
        # A turn may make multiple provider calls. Preserve the first measurement.
        async with self.runs.engine.begin() as conn:
            await execute(
                conn,
                """UPDATE codex_sandbox_runs s
                SET phase_ms=CAST(:data AS jsonb) ||
                    CASE WHEN CAST(:data AS jsonb) ? 'first_text_ms'
                    THEN jsonb_build_object('run_first_text_ms',
                        greatest(0,round(extract(epoch FROM (clock_timestamp()-r.created_at))*1000)::bigint))
                    ELSE '{}'::jsonb END || s.phase_ms
                FROM runtime_runs r
                WHERE s.correlation_id=:id AND s.epoch=:epoch AND s.status='running'
                  AND s.revoked_at IS NULL AND r.id=s.run_id AND r.tenant_id=s.tenant_id
                  AND r.workspace_id=s.workspace_id AND r.business_id=s.business_id""",
                data=json.dumps(metrics),
                id=row["correlation_id"],
                epoch=row["epoch"],
            )

    async def meter(self, row: dict, inputs: int, outputs: int) -> None:
        async with self.runs.engine.begin() as conn:
            await execute(
                conn,
                """UPDATE codex_gateway_grants
                SET input_used=input_used+:i,output_used=output_used+:o WHERE correlation_id=:id
            """,
                i=inputs,
                o=outputs,
                id=row["correlation_id"],
            )


def remaining(row: dict) -> float:
    return (min(row["deadline"], row["expires_at"]) - datetime.now(UTC)).total_seconds()
