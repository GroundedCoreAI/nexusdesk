"""Atomic workspace fixture installer. See scripts/fixtures/workspace_cli_cases.zh-CN.md."""

import json
from contextlib import nullcontext
from pathlib import Path
from uuid import UUID, uuid4, uuid5

from agent_platform.applications.platform_runtime.runtime_composition import (
    _codex_adapters,
    _execution_adapter_registry,
)
from agent_platform.business_capabilities.agent_config import teams
from agent_platform.business_capabilities.agent_config.service import (
    AgentDraft,
    AgentProfilePatch,
    AgentService,
)
from agent_platform.core_platform.platform_services.model_gateway.catalog import Catalog
from agent_platform.core_platform.platform_services.persistence.store import (
    audit,
    execute,
    many,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    TenantScopeService,
)
from agent_platform.core_platform.tool_gateway.registry import ToolRegistry

ACTOR = "seed:workspace-cli-v1"
PENDING = {"version": "unconfigured", "protocol": "cli_exec"}
FIXTURE = Path(__file__).with_name("workspace_cli_cases.json")


class Conflict(Exception):
    pass


def load():
    data = json.loads(FIXTURE.read_text(encoding="utf8"))
    people = {p["id"]: p for p in data["employees"]}
    groups = {t["id"]: t["draft"] for t in data["teams"]}
    cases = {c["case_id"]: c for c in data["cases"]}
    if (len(people), len(groups), len(cases), data["version"]) != (12, 5, 8, 1):
        raise Conflict("Unexpected fixture counts or version")
    for p in people.values():
        AgentProfilePatch(**p["profile"])
        if p["engine"] != {"engine_id": "codex", "protocol_id": "cli_exec"}:
            raise Conflict("Expected Codex CLI")
    for t in groups.values():
        teams.TeamDraft(**t)
        if not all(m["agent_id"] in people for m in t["members"]):
            raise Conflict("Unknown member")
    for c in cases.values():
        task = teams.TeamTaskInput(id=uuid4(), **c["task"])
        members = {m["agent_id"] for m in groups[c["team_id"]]["members"]}
        if any(str(a.agent_id) not in members for a in task.assignments):
            raise Conflict("Unknown assignee")
    return people, groups, cases


class Transaction:
    """Join service calls to a single outer transaction."""

    def __init__(self, c):
        self.connection = c

    def begin(self):
        return nullcontext(self.connection)

    connect = begin


def service(c, settings):
    engine = Transaction(c)
    registry = _execution_adapter_registry()
    for descriptor, factory in _codex_adapters(settings, None):
        registry.register(descriptor, factory)
    return AgentService(
        engine, ToolRegistry(engine, settings, []), Catalog(engine, settings), registry
    )


def draft(p, codex):
    return AgentDraft(
        name=p["name"],
        description=p["profile"]["job_description"],
        is_example=True,
        config={
            "system_prompt": p["system_prompt"],
            "engine": {**p["engine"], "adapter_version": "v1"},
            "codex": {**codex, "session_mode": "ephemeral"},
            "react": None,
            "memory_enabled": False,
            "memory_write": False,
            "summary_enabled": False,
        },
    )


async def template_config(c, scope, template):
    row = await one(
        c,
        """SELECT v.config FROM agents a JOIN agent_versions v
        ON v.agent_id=a.id AND v.version=a.published_version
        WHERE a.id=:id AND a.tenant_id=:tenant AND a.business_id=:business
        AND a.workspace_id=:workspace AND NOT a.archived AND a.work_enabled FOR SHARE OF a""",
        id=template,
        **teams.scope_params(scope),
    )
    if not row or teams.execution_protocol(row["config"]) != "cli_exec":
        raise Conflict("Template must be a published, enabled Codex CLI employee in this workspace")
    return row["config"]["codex"]


