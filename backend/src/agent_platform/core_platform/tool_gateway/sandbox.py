"""Private MCP tool surface. The platform owns targets, risk and approval decisions."""

import asyncio
import hashlib
import json
from typing import Literal, Protocol
from uuid import UUID

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field

from agent_platform.core_platform.agent_execution.credentials.sandbox import (
    SandboxAuthority,
    remaining,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.core_platform.policy_harness.service import ExecutionPolicy
from agent_platform.extension_contracts import ToolExecutionContext


class Tool(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,63}$")
    version: str = Field(min_length=1)
    target: str = Field(min_length=1)
    risk: Literal["read", "write", "irreversible"]
    parameters: dict


class Invocation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    arguments: dict
    operation_id: UUID | None = None


class ToolPort(Protocol):
    """Resolve against live resource grants. Dispatch must enforce this exact version and
    target, propagate the operation ID and return only workload-safe read projections.
    """

    async def resolve(self, scope: dict, name: str) -> Tool | None: ...
    async def authorize(self, scope: dict, tool: Tool, arguments: dict) -> bool: ...
    async def dispatch(self, scope: dict, tool: Tool, call: Invocation) -> str: ...


def digest(correlation: UUID, tool: Tool, call: Invocation) -> str:
    canonical = json.dumps(
        [str(correlation), tool.model_dump(), call.model_dump(mode="json")],
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


class SandboxTools:
    def __init__(
        self,
        authority: SandboxAuthority,
        port: ToolPort,
        policy: ExecutionPolicy,
        *,
        builtin_reads: frozenset[str] = frozenset(),
    ) -> None:
        self.authority = authority
        self.engine = authority.runs.engine
        self.port = port
        self.policy = policy
        self.builtin_reads = builtin_reads

    async def _resolve(self, scope: dict, name: str) -> Tool | None:
        tool = await self.port.resolve(scope, name)
        if not tool or tool.name != name:
            return None
        context = ToolExecutionContext(
            tenant_id=scope["tenant_id"],
            business_id=scope["business_id"],
            workspace_id=scope["workspace_id"],
            actor_id=scope["actor"],
            run_id=scope["run_id"],
            source="worker",
        )
        if tool.risk == "read" and name in self.builtin_reads and name in scope["tools"]:
            decision = await self.policy.evaluate_tool(
                context, name, scope["tools"], risk=tool.risk, registry_exempt=frozenset({name})
            )
        else:
            decision = await self.policy.evaluate_tool(
                context, name, scope["tools"], risk=tool.risk
            )
        if not decision.allowed or decision.confirmation.required:
            return None
        return tool

    async def schemas(self, scope: dict) -> list[dict]:
        result = []
        for name in scope["tools"]:
            tool = await self._resolve(scope, name)
            if tool and tool.name == name:
                schema = {
                    "type": "object",
                    "properties": {"arguments": tool.parameters},
                    "required": ["arguments"],
                    "additionalProperties": False,
                }
                if tool.risk != "read":
                    schema["properties"]["operation_id"] = {"type": "string", "format": "uuid"}
                    schema["required"].append("operation_id")
                entry = {"name": name, "inputSchema": schema}
                if name in self.builtin_reads and tool.risk == "read":
                    entry["annotations"] = {"readOnlyHint": True, "destructiveHint": False}
                result.append(entry)
        return result

    async def _validate(self, scope: dict, call: Invocation) -> Tool:
        if call.name not in scope["tools"]:
            raise DomainError("tool_denied", 403)
        tool = await self._resolve(scope, call.name)
        if (
            not tool
            or tool.name != call.name
            or (tool.risk != "read") != (call.operation_id is not None)
            or not Draft202012Validator(tool.parameters).is_valid(call.arguments)
            or not await self.port.authorize(scope, tool, call.arguments)
        ):
            raise DomainError("tool_denied", 403)
        return tool

    async def approve(
        self, scope: dict, reviewed: Tool, call: Invocation, approval_id: UUID
    ) -> None:
        """Trusted approval service only. Never routed to MCP."""
        if reviewed.risk == "read" or reviewed != await self._validate(scope, call):
            raise DomainError("approval_mismatch", 403)
        async with self.engine.begin() as conn:
            if not await one(
                conn,
                """
                INSERT INTO codex_gateway_operations(tenant_id,operation_id,correlation_id,
                    digest,approval_id,state)
                SELECT tenant_id,:op,correlation_id,:digest,:approval,'approved'
                FROM codex_sandbox_runs WHERE correlation_id=:id AND tenant_id=:tenant
                AND status='running' ON CONFLICT DO NOTHING RETURNING state
            """,
                tenant=scope["tenant_id"],
                op=call.operation_id,
                id=scope["correlation_id"],
                digest=digest(scope["correlation_id"], reviewed, call),
                approval=approval_id,
            ):
                raise DomainError("approval_conflict", 409)

    async def reconcile(
        self, tenant: str, operation: UUID, approval: UUID, outcome: Literal["completed", "failed"]
    ) -> None:
        """Only after independent confirmation by the trusted business adapter."""
        if outcome not in {"completed", "failed"}:
            raise DomainError("invalid_receipt", 409)
        async with self.engine.begin() as conn:
            await execute(
                conn,
                """UPDATE codex_gateway_operations SET state=:state,
                updated_at=clock_timestamp() WHERE tenant_id=:tenant AND operation_id=:op
                AND approval_id=:approval AND state='unknown'
            """,
                tenant=tenant,
                op=operation,
                approval=approval,
                state=outcome,
            )

    async def invoke(self, token: str, call: Invocation) -> str:
        scope = await self.authority.check(token, "mcp")
        async with asyncio.timeout(remaining(scope)):
            tool = await self._validate(scope, call)
            if tool.risk == "read":
                await self.authority.check(token, "mcp")
                result = await self.port.dispatch(scope, tool, call)
            else:
                result = await self._write(scope, token, tool, call)
            await self.authority.check(token, "mcp")
            return result

    async def _write(self, scope: dict, token: str, tool: Tool, call: Invocation) -> str:
        tenant = scope["tenant_id"]
        async with self.engine.begin() as conn:
            row = await one(
                conn,
                """SELECT state,approval_id FROM codex_gateway_operations
                WHERE tenant_id=:tenant AND operation_id=:op AND correlation_id=:id
                AND digest=:digest FOR UPDATE
            """,
                tenant=tenant,
                op=call.operation_id,
                id=scope["correlation_id"],
                digest=digest(scope["correlation_id"], tool, call),
            )
            if not row:
                raise DomainError("approval_required", 403)
            if row["state"] != "approved":
                return row["state"]
            # Commit uncertainty before sending. Disconnects and crashes cannot reopen dispatch.
            await execute(
                conn,
                """UPDATE codex_gateway_operations SET state='unknown',
                updated_at=clock_timestamp() WHERE approval_id=:approval
            """,
                approval=row["approval_id"],
            )
        if tool != await self._validate(scope, call):
            raise DomainError("tool_denied", 403)
        await self.authority.check(token, "mcp")
        outcome = await self.port.dispatch(scope, tool, call)
        if outcome not in {"completed", "failed"}:
            return "unknown"
        await self.reconcile(tenant, call.operation_id, row["approval_id"], outcome)
        return outcome
