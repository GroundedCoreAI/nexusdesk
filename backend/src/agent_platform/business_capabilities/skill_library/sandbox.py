"""Only the approved offline cents calculation crosses the SDK boundary."""

import ast
import asyncio
import hashlib
import json
import sys
import time
from typing import Annotated
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from agent_platform.core_platform.agent_execution.events.step_context import current_round, deadline
from agent_platform.core_platform.agent_runtime import execution_steps as steps
from agent_platform.core_platform.authorization.bindings import has_live_action, restore_binding
from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.platform_services.integrations.business_tools.registry import (
    BuiltinToolHandler,
)
from agent_platform.core_platform.platform_services.integrations.sandbox.jobs import Jobs
from agent_platform.core_platform.platform_services.integrations.sandbox.opensandbox_client import (
    OpenSandboxClient,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.core_platform.platform_services.storage.objects import S3Archive
from agent_platform.extension_contracts import BusinessScope, ToolDefinition, ToolExecutionResult

from .importing import PackageRejected, inspect_package_files
from .service import _package_key


class Calculation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Annotated[StrictInt, Field(ge=0, le=1000000)]] = Field(min_length=1, max_length=32)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    revision: StrictInt = Field(gt=0, le=2147483647)
    digest: str = Field(pattern="^sha256:[a-f0-9]{64}$")
    input: Calculation


def fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def verify(data: bytes, digest: str) -> bytes:
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("digest")
    info, files = inspect_package_files(data)
    script = files.get("scripts/main.py")
    if info.entrypoint != "scripts/main.py" or not script or len(script) > 65536:
        raise ValueError("entrypoint")
    for node in ast.walk(ast.parse(script)):
        if isinstance(node, ast.Import):
            modules = [item.name for item in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
            if node.level:
                raise ValueError("relative import")
        else:
            continue
        if any(name.split(".")[0] not in sys.stdlib_module_names for name in modules):
            raise ValueError("dependency")
    return script


class SkillSandbox:
    def __init__(self, engine, settings):
        self.engine = engine
        self.settings = settings
        self._jobs = None

    @property
    def jobs(self) -> Jobs:
        if self._jobs is None:
            self._jobs = Jobs(self.engine, OpenSandboxClient(self.settings))
        return self._jobs

    def _matching_approvals(self, scope: BusinessScope, actor: str, origin: str) -> list[dict]:
        target = {
            "tenant": scope.tenant_id,
            "business": scope.business_id,
            "workspace": scope.workspace_id,
            "actor": actor,
            "origin": origin,
            "image": self.settings.opensandbox_image,
            "access_profile": "docker-server-proxy-v1",
            "qualification": self.settings.opensandbox_qualification,
            "endpoint": self.settings.opensandbox_endpoint,
        }
        if self.settings.skill_sandbox_backend != "opensandbox" or not all(target.values()):
            return []
        return [
            g
            for g in self.settings.skill_sandbox_approvals
            if all(g.get(k) == v for k, v in target.items())
        ]

    def grants(self, origin: steps.Origin, agent: dict | None) -> list[dict]:
        scope = BusinessScope(
            tenant_id=origin.tenant_id,
            business_id=origin.business_id,
            workspace_id=origin.workspace_id,
        )
        matches = self._matching_approvals(scope, origin.actor, origin.origin)
        if agent is None:
            return matches
        return [
            g
            for g in matches
            if g.get("agent_id") == str(agent["id"]) and g.get("agent_version") == agent["version"]
        ]

    def approved_actor(self, scope: BusinessScope, actor: str) -> bool:
        """Limit new calculation grants to an explicitly reviewed live-run user."""
        required = ("agent_id", "agent_version", "skill", "revision", "digest")
        return any(
            all(g.get(k) for k in required)
            for g in self._matching_approvals(scope, actor, "live_run")
        )

    async def submit(
        self, origin: steps.Origin, body: Submission, identity, run: dict | None = None
    ) -> dict:
        agent = run["config"]["agent"] if run else None

        async def resolve():
            if not any(
                g.get("skill") == origin.resource
                and g.get("revision") == body.revision
                and g.get("digest") == body.digest
                for g in self.grants(origin, agent)
            ):
                raise DomainError("sandbox_approval_required", 403)
            async with self.engine.connect() as conn:
                if not await has_live_action(conn, identity, "skill.test"):
                    raise DomainError("sandbox_permission_required", 403)
                if run:
                    grant = await GrantRepository(self.engine).evaluate(
                        identity, "tool:skill.calculate", "v1", conn
                    )
                    if (
                        not grant.allowed
                        or not grant.resource_enabled
                        or identity.required_action not in grant.permissions
                    ):
                        raise DomainError("sandbox_grant_revoked", 403)
                    if not await one(
                        conn,
                        """SELECT 1 FROM runtime_runs WHERE id=:id AND owner=:owner
                        AND lease_epoch=:epoch AND lease_until>now() AND status='running'
                        AND NOT cancel_requested AND authorization_owner_id=:actor""",
                        id=run["id"],
                        owner=run["owner"],
                        epoch=run["lease_epoch"],
                        actor=origin.actor,
                    ):
                        raise DomainError("sandbox_lease_lost", 409)
                row = await one(
                    conn,
                    """SELECT p.s3_bucket,p.s3_key,p.size_bytes,
                    CASE WHEN :live THEN v.definition ELSE s.draft_definition END AS definition
                    FROM skills s LEFT JOIN skill_versions v ON v.skill_id=s.id AND v.version=:revision
                    AND v.tenant_id=s.tenant_id AND v.business_id=s.business_id AND v.workspace_id=s.workspace_id
                    JOIN skill_packages p ON p.id=CASE WHEN :live THEN v.package_id ELSE s.draft_package_id END
                    AND p.skill_id=s.id AND p.tenant_id=s.tenant_id AND p.business_id=s.business_id AND p.workspace_id=s.workspace_id
                    WHERE s.tenant_id=:tenant_id AND s.business_id=:business_id AND s.workspace_id=:workspace_id
                    AND s.skill_key=:resource AND s.status<>'archived' AND p.digest=:digest
                    AND ((:live AND s.status='published' AND v.version<=s.published_version)
                      OR (NOT :live AND s.draft_revision=:revision))""",
                    **vars(origin),
                    revision=body.revision,
                    digest=body.digest,
                    live=bool(run),
                )
                if not row:
                    raise DomainError("sandbox_pin_changed", 409)
                return row

        row = await resolve()
        jobs = self.jobs
        scope = BusinessScope(
            tenant_id=origin.tenant_id,
            business_id=origin.business_id,
            workspace_id=origin.workspace_id,
        )
        key = _package_key(origin.tenant_id, scope, origin.resource, body.digest)
        if (
            row["s3_key"] != key
            or not row["s3_bucket"]
            or not 0 < row["size_bytes"] <= self.settings.skill_package_bytes
        ):
            raise DomainError("sandbox_package_invalid", 422)
        try:
            data = await S3Archive(self.settings, profile="skill").get(
                key, max_bytes=row["size_bytes"], expected_bucket=row["s3_bucket"]
            )
            if len(data) != row["size_bytes"]:
                raise ValueError("size")
            script = await asyncio.to_thread(verify, data, body.digest)
        except (PackageRejected, SyntaxError, ValueError, RecursionError):
            raise DomainError("sandbox_package_invalid", 422) from None

        async def check():
            if await resolve() != row:
                raise DomainError("sandbox_pin_changed", 409)

        await check()
        end = min(deadline.get(), time.monotonic() + self.settings.skill_test_timeout_seconds)
        if end - time.monotonic() <= 5:
            raise DomainError("sandbox_deadline", 409)
        pins = {
            "revision": body.revision,
            "digest": body.digest,
            "definition_digest": fingerprint(row["definition"]),
            "fingerprint": fingerprint([body.model_dump(), origin.resource, jobs.client.image]),
            "run_id": run["id"] if run else None,
            "epoch": run["lease_epoch"] if run else None,
            "round": current_round.get(),
            "tool_index": steps.branch.get(),
        }
        job, new = await jobs.reserve(origin, body.request_id, pins)
        if not new and run:
            if job["epoch"] != run["lease_epoch"] or job["status"] != "succeeded":
                raise DomainError("sandbox_replay_denied", 409)
            await check()
        if new:
            if run:
                job = await jobs.run(job, script, body.input.items, check, end)
                await check()
                if not job or time.monotonic() >= end:
                    raise DomainError("sandbox_deadline", 409)
            else:
                jobs.schedule(job, script, body.input.items, check, end)
        return job

    def handler(self, row: dict) -> BuiltinToolHandler | None:
        agent = row["config"].get("agent")
        if (
            not agent
            or not self.settings.skill_sandbox_approvals
            or not row.get("authorization_owner_id")
            or not row.get("authorization_binding")
            or agent["config"].get("engine", {}).get("engine_id", "react") != "react"
            or any(t["spec"]["name"] == "sandbox_calculate" for t in agent.get("tools", []))
        ):
            return None
        origin = steps.Origin.run(row)
        grants = self.grants(origin, agent)
        if len(grants) != 1:
            return None
        grant = grants[0]
        pin = agent.get("sandbox_pin")
        if not isinstance(pin, dict) or any(
            pin.get(key) != grant.get(key) for key in ("skill", "revision", "digest")
        ):
            return None
        if not all(
            grant.get(k)
            for k in ("skill", "revision", "digest", "qualification", "image", "endpoint")
        ):
            return None

        async def calculate(request):
            spec = Submission(
                request_id=uuid5(origin.origin_id, f"{current_round.get()}:{steps.branch.get()}"),
                revision=grant["revision"],
                digest=grant["digest"],
                input=request.arguments,
            )
            target = steps.Origin(
                origin.tenant_id,
                origin.business_id,
                origin.workspace_id,
                "live_run",
                origin.origin_id,
                origin.actor,
                grant["skill"],
            )
            job = await self.submit(target, spec, restore_binding(row), row)
            if job["status"] != "succeeded":
                return ToolExecutionResult(status="failed", error_code="sandbox_failed")
            return ToolExecutionResult(status="succeeded", data={"total_cents": job["total_cents"]})

        return BuiltinToolHandler(
            ToolDefinition(
                name="sandbox_calculate",
                description="Sum reviewed synthetic order lines in cents.",
                parameters=Calculation.model_json_schema(),
                capability="skill-library",
                risk="read",
                required_permissions=frozenset({"skill.test"}),
            ),
            calculate,
        )