async def employee(c, svc, scope, p, codex, cleanup):
    tenant = scope.tenant_id
    profile = AgentProfilePatch(**p["profile"])
    rows = await many(
        c,
        """SELECT a.* FROM agents a LEFT JOIN agent_profiles p ON p.agent_id=a.id
       WHERE a.tenant_id=:tenant AND (p.employee_no=:number OR
       (a.business_id=:business AND a.workspace_id=:workspace AND a.name=:name))
       FOR UPDATE OF a""",
        number=profile.employee_no,
        name=p["name"],
        **teams.scope_params(scope),
    )
    conflict = Conflict(f"Employee conflict: {profile.employee_no}")
    if not rows:
        if cleanup:
            return None, False
        row = await svc.create(tenant, ACTOR, draft(p, codex))
        await svc.update_profile(tenant, ACTOR, row["id"], profile)
        await svc.publish(tenant, ACTOR, row["id"], row["draft_revision"])
        return row["id"], True
    row = rows[0]
    pending = row["published_version"] is None
    if (
        len(rows) != 1
        or row["created_by"] != ACTOR
        or row["workspace_id"] != scope.workspace_id
        or row["business_id"] != scope.business_id
        or not row["is_example"]
        or row["archived"]
        or not row["work_enabled"]
        or row["published_version"] not in (None, 1)
        or teams.execution_protocol(row["draft"]) != "cli_exec"
    ):
        raise conflict
    # Only our own first configuration may account for a second revision.
    if row["draft_revision"] != 1 and (
        pending
        or row["draft_revision"] != 2
        or not await one(
            c,
            """SELECT 1 FROM audit_records WHERE tenant_id=:tenant AND actor=:actor
            AND resource=:resource AND action='agent.updated' AND details->>'revision'='2'""",
            tenant=tenant,
            actor=ACTOR,
            resource=str(row["id"]),
        )
    ):
        raise conflict
    stored = await one(
        c, "SELECT * FROM agent_profiles WHERE agent_id=:id FOR UPDATE", id=row["id"]
    )
    body = draft(p, PENDING if pending else row["draft"]["codex"] if cleanup else codex)
    versions = await svc.versions(tenant, row["id"])
    if (
        not stored
        or any(stored[k] != v for k, v in profile.model_dump().items())
        or any(row[k] != v for k, v in body.model_dump(exclude={"config"}).items())
        or row["draft"] != body.config.model_dump(mode="json")
        or len(versions) != (0 if pending else 1)
        or (not pending and versions[0]["config"] != row["draft"])
    ):
        raise conflict
    if pending and not cleanup:
        updated = await svc.update(tenant, ACTOR, row["id"], draft(p, codex), row["draft_revision"])
        await svc.publish(tenant, ACTOR, row["id"], updated["draft_revision"])
    return row["id"], False


def mapped_team(t, ids):
    return teams.TeamDraft.model_validate(
        {
            **t,
            "owner_agent_id": ids[t["owner_agent_id"]],
            "default_agent_id": ids[t["default_agent_id"]],
            "members": [{**m, "agent_id": ids[m["agent_id"]]} for m in t["members"]],
        }
    )


async def group(c, scope, t, ids, cleanup):
    rows = await many(
        c,
        """SELECT * FROM ai_teams WHERE tenant_id=:tenant
        AND business_id=:business AND workspace_id=:workspace
        AND (identifier=:key OR name=:name) FOR UPDATE""",
        key=t["identifier"],
        name=t["name"],
        **teams.scope_params(scope),
    )
    if not rows and cleanup:
        return None, False
    conflict = Conflict(f"Team conflict: {t['identifier']}")
    if any(not ids[m["agent_id"]] for m in t["members"]):
        raise conflict
    body = mapped_team(t, ids)
    if not rows:
        saved = await teams.save_team(c, scope, ACTOR, body)
        return saved["id"], True
    row = rows[0]
    members = await many(
        c,
        """SELECT agent_id,role,responsibility FROM ai_team_members
        WHERE team_id=:id ORDER BY position FOR UPDATE""",
        id=row["id"],
    )
    expected = body.model_dump(exclude={"members"})
    if (
        len(rows) != 1
        or row["created_by"] != ACTOR
        or row["revision"] != 1
        or any(row[k] != v for k, v in expected.items())
        or members != [m.model_dump() for m in body.members]
    ):
        raise conflict
    return row["id"], False


