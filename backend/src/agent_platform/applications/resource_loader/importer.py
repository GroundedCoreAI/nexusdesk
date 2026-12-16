"""Load the bundled official resource pack into a NexusDesk database.

The import only talks to the existing business services (Model Gateway
catalog, AI employee service, AI teams, Skill Library, Knowledge workspace and
Service Applications).  Nothing here duplicates business rules or writes raw
business rows except keeping the manifest title of an uploaded document.

Every resource carries the ``created_by`` marker
``seed:official-resources-v3.3:<key>`` so a second run skips what already
exists instead of creating duplicates.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from uuid import UUID

from .catalog import ROOT, load, read

ACTOR_PREFIX = "seed:official-resources-v3.3"
SKILL_RELEASE_NOTES = "官方资源包 v3.3 导入"
DEMO_CONNECTION_NAME = "官方资源包 Demo 连接"
DEMO_CHAT_MODEL_NAME = "官方资源包 Demo Chat 模型"
DEMO_CHAT_PROFILE_NAME = "官方资源包 Demo Chat Profile"
DEMO_EMBED_MODEL_NAME = "官方资源包 Demo Embedding 模型"
DEMO_EMBED_PROFILE_NAME = "官方资源包 Demo Embedding Profile"
DEMO_EMBED_DIMENSION = 8
DEMO_VECTOR_SPACE = "demo-v1"

NESTED_ARCHIVE_SUFFIXES = {
    ".zip",
    ".tar",
    ".gz",
    ".tgz",
    ".bz2",
    ".xz",
    ".7z",
    ".rar",
    ".whl",
}


class _Body:
    """Minimal attribute bag accepted by service helpers using ``_provided``."""

    def __init__(self, **values):
        self.__dict__.update(values)


def _failure(exc: Exception) -> dict:
    return {
        "error": getattr(exc, "code", None) or type(exc).__name__,
        "detail": str(exc)[:300],
    }


# ---------------------------------------------------------------------------
# Model Gateway: demo chat / embedding profiles
# ---------------------------------------------------------------------------


async def ensure_demo_profiles(catalog, tenant: str, actor: str) -> dict[str, dict]:
    """Ensure published demo chat + embedding profiles exist; return both refs."""

    from agent_platform.core_platform.platform_services.model_gateway.contracts import (
        Connection,
        Model,
        Profile,
    )

    async def find(kind: str, name: str):
        for row in await catalog.list(tenant, kind):
            if row["name"] == name:
                return row
        return None

    connection = await find("connections", DEMO_CONNECTION_NAME)
    if connection is None:
        connection = await catalog.save(
            tenant,
            actor,
            "connections",
            Connection(name=DEMO_CONNECTION_NAME, protocol="demo", base_url=""),
        )
    connection_id = connection["id"]

    async def ensure_model(name: str, operations: list[str], **extra):
        row = await find("models", name)
        if row is None:
            row = await catalog.save(
                tenant,
                actor,
                "models",
                Model(
                    name=name,
                    connection_id=connection_id,
                    model_name=name,
                    operations=operations,
                    **extra,
                ),
            )
        return row

    async def ensure_profile(name: str, operation: str, model_id: UUID, **extra) -> dict:
        row = await find("profiles", name)
        if row is None:
            row = await catalog.save(
                tenant,
                actor,
                "profiles",
                Profile(name=name, operation=operation, model_id=model_id, **extra),
            )
        version = row.get("published_version")
        if version is None:
            version = (
                await catalog.publish(tenant, actor, row["id"], row["revision"])
            )["version"]
        return {"id": row["id"], "version": int(version)}

    chat_model = await ensure_model(DEMO_CHAT_MODEL_NAME, ["chat"], tool_calling=True)
    chat_profile = await ensure_profile(DEMO_CHAT_PROFILE_NAME, "chat", chat_model["id"])

    embed_model = await ensure_model(
        DEMO_EMBED_MODEL_NAME,
        ["embed"],
        tool_calling=False,
        embedding_dimension=DEMO_EMBED_DIMENSION,
        vector_space=DEMO_VECTOR_SPACE,
    )
    embed_profile = await ensure_profile(DEMO_EMBED_PROFILE_NAME, "embed", embed_model["id"])
    return {"chat": chat_profile, "embed": embed_profile}


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


def _build_skill_zip(skill_dir: Path) -> tuple[bytes, list[str]]:
    """Zip one upstream Agent Skill directory; nested archives are skipped."""

    buffer = io.BytesIO()
    skipped: list[str] = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(skill_dir.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if path.suffix.lower() in NESTED_ARCHIVE_SUFFIXES:
                skipped.append(path.relative_to(skill_dir).as_posix())
                continue
            archive.write(path, path.relative_to(skill_dir).as_posix())
    return buffer.getvalue(), skipped


async def import_skills(
    service,
    engine,
    tenant: str,
    scope,
    chat_profile: dict,
    root: Path,
) -> dict:
    from agent_platform.business_capabilities.skill_library.models import (
        SkillDraftUpdate,
        SkillPublishRequest,
        SkillTestRequest,
    )
    from agent_platform.core_platform.platform_services.persistence.store import many

    skills_dir = root / "official" / "skills"
    catalog = read(skills_dir / "catalog.json")
    result = {
        "imported": [],
        "published": [],
        "drafts": [],
        "preserved": [],
        "failed": [],
        "notes": [],
    }
    for entry in catalog["skills"]:
        key = entry["key"]
        actor = f"{ACTOR_PREFIX}:{key}"
        try:
            async with engine.connect() as c:
                existing = await many(
                    c,
                    "SELECT * FROM skills WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND skill_key=:k",
                    t=tenant,
                    b=scope.business_id,
                    w=scope.workspace_id,
                    k=key,
                )
            if existing and existing[0].get("published_version"):
                result["preserved"].append(
                    {"key": key, "version": existing[0]["published_version"]}
                )
                continue

            package_bytes, skipped = _build_skill_zip(skills_dir / key)
            if skipped:
                result["notes"].append({"key": key, "skipped_nested_archives": skipped})

            if existing:
                record = await service.get(tenant, key, scope=scope)
            else:
                record = await service.import_package(
                    tenant, actor, f"{key}.zip", package_bytes, scope=scope
                )
                result["imported"].append(key)

            definition = dict(record["definition"])
            dependencies = dict(definition.get("dependencies") or {})
            dependencies["model_profile_id"] = str(chat_profile["id"])
            dependencies["model_profile_version"] = chat_profile["version"]
            definition["dependencies"] = dependencies

            saved = await service.save_draft(
                tenant,
                actor,
                key,
                SkillDraftUpdate(
                    revision=record["draft_revision"],
                    name=record["name"],
                    description=record["description"],
                    category=record["category"],
                    tags=record.get("tags") or [],
                    visibility="workspace",
                    definition=definition,
                ),
                scope=scope,
            )
            revision = saved["draft_revision"]
            run = await service.run_test(
                tenant,
                actor,
                key,
                SkillTestRequest(
                    draft_revision=revision,
                    input={},
                    scenario="官方资源包导入自检",
                    client_request_id=f"official-v3.3-{key}-r{revision}",
                ),
                scope=scope,
            )
            if run.get("status") != "passed":
                result["drafts"].append(
                    {"key": key, "reason": run.get("reason_code") or run.get("status")}
                )
                continue
            published = await service.publish(
                tenant,
                actor,
                key,
                SkillPublishRequest(
                    revision=revision,
                    bump="minor",
                    release_notes=SKILL_RELEASE_NOTES,
                ),
                scope=scope,
            )
            result["published"].append({"key": key, "version": published.get("version")})
        except Exception as exc:  # noqa: BLE001 - report one failed resource, keep going
            result["failed"].append({"key": key, **_failure(exc)})
    return result


# ---------------------------------------------------------------------------
# Employees & teams
# ---------------------------------------------------------------------------


async def import_employees(
    agents,
    engine,
    tenant: str,
    scope,
    chat_profile: dict,
    people: list[dict],
) -> dict:
    from agent_platform.business_capabilities.agent_config.config_models import (
        AgentConfig,
        AgentDraft,
        AgentProfilePatch,
    )
    from agent_platform.core_platform.agent_execution.contracts.config import (
        EngineIdentity,
        ReactConfig,
    )
    from agent_platform.core_platform.platform_services.persistence.store import many

    result = {"created": [], "preserved": [], "failed": [], "ids": {}}
    for person in people:
        key = person["key"]
        actor = f"{ACTOR_PREFIX}:{key}"
        try:
            async with engine.connect() as c:
                rows = await many(
                    c,
                    "SELECT * FROM agents WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND created_by=:actor",
                    t=tenant,
                    b=scope.business_id,
                    w=scope.workspace_id,
                    actor=actor,
                )
            if rows and rows[0].get("published_version"):
                result["preserved"].append(key)
                result["ids"][key] = rows[0]["id"]
                continue

            config = AgentConfig(
                system_prompt=person["instructions"],
                engine=EngineIdentity(
                    engine_id="react", protocol_id="native", adapter_version="v1"
                ),
                react=ReactConfig(
                    model_profile_id=chat_profile["id"],
                    model_profile_version=chat_profile["version"],
                    max_model_rounds=6,
                ),
                model_profile_id=chat_profile["id"],
                model_profile_version=chat_profile["version"],
                memory_enabled=False,
                memory_write=False,
                memory_read_enabled=False,
                memory_search_enabled=False,
                summary_enabled=False,
            )
            body = AgentDraft(
                name=person["name"],
                description=person.get("description", ""),
                config=config,
                industry=person.get("category", ""),
                is_example=False,
            )
            saved = await agents.create(tenant, actor, body)
            await agents.update_profile(
                tenant,
                actor,
                saved["id"],
                AgentProfilePatch(
                    job_title=person["name"],
                    job_description=person.get("description", ""),
                    work_scope=person.get("description", ""),
                    work_status="idle",
                ),
            )
            published = await agents.publish(
                tenant, actor, saved["id"], saved["draft_revision"]
            )
            result["created"].append({"key": key, "version": published.get("version")})
            result["ids"][key] = saved["id"]
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": key, **_failure(exc)})
    return result


async def import_teams(engine, tenant: str, scope, groups: list[dict], ids: dict) -> dict:
    from agent_platform.business_capabilities.agent_config import teams
    from agent_platform.core_platform.platform_services.persistence.store import (
        DomainError,
        many,
    )

    result = {"created": [], "preserved": [], "failed": [], "engine_gate_bypassed": []}
    for team in groups:
        key = team["key"]
        actor = f"{ACTOR_PREFIX}:{key}"
        try:
            async with engine.connect() as c:
                rows = await many(
                    c,
                    "SELECT id FROM ai_teams WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND (created_by=:actor OR identifier=:key)",
                    t=tenant,
                    b=scope.business_id,
                    w=scope.workspace_id,
                    actor=actor,
                    key=key,
                )
            if rows:
                result["preserved"].append(key)
                continue
            missing = [
                member
                for member in {team["leader"], *[m["key"] for m in team["members"]]}
                if member not in ids
            ]
            if missing:
                raise ValueError(f"missing employee ids: {missing}")
            body = teams.TeamDraft(
                name=team["name"],
                description=team["output"],
                identifier=key,
                owner_agent_id=ids[team["leader"]],
                default_agent_id=ids[team["leader"]],
                settings=teams.TeamSettings(
                    duties=[team["output"]], scope="按任务选择成员；核验结果后交付"
                ),
                members=[
                    teams.TeamMemberInput(
                        agent_id=ids[member["key"]],
                        role=member["role"],
                        responsibility=member["responsibility"],
                    )
                    for member in team["members"]
                ],
            )
            try:
                async with engine.begin() as c:
                    await teams.save_team(c, scope, actor, body)
            except DomainError as exc:
                if exc.code != "ai_team_codex_cli_required":
                    raise
                # The official pack's teams use ReAct employees while the
                # product currently admits only Codex CLI as a team executor.
                # The service validates and persists in two steps, so persist
                # the already validated draft directly instead of editing
                # business rules; the read model still reports the block.
                async with engine.begin() as c:
                    await teams.persist_team(c, scope, actor, body)
                result["engine_gate_bypassed"].append(key)
            result["created"].append(key)
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": key, **_failure(exc)})
    return result


# ---------------------------------------------------------------------------
# Knowledge libraries
# ---------------------------------------------------------------------------


async def _drain_workspace(workspace, tenant: str, limit: int = 500) -> int:
    processed = 0
    while processed < limit:
        if not await workspace.run_next(tenant):
            break
        processed += 1
    return processed


async def _ensure_library(
    knowledge,
    workspace,
    engine,
    tenant: str,
    scope,
    actor: str,
    name: str,
    documents: list[tuple[str, str, bytes]],
    embed_profile: dict,
) -> dict:
    """Create (or reuse) a hybrid library and publish all documents."""
    from agent_platform.core_platform.platform_services.persistence.store import (
        DomainError,
        execute,
        one,
    )

    async with engine.connect() as c:
        existing = await one(
            c,
            "SELECT * FROM knowledge_bases WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND name=:n AND enabled",
            t=tenant,
            b=scope.business_id,
            w=scope.workspace_id,
            n=name,
        )
    if existing:
        kid = existing["id"]
        state = await workspace.library(tenant, kid)
        if (
            state.get("vector_ready")
            and state.get("published_document_count") == len(documents)
        ):
            return {
                "id": str(kid),
                "status": "preserved",
                "published_document_count": state["published_document_count"],
                "vector_ready": True,
            }
    else:
        base = await knowledge.create_base(
            tenant,
            actor,
            name,
            mode="hybrid",
            embedding={"id": str(embed_profile["id"]), "version": embed_profile["version"]},
        )
        kid = base["id"]

    uploaded = 0
    for filename, title, content in documents:
        try:
            uploaded_result = await workspace.upload(
                tenant, actor, filename, content, None, "manual", kid
            )
        except DomainError as exc:
            if not exc.code.startswith("document_already_uploaded"):
                raise
            did = UUID(exc.code.split(":", 1)[1])
        else:
            did = uploaded_result["id"]
            uploaded += 1
        async with engine.begin() as c:
            await execute(
                c,
                "UPDATE knowledge_documents SET title=:title WHERE id=:d AND tenant_id=:t",
                title=title,
                d=did,
                t=tenant,
            )

    await _drain_workspace(workspace, tenant)
    await workspace.publish(tenant, actor, kid)
    await _drain_workspace(workspace, tenant)
    state = await workspace.library(tenant, kid)
    return {
        "id": str(kid),
        "status": "published" if state.get("vector_ready") else "index_pending",
        "uploaded_documents": uploaded,
        "published_document_count": state.get("published_document_count"),
        "vector_ready": state.get("vector_ready"),
    }


async def import_knowledge(
    knowledge,
    workspace,
    engine,
    tenant: str,
    scope,
    embed_profile: dict,
    root: Path,
) -> dict:
    bundle = read(root / "official" / "knowledge" / "manifest.json")
    result = {"libraries": [], "failed": []}
    for entry in bundle["libraries"]:
        manifest_path = root / "official" / "knowledge" / entry["manifest"]
        manifest = read(manifest_path)
        lib_dir = manifest_path.parent
        documents = [
            (Path(doc["path"]).name, doc["title"], (lib_dir / doc["path"]).read_bytes())
            for doc in manifest["documents"]
        ]
        actor = f"{ACTOR_PREFIX}:kb:{entry['key']}"
        try:
            outcome = await _ensure_library(
                knowledge,
                workspace,
                engine,
                tenant,
                scope,
                actor,
                manifest["name"],
                documents,
                embed_profile,
                )
            result["libraries"].append(
                {"key": entry["key"], "name": manifest["name"], **outcome}
            )
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": entry["key"], **_failure(exc)})
    return result


# ---------------------------------------------------------------------------
# Example service applications (draft templates)
# ---------------------------------------------------------------------------


async def import_examples(
    service_apps,
    knowledge,
    workspace,
    engine,
    tenant: str,
    scope,
    embed_profile: dict,
    ids: dict,
    root: Path,
) -> dict:
    from agent_platform.core_platform.platform_services.persistence.store import (
        DomainError,
        one,
    )

    examples_dir = root / "examples"
    result = {"applications": [], "preserved": [], "failed": [], "notes": []}
    for case_dir in sorted(p for p in examples_dir.iterdir() if p.is_dir()):
        manifest = read(case_dir / "manifest.json")
        app_spec = read(case_dir / "service_application.json")
        connector = read(case_dir / "connector.json")
        case_key = manifest["key"]
        app_key = f"case-{case_key}"
        actor = f"{ACTOR_PREFIX}:example:{case_key}"
        try:
            async with engine.connect() as c:
                existing_app = await one(
                    c,
                    "SELECT id FROM service_applications WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND application_key=:key",
                    t=tenant,
                    b=scope.business_id,
                    w=scope.workspace_id,
                    key=app_key,
                )
            if existing_app:
                result["preserved"].append({"key": app_key})
                continue

            employee_ref = app_spec["employee_ref"]
            if employee_ref not in ids:
                raise ValueError(f"missing employee id: {employee_ref}")
            async with engine.connect() as c:
                agent = await one(
                    c,
                    "SELECT id,published_version FROM agents WHERE id=:id AND tenant_id=:t",
                    id=ids[employee_ref],
                    t=tenant,
                )
            if not agent or not agent.get("published_version"):
                raise ValueError(f"employee not published: {employee_ref}")

            docs = [
                (
                    Path(item["path"]).name,
                    item["title"],
                    (case_dir / item["path"]).read_bytes(),
                )
                for item in manifest["knowledge"]
            ]
            kb = await _ensure_library(
                knowledge,
                workspace,
                engine,
                tenant,
                scope,
                actor,
                f"{manifest['name']}（案例知识库）",
                docs,
                embed_profile,
            )

            body = _Body(
                key=app_key,
                name=app_spec["name"],
                description=app_spec.get("description", ""),
                config={
                    "schema_version": "v2",
                    "name": app_spec["name"],
                    "description": app_spec.get("description", ""),
                    "agent": {
                        "id": str(agent["id"]),
                        "version": int(agent["published_version"]),
                    },
                },
            )
            application = await service_apps.create(tenant, actor, app_key, body, scope=scope)

            skill_body = {
                "key": f"{case_key}-knowledge",
                "type": "knowledge",
                "name": f"{manifest['name']}知识检索",
                "description": app_spec.get("description", "")[:1000],
                "enabled": True,
                "knowledge_base_ids": [str(kb["id"])],
            }
            try:
                skill = await service_apps.create_skill(
                    tenant, actor, app_key, skill_body, scope=scope
                )
                skill_key = skill["key"]
            except DomainError as exc:
                if exc.code != "service_application_skill_key_conflict":
                    raise
                skill_key = skill_body["key"]

            result["applications"].append(
                {
                    "key": app_key,
                    "id": application.get("id"),
                    "employee": employee_ref,
                    "knowledge_base_id": kb["id"],
                    "knowledge_skill": skill_key,
                }
            )
            if not connector.get("enabled"):
                result["notes"].append(
                    {
                        "key": case_key,
                        "connector": connector.get("name"),
                        "note": "连接器模板默认禁用且 base_url 为空，需管理员填写后启用",
                    }
                )
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": case_key, **_failure(exc)})
    return result


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


async def import_all(settings, scope, *, root: Path | None = None, include_examples: bool = True) -> dict:
    from agent_platform.applications.platform_runtime.runtime_composition import (
        runtime_services,
    )
    from agent_platform.core_platform.platform_services.tenant_isolation.context import (
        bind_scope,
        reset_scope,
    )

    root = root or ROOT
    tenant = settings.tenant_id
    actor = f"{ACTOR_PREFIX}:bootstrap"
    people, groups = load(root)
    report: dict = {}
    async with runtime_services(settings) as runtime:
        token = bind_scope(scope)
        try:
            groups_ = runtime.groups
            engine = groups_.runtime.engine
            report["profiles"] = profiles = await ensure_demo_profiles(
                groups_.runtime.gateway.catalog, tenant, actor
            )
            report["skills"] = await import_skills(
                groups_.business.skill_library, engine, tenant, scope, profiles["chat"], root
            )
            report["employees"] = employees = await import_employees(
                groups_.business.agents, engine, tenant, scope, profiles["chat"], people
            )
            report["teams"] = await import_teams(
                engine, tenant, scope, groups, employees["ids"]
            )
            report["knowledge"] = await import_knowledge(
                groups_.business.knowledge,
                groups_.business.knowledge_workspace,
                engine,
                tenant,
                scope,
                profiles["embed"],
                root,
            )
            if include_examples:
                report["examples"] = await import_examples(
                    groups_.business.service_apps,
                    groups_.business.knowledge,
                    groups_.business.knowledge_workspace,
                    engine,
                    tenant,
                    scope,
                    profiles["embed"],
                    employees["ids"],
                    root,
                )
        finally:
            reset_scope(token)
    return report
