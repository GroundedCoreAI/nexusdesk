"""Single-turn rehearsals. Only the synthetic fixture can answer a tool call."""

import asyncio
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from agent_platform.core_platform.agent_runtime import execution_steps as steps
from agent_platform.core_platform.agent_runtime.engine import RuntimeEngine
from agent_platform.core_platform.platform_services.persistence.store import DomainError, audit
from agent_platform.core_platform.platform_services.tenant_isolation.context import current_scope
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope

from .models import ReleaseSnapshot
from .releases import snapshot_digest
from .runtime import _tool_name, authorized_tool_names
from .simulation_fixtures import FIXTURES, Scenario


class SimulationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int | None = Field(None, ge=1, le=2147483647)
    digest: str = Field(pattern="^sha256:[a-f0-9]{64}$")
    scenario: Scenario
    mode: Literal["scripted", "gateway"] = "scripted"
    consent: bool = False


PROMPT = "Rehearse the single supplied synthetic operation. Use only the fixture tool once."


def scenarios(release, agent, user):
    if release.team or agent["config"].get("engine", {}).get("engine_id", "react") != "react":
        return {}
    allowed = set(authorized_tool_names(release.model_dump(mode="json")))
    bound = set(agent["config"].get("tool_names", []))
    result = {}
    for skill in release.skills:
        if not skill.enabled:
            continue
        if skill.type == "knowledge" and "knowledge_search" in allowed:
            result.setdefault("knowledge-v1", skill.key)
        elif skill.type == "handoff":
            result.setdefault("handoff-v1", skill.key)
        elif (
            skill.type in {"query", "action"} and _tool_name(skill.model_dump()) in allowed & bound
        ):
            kind = "ticket-v1" if skill.write_operation or skill.type == "action" else "lookup-v1"
            result.setdefault(kind, skill.key)
    return {
        scenario: key for scenario, key in result.items() if user.can(FIXTURES[scenario].permission)
    }


async def snapshot(service, scope, key, version, user):
    if version is None and not user.can("application.manage"):
        raise DomainError("RESOURCE_UNAVAILABLE", 404)
    tenant = scope.tenant_id
    releases = service._release_service()
    async with service.engine.connect() as conn:
        app = await service._row(conn, tenant, scope, key=key)
        if version is None:
            release = await releases.build_snapshot(conn, tenant, key, scope=scope)
        else:
            row = await releases.get_version(tenant, key, version, scope=scope)
            release = ReleaseSnapshot.model_validate(row["config"])
        # Agent.snapshot resolves current tools and renders employee instructions.
        # Rehearsals only need the pinned version, never those live dependencies.
        config = await conn.scalar(
            text("""
            SELECT v.config FROM agents a JOIN agent_versions v ON v.agent_id=a.id
            WHERE a.tenant_id=:tenant AND a.business_id=:business AND a.workspace_id=:workspace
              AND a.id=:id AND v.version=:version AND NOT a.archived"""),
            {
                "tenant": tenant,
                "business": scope.business_id,
                "workspace": scope.workspace_id,
                "id": release.agent.id,
                "version": release.agent.version,
            },
        )
        if not config:
            raise DomainError("agent_not_published", 409)
        agent = {"config": {**config, "system_prompt": PROMPT}, "tools": []}
    return (
        str(app["id"]),
        agent,
        {
            "version": version,
            "digest": snapshot_digest(release),
            "scenarios": scenarios(release, agent, user),
        },
    )


def model(factory, agent, user, origin, body, schemas):
    if body.mode == "scripted":
        return FIXTURES[body.scenario]
    cfg = agent["config"]
    target = {
        "tenant": origin.tenant_id,
        "business": origin.business_id,
        "workspace": origin.workspace_id,
        "actor": origin.actor,
        "digest": body.digest,
        "version": body.version,
        "application": origin.resource.split("|")[0],
        "profile": str(cfg.get("model_profile_id")),
        "profile_version": cfg.get("model_profile_version"),
    }
    if not (
        body.consent
        and user.can("model.invoke")
        and cfg.get("model_profile_id")
        and cfg.get("model_profile_version")
        and factory.settings.tenant_id == origin.tenant_id
        and any(
            all(k in grant and grant[k] == v for k, v in target.items())
            and grant.get("max_calls") == 2
            for grant in factory.settings.simulation_gateway_approvals
        )
    ):
        raise DomainError("simulation_gateway_denied", 403)
    return factory.bound_model(agent, schemas)


class SimulationModel:
    """Recheck gateway approval before each round and keep invocation in the request task."""

    def __init__(self, factory, agent, user, origin, body, schemas):
        self.inputs = (factory, agent, user, origin, body, schemas)

    async def ainvoke(self, messages):
        return await model(*self.inputs).ainvoke(messages)