async def remove(c, svc, scope, agents, groups):
    for tid in groups:
        if await one(c, "SELECT id FROM ai_team_tasks WHERE team_id=:id LIMIT 1", id=tid):
            raise Conflict("Team has task history; cleanup refused")
        await execute(
            c, "DELETE FROM ai_teams WHERE id=:id AND created_by=:actor", id=tid, actor=ACTOR
        )
        await audit(c, scope.tenant_id, ACTOR, "ai_team.deleted", tid)
    for aid in agents:
        if await one(c, "SELECT id FROM runtime_conversations WHERE agent_id=:id LIMIT 1", id=aid):
            raise Conflict("Employee has conversations; cleanup refused")
        current = await one(c, "SELECT draft_revision FROM agents WHERE id=:id", id=aid)
        row = await svc.archive(scope.tenant_id, ACTOR, aid, True, current["draft_revision"])
        await svc.delete(scope.tenant_id, ACTOR, aid, row["draft_revision"])


async def install(
    c, settings, scope, *, template=None, codex=None, cleanup=False, existing_only=False
):
    people, groups, _ = load()
    if (
        scope.tenant_id != settings.tenant_id
        or not scope.workspace_id
        or scope.business_id != "customer-service"
    ):
        raise Conflict("Unexpected scope")
    token = bind_scope(scope)
    try:
        await execute(
            c, "SELECT pg_advisory_xact_lock(hashtext(:key))", key=ACTOR + scope.tenant_id
        )
        if cleanup:
            await execute(c, "SELECT pg_advisory_xact_lock(71432019)")
        await TenantScopeService(Transaction(c)).validate(scope)
        svc = service(c, settings)
        if not cleanup:
            if template:
                codex = await template_config(c, scope, template)
            if not codex or codex.get("protocol", "cli_exec") != "cli_exec":
                raise Conflict("A Codex CLI template or credential reference is required")
            if (
                scope.tenant_id not in settings.codex_trusted_tenants
                or codex["version"] not in settings.codex_allowed_versions
            ):
                raise Conflict("Codex tenant or CLI version not enabled")
            config = draft(next(iter(people.values())), codex).config
            svc.validate_execution(config)
            await svc.validate_model(scope.tenant_id, config, c)
            await svc.validate_codex_credential(
                scope.tenant_id, config, c, workspace_id=scope.workspace_id
            )
        if existing_only:
            counts = await one(
                c,
                """SELECT
              (SELECT count(*) FROM agents WHERE tenant_id=:tenant AND business_id=:business
               AND workspace_id=:workspace AND created_by=:actor) AS employees,
              (SELECT count(*) FROM ai_teams WHERE tenant_id=:tenant AND business_id=:business
               AND workspace_id=:workspace AND created_by=:actor) AS groups_count""",
                **teams.scope_params(scope),
                actor=ACTOR,
            )
            if counts["employees"] != len(people) or counts["groups_count"] != len(groups):
                raise Conflict("Incomplete installation")
        ids = {}
        tids = {}
        created_agents = created_teams = 0
        for key, p in people.items():
            ids[key], new = await employee(c, svc, scope, p, codex, cleanup)
            created_agents += new
        for key, t in groups.items():
            tids[key], new = await group(c, scope, t, ids, cleanup)
            created_teams += new
        agents = [v for v in ids.values() if v]
        found = [v for v in tids.values() if v]
        # An edited name AND identifier would evade both normal lookup keys.
        owned = await many(
            c,
            """SELECT id FROM agents WHERE created_by=:actor
            AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
            UNION ALL SELECT id FROM ai_teams WHERE created_by=:actor
            AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace""",
            actor=ACTOR,
            **teams.scope_params(scope),
        )
        if {row["id"] for row in owned} != set(agents + found):
            raise Conflict("Renamed or unexpected demo record; no changes committed")
        if existing_only and (created_agents or created_teams):
            raise Conflict("Demo records removed; automatic restoration refused")
        if cleanup:
            await remove(c, svc, scope, agents, found)
        if not cleanup:
            await execute(
                c,
                """UPDATE workspace_demo_installations SET state='published'
                WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
                AND state='drafts'""",
                **teams.scope_params(scope),
            )
        return {
            "employees": len(agents),
            "teams": len(found),
            "new_employees": created_agents,
            "new_teams": created_teams,
        }
    finally:
        reset_scope(token)