async def simulate(service, scope, key, user, body):
    if not user.can(FIXTURES[body.scenario].permission):
        raise DomainError("RESOURCE_UNAVAILABLE", 404)
    app, agent, meta = await snapshot(service, scope, key, body.version, user)
    if meta["digest"] != body.digest:
        raise DomainError("simulation_snapshot_changed", 409)
    rid = uuid4()
    resource = "|".join((app, str(body.version or 0), body.digest, body.scenario, body.mode))
    origin = steps.Origin(
        user.tenant,
        scope.business_id,
        scope.workspace_id,
        "simulation",
        rid,
        user.user_id or user.actor,
        resource,
    )
    if persisted_scope(user.tenant, current_scope()) != scope:
        raise DomainError("simulation_scope_mismatch", 403)

    async def write(kind, data, index=None):
        if kind == "model.delta":
            return
        async with service.engine.begin() as conn:
            await steps.write_step(conn, origin, kind, data, index=index)

    async def record(kind, number, index=None):
        await write(kind, {"round": number}, index)

    async def emit(kind, data):
        if kind == "tool.completed" and data.get("ok"):
            await write("simulation." + effect, {"round": data["round"]}, steps.branch.get())
        await write(kind, data, steps.branch.get() if kind.startswith("tool.") else None)

    fixture = FIXTURES[body.scenario]
    effect = fixture.effect
    mocks = fixture.tools()
    status = "blocked"
    reason = "fixture_unavailable"
    answer = None
    effects = []
    await write("simulation.started", {"mode": body.mode})
    token = steps.recorder.set(record)
    try:
        if body.scenario in meta["scenarios"]:
            factory = service.preview_runner
            effective = factory.effective(agent)
            settings = effective.model_copy(
                update={
                    "system_prompt": PROMPT,
                    "max_model_rounds": min(2, effective.max_model_rounds),
                    "max_tool_calls": 1,
                }
            )
            engine = RuntimeEngine(
                SimulationModel(factory, agent, user, origin, body, mocks.schemas),
                mocks,
                settings,
                trace_tool_arguments=False,
            )
            async with asyncio.timeout(30):
                result, _, _ = await engine.run(f"{fixture.name} {fixture.reference}", [], emit)
            if mocks.calls == [fixture.name] and not mocks.violations:
                status = "completed"
                reason = None
                effects = [effect]
                answer = str(result)[:1000]
            else:
                reason = "fixture_mismatch"
    except asyncio.CancelledError:
        status = "interrupted"
        reason = "cancelled"
        raise
    except DomainError:
        reason = "policy_denied"
    except Exception:  # noqa: BLE001 - suppress gateway and model payloads
        status = "interrupted"
        reason = "simulation_failed"
    finally:
        steps.recorder.reset(token)
        async with service.engine.begin() as conn:
            await steps.write_step(conn, origin, "simulation." + status, {"mode": body.mode})
            await audit(
                conn,
                user.tenant,
                origin.actor,
                "simulation." + status,
                app,
                simulation_id=rid,
                fixture=body.scenario,
                digest=body.digest,
                version=body.version,
                mode=body.mode,
                count=len(effects),
                status=status,
            )
    return {
        **meta,
        "simulation_id": rid,
        "steps_url": f"/service-apps/{key}/simulations/{rid}/steps",
        "mode": body.mode,
        "scenario": body.scenario,
        "status": status,
        "reason": reason,
        "effects": effects,
        "fixture_result": fixture.result if effects else None,
        "response": answer,
    }


async def replay(service, scope, key, user, rid: UUID, after, limit, watermark):
    actor = user.user_id or user.actor
    async with service.engine.begin() as conn:
        app = await service._row(conn, user.tenant, scope, key=key)
        resource = await conn.scalar(
            text("""SELECT resource FROM execution_step_streams
            WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
            AND origin='simulation' AND origin_id=:rid AND actor=:actor"""),
            {
                "tenant": user.tenant,
                "business": scope.business_id,
                "workspace": scope.workspace_id,
                "rid": rid,
                "actor": actor,
            },
        )
        if not resource or not resource.startswith(str(app["id"]) + "|"):
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        _, version, digest, scenario, mode = resource.split("|")
        if mode != "scripted" and not user.can("application.run"):
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        if scenario not in FIXTURES or not user.can(FIXTURES[scenario].permission):
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        if version == "0" and not user.can("application.manage"):
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        origin = steps.Origin(
            user.tenant, scope.business_id, scope.workspace_id, "simulation", rid, actor, resource
        )
        return {
            **await steps.page(conn, origin, after, limit, watermark),
            "version": int(version) or None,
            "digest": digest,
            "scenario": scenario,
            "mode": mode,
        }