def examples(detail):
    """Map curated assignments to actual member IDs only on pristine example teams."""
    if detail.get("created_by") != ACTOR or detail["revision"] != 1:
        return []
    people, groups, cases = load()
    for key, t in groups.items():
        if detail["identifier"] != t["identifier"]:
            continue
        members = detail["members"]
        if [m["name"] for m in members] != [people[m["agent_id"]]["name"] for m in t["members"]]:
            return []
        mapping = {
            m["agent_id"]: actual["agent_id"]
            for m, actual in zip(t["members"], members, strict=True)
        }
        return [
            {
                "case_id": case_id,
                **case["task"],
                "assignments": [
                    {**a, "agent_id": mapping[a["agent_id"]]} for a in case["task"]["assignments"]
                ],
            }
            for case_id, case in cases.items()
            if case["team_id"] == key
        ]
    return []


async def dispatch(client, case_id, batch, apply):
    """Submit via the authenticated API so worker health and authorization still apply."""
    people, groups, cases = load()
    case = cases[case_id]
    t = groups[case["team_id"]]
    records = (await client.get("ai-teams")).raise_for_status().json()
    match = next(
        (r for r in records if r["identifier"] == t["identifier"] and r["created_by"] == ACTOR),
        None,
    )
    if not match:
        raise Conflict("Demo team not installed in this scope")
    team_id = UUID(match["id"])
    path = f"ai-teams/{team_id}"
    detail = (await client.get(path)).raise_for_status().json()
    members = detail["members"]
    if (
        detail["revision"] != 1
        or detail["created_by"] != ACTOR
        or [m["name"] for m in members] != [people[m["agent_id"]]["name"] for m in t["members"]]
    ):
        raise Conflict("Team changed since initialization")
    mapping = {
        m["agent_id"]: actual["agent_id"] for m, actual in zip(t["members"], members, strict=True)
    }
    expected = mapped_team(t, mapping).model_dump(mode="json")
    actual = {k: detail[k] for k in expected}
    actual["members"] = [{k: m[k] for k in ("agent_id", "role", "responsibility")} for m in members]
    if actual != expected:
        raise Conflict("Team definition changed")
    task = case["task"]
    for m in [detail, *members]:
        if not m["executor_eligible"] or m["engine_label"] != "Codex CLI":
            raise Conflict(m["executor_block_reason"] or "Codex CLI required")
    task_id = uuid5(team_id, f"{case_id}:{batch}")
    body = teams.TeamTaskInput(
        id=task_id,
        team_revision=detail["revision"],
        **{
            **task,
            "assignments": [{**a, "agent_id": mapping[a["agent_id"]]} for a in task["assignments"]],
        },
    )
    result = {"case": case_id, "team": str(team_id), "task": str(task_id), "submitted": False}
    if apply:
        saved = (
            (await client.post(path + "/tasks", json=body.model_dump(mode="json")))
            .raise_for_status()
            .json()
        )
        result.update(submitted=True, status=saved["status"])
    return result
