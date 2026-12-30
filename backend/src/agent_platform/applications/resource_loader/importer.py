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

import asyncio
import io
import os
import zipfile
from contextlib import nullcontext
from pathlib import Path
from uuid import UUID

from agent_platform.applications.seed_messages import seed_language, seeds

from .catalog import ROOT, load, read
from .departments import department_names, install_departments

ACTOR_PREFIX = "seed:official-resources-v3.3"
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


class _Transaction:
    """Run several service calls inside one caller-owned transaction."""

    def __init__(self, connection):
        self.connection = connection

    def begin(self):
        return nullcontext(self.connection)

    connect = begin


def _failure(exc: Exception) -> dict:
    return {
        "error": getattr(exc, "code", None) or type(exc).__name__,
        "detail": str(exc)[:300],
    }


DEFAULT_EXAMPLE_MOCK_BASE_URL = "http://127.0.0.1:8010"


def _mock_base_url() -> str:
    return (
        os.environ.get("AGENT_EXAMPLE_MOCK_BASE_URL", "").strip() or DEFAULT_EXAMPLE_MOCK_BASE_URL
    )


async def _require_react_employee(connection, tenant: str, scope, employee_id, label: str) -> dict:
    """Resolve one employee in scope and require an active published ReAct version."""

    from agent_platform.business_capabilities.agent_config import teams
    from agent_platform.core_platform.platform_services.persistence.store import one

    row = await one(
        connection,
        """
SELECT a.id,a.archived,a.work_enabled,a.published_version,v.config
FROM agents a
LEFT JOIN agent_versions v ON v.agent_id=a.id AND v.version=a.published_version
WHERE a.id=:id AND a.tenant_id=:tenant
  AND a.business_id=:business AND a.workspace_id=:workspace
""",
        id=UUID(str(employee_id)),
        tenant=tenant,
        business=scope.business_id,
        workspace=scope.workspace_id,
    )
    if not row or row["archived"] or not row["work_enabled"] or not row["published_version"]:
        raise ValueError(f"employee not published: {label}")
    if teams.execution_protocol(row["config"]) != "react":
        raise ValueError(f"employee is not ReAct: {label}")
    return row


async def _validated_team_members(connection, tenant: str, scope, team_id, label: str) -> dict:
    """Resolve a team in scope and verify every member is a published ReAct employee."""

    from agent_platform.business_capabilities.agent_config import teams

    try:
        uid = UUID(str(team_id))
        team = await teams.get_team(connection, scope, uid)
        detail = await teams.team_detail(connection, scope, uid)
    except Exception as exc:  # noqa: BLE001 - report the team code without leaking SQL
        raise ValueError(
            f"team unavailable: {label}: {getattr(exc, 'code', type(exc).__name__)}"
        ) from None
    members = {}
    for member in detail["members"]:
        await _require_react_employee(
            connection,
            tenant,
            scope,
            member["agent_id"],
            f"{label}/{member.get('name') or member['agent_id']}",
        )
        members[str(member["agent_id"])] = member
    return team, members


# ---------------------------------------------------------------------------
# Model Gateway: demo chat / embedding profiles
# ---------------------------------------------------------------------------


async def ensure_demo_profiles(
    catalog, tenant: str, actor: str, *, locale: str = "zh-CN"
) -> dict[str, dict]:
    """Ensure published demo chat + embedding profiles exist; return both refs."""

    from agent_platform.core_platform.platform_services.model_gateway.contracts import (
        Connection,
        Model,
        Profile,
    )
    from agent_platform.core_platform.platform_services.persistence.store import many

    # Gateway resources are tenant-wide. Scope-specific knowledge bases use the
    # per-library actor below. A name alone never authorizes adopting a resource.
    async def find(kind: str, key: str, operation: str | None = None):
        if kind not in ("connections", "models", "profiles"):
            raise ValueError("invalid resource kind")
        async with catalog.engine.connect() as conn:
            rows = await many(
                conn,
                f"""
                SELECT * FROM (SELECT g.*, EXISTS (
                    SELECT 1 FROM audit_records a WHERE a.tenant_id=g.tenant_id
                    AND a.actor=:actor AND a.action=:action AND a.resource=g.id::text
                    AND a.details->>'revision'='1'
                ) AS seeded
                FROM gateway_{kind} g WHERE g.tenant_id=:tenant AND NOT g.archived) candidate
                WHERE seeded OR name=ANY(CAST(:names AS text[]))
                """,
                names=list(seeds.variants(key)),
                actor=actor,
                action=f"model.{kind}.saved",
                tenant=tenant,
            )
        matches = [
            row
            for row in rows
            if row["seeded"]
            and (
                operation is None
                or row["spec"].get("operation") == operation
                or row["spec"].get("operations") == [operation]
            )
        ]
        if len(matches) > 1:
            raise RuntimeError("Ambiguous official demo resources")
        if matches:
            return matches[0]
        if any(row["name"] in seeds.variants(key) for row in rows):
            raise RuntimeError("Reserved demo name is already in use")
        return None

    connection = await find("connections", "connection")
    if connection is None:
        connection = await catalog.save(
            tenant,
            actor,
            "connections",
            Connection(name=seeds.text("connection", locale), protocol="demo", base_url=""),
        )
    if connection["spec"]["protocol"] != "demo":
        raise RuntimeError("Official resources require a demo connection")
    connection_id = connection["id"]

    async def ensure_model(key: str, operations: list[str], **extra):
        name = seeds.text(key, locale)
        row = await find("models", key, operations[0])
        if row is None:
            row = await catalog.save(
                tenant,
                actor,
                "models",
                Model(
                    name=name,
                    connection_id=connection_id,
                    model_name=key,
                    operations=operations,
                    **extra,
                ),
            )
        if str(row["spec"]["connection_id"]) != str(connection_id):
            raise RuntimeError("Official model is bound to another connection")
        return row

    async def ensure_profile(key: str, operation: str, model_id: UUID, **extra) -> dict:
        name = seeds.text(key, locale)
        row = await find("profiles", key, operation)
        if row is not None and not row.get("published_version"):
            raise RuntimeError("Existing unpublished profile is reserved for its owner")
        if row is None:
            row = await catalog.save(
                tenant,
                actor,
                "profiles",
                Profile(name=name, operation=operation, model_id=model_id, **extra),
            )
        if str(row["spec"]["model_id"]) != str(model_id):
            raise RuntimeError("Official profile is bound to another model")
        version = row.get("published_version")
        if version is None:
            version = (await catalog.publish(tenant, actor, row["id"], row["revision"]))["version"]
        return {"id": row["id"], "version": int(version)}

    # The bundled skill-creator instructions exceed the default 32k characters.
    chat_model = await ensure_model(
        "chat_model", ["chat"], tool_calling=True, max_input_chars=64000
    )
    chat_profile = await ensure_profile("chat_profile", "chat", chat_model["id"])

    embed_model = await ensure_model(
        "embed_model",
        ["embed"],
        tool_calling=False,
        embedding_dimension=DEMO_EMBED_DIMENSION,
        vector_space=DEMO_VECTOR_SPACE,
    )
    embed_profile = await ensure_profile("embed_profile", "embed", embed_model["id"])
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
    *,
    locale: str = "zh-CN",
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
            if existing:
                result["preserved"].append(
                    {"key": key, "version": existing[0]["published_version"]}
                )
                continue

            package_bytes, skipped = _build_skill_zip(skills_dir / key)
            if skipped:
                result["notes"].append({"key": key, "skipped_nested_archives": skipped})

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
                    scenario=seeds.text("test", locale),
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
                    release_notes=seeds.text("release", locale),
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


def _official_image(root: Path, relative: str | None) -> tuple[bytes, str] | None:
    """Read one bundled avatar/icon file referenced by an official resource."""

    if not relative:
        return None
    from agent_platform.business_capabilities.agent_config import avatars

    path = root / "official" / relative
    mime = avatars.mime_for(path)
    if not mime:
        raise ValueError(f"unsupported avatar type: {relative}")
    if not path.is_file():
        raise ValueError(f"missing avatar asset: {relative}")
    data = path.read_bytes()
    if not data or len(data) > avatars.MAX_BYTES:
        raise ValueError(f"avatar asset size out of range: {relative}")
    return data, mime


async def _store_official_avatar(engine, scope, entity_type: str, entity_id, image) -> bool:
    if not image or entity_id is None:
        return False
    from agent_platform.business_capabilities.agent_config import avatars

    data, mime = image
    async with engine.begin() as c:
        return await avatars.store(c, scope, entity_type, entity_id, data, mime)


async def import_employees(
    agents,
    engine,
    tenant: str,
    scope,
    chat_profile: dict,
    people: list[dict],
    root: Path | None = None,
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

    result = {"created": [], "preserved": [], "failed": [], "ids": {}, "avatars": 0}
    root = root or ROOT
    for person in people:
        key = person["key"]
        actor = f"{ACTOR_PREFIX}:{key}"
        try:
            avatar = _official_image(root, person.get("avatar"))
            async with engine.connect() as c:
                rows = await many(
                    c,
                    "SELECT * FROM agents WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND created_by=:actor",
                    t=tenant,
                    b=scope.business_id,
                    w=scope.workspace_id,
                    actor=actor,
                )
            if rows:
                result["preserved"].append(key)
                if rows[0].get("published_version") and not rows[0]["archived"]:
                    result["ids"][key] = rows[0]["id"]
                # Backfill or refresh the bundled avatar without touching any
                # other employee field; a future user upload is never replaced.
                if await _store_official_avatar(engine, scope, "agent", rows[0]["id"], avatar):
                    result["avatars"] += 1
                continue

            config = AgentConfig(
                resource_mode=person.get("resource_mode", "manual"),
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
            published = await agents.publish(tenant, actor, saved["id"], saved["draft_revision"])
            result["created"].append({"key": key, "version": published.get("version")})
            result["ids"][key] = saved["id"]
            if await _store_official_avatar(engine, scope, "agent", saved["id"], avatar):
                result["avatars"] += 1
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": key, **_failure(exc)})
    return result


async def import_teams(
    engine,
    tenant: str,
    scope,
    groups: list[dict],
    ids: dict,
    root: Path | None = None,
    *,
    locale: str = "zh-CN",
) -> dict:
    from agent_platform.business_capabilities.agent_config import teams
    from agent_platform.core_platform.platform_services.persistence.store import many

    result = {"created": [], "preserved": [], "upgraded": [], "failed": [], "ids": {}, "avatars": 0}
    root = root or ROOT
    for team in groups:
        key = team["key"]
        actor = f"{ACTOR_PREFIX}:{key}"
        try:
            icon = _official_image(root, team.get("icon"))
            async with engine.connect() as c:
                rows = await many(
                    c,
                    "SELECT * FROM ai_teams WHERE tenant_id=:t AND business_id=:b AND workspace_id=:w AND (created_by=:actor OR identifier=:key)",
                    t=tenant,
                    b=scope.business_id,
                    w=scope.workspace_id,
                    actor=actor,
                    key=key,
                )
            current = rows[0] if rows else None
            if current:
                if len(rows) == 1 and await _store_official_avatar(
                    engine, scope, "team", current["id"], icon
                ):
                    result["avatars"] += 1
                if len(rows) != 1 or current["created_by"] != actor:
                    result["preserved"].append(key)
                    continue
                result["ids"][key] = str(current["id"])
                if current["revision"] != 1 or current["settings"].get("realtime"):
                    result["preserved"].append(key)
                    continue
            missing = [
                member
                for member in {team["leader"], *[m["key"] for m in team["members"]]}
                if member not in ids
            ]
            if missing:
                raise ValueError(f"missing employee ids: {missing}")
            # Upgrade a legacy template using its original language. A custom
            # scope must still fail the exact comparison below.
            team_scope = seeds.text("team_scope", locale)
            if current:
                previous_scope = current["settings"].get("scope")
                if previous_scope in seeds.variants("team_scope"):
                    team_scope = previous_scope
            body = teams.TeamDraft(
                name=team["name"],
                description=team["output"],
                identifier=key,
                owner_agent_id=ids[team["leader"]],
                default_agent_id=ids[team["leader"]],
                settings=teams.TeamSettings(
                    realtime=True, duties=[team["output"]], scope=team_scope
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
            async with engine.begin() as c:
                if current:
                    # Only upgrade a byte-for-byte matching legacy draft. save_team
                    # locks and rechecks its revision before changing anything.
                    previous = body.model_dump()
                    previous["settings"]["realtime"] = False
                    members = await many(
                        c,
                        """SELECT agent_id,role,responsibility FROM ai_team_members
                           WHERE tenant_id=:tenant AND team_id=:id ORDER BY position""",
                        tenant=tenant,
                        id=current["id"],
                    )
                    current["members"] = members
                    if any(current[field] != value for field, value in previous.items()):
                        result["preserved"].append(key)
                        continue
                    update = teams.TeamUpdate(**body.model_dump(), revision=1)
                    saved = await teams.save_team(c, scope, actor, update, current["id"])
                else:
                    saved = await teams.save_team(c, scope, actor, body)
            result["upgraded" if current else "created"].append(key)
            result["ids"][key] = str(saved["id"])
            if not current and await _store_official_avatar(
                engine, scope, "team", saved["id"], icon
            ):
                result["avatars"] += 1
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
            """SELECT * FROM (SELECT k.*, EXISTS (
                SELECT 1 FROM audit_records a WHERE a.tenant_id=k.tenant_id
                AND a.business_id=k.business_id AND a.workspace_id=k.workspace_id
                AND a.resource=k.id::text AND a.action='knowledge_base.created' AND a.actor=:actor
            ) AS seeded FROM knowledge_bases k WHERE tenant_id=:t AND business_id=:b
              AND workspace_id=:w) candidate WHERE seeded OR name=:n ORDER BY seeded DESC,enabled DESC,id LIMIT 1""",
            actor=actor,
            t=tenant,
            b=scope.business_id,
            w=scope.workspace_id,
            n=name,
        )
    if existing:
        # Reuse only the original seeded library. Never append to a user library
        # or publish a pending revision during restart.
        if not existing["enabled"] or not existing["seeded"]:
            return {"status": "preserved"}
        kid = existing["id"]
        state = await workspace.library(tenant, kid)
        if state.get("vector_ready") and state.get("published_document_count") == len(documents):
            return {
                "id": str(kid),
                "status": "preserved",
                "published_document_count": state["published_document_count"],
                "vector_ready": True,
            }
        return {"status": "preserved"}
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
            result["libraries"].append({"key": entry["key"], "name": manifest["name"], **outcome})
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": entry["key"], **_failure(exc)})
    return result


# ---------------------------------------------------------------------------
# Example service applications (draft templates)
# ---------------------------------------------------------------------------


def _connector_is_fixed(connector: dict) -> bool:
    """Only fixed-path operations with closed schemas become bound skills.

    Legacy example connectors describe path-parameter or open-schema templates
    and stay template-only metadata instead of generating invalid skills.
    """

    operations = connector.get("operations") or []
    if not operations:
        return False
    for op in operations:
        path = str(op.get("path") or "").strip()
        schema = (op.get("tool_schema") or {}).get("input_schema")
        if (
            not str(op.get("name") or "").strip()
            or "{" in path
            or not path.startswith("/")
            or str(op.get("method") or "").upper() not in {"GET", "POST"}
            or not isinstance(schema, dict)
            or schema.get("type") != "object"
            or schema.get("additionalProperties") is not False
        ):
            return False
    return True


async def _import_connector_template(
    service_apps,
    tenant: str,
    actor: str,
    app_key: str,
    scope,
    connector: dict,
    *,
    locale: str = "zh-CN",
) -> tuple[list[str], list[str]]:
    """Create disabled template connections and skills from fixed-path operations."""

    base = str(connector.get("base_url") or "").strip() or _mock_base_url()
    base = base.rstrip("/")
    connector_name = str(connector.get("name") or seeds.text("connector", locale)).strip()
    connection_keys: list[str] = []
    skill_keys: list[str] = []
    seen_connections: set[str] = set()
    seen_skills: set[str] = set()
    for op in connector["operations"]:
        name = str(op.get("name") or "").strip()
        method = str(op.get("method") or "").upper()
        path = str(op.get("path") or "").strip()
        if not name or "{" in path or not path.startswith("/") or method not in {"GET", "POST"}:
            raise ValueError(f"connector operation is not a fixed path: {name or path}")
        input_schema = (op.get("tool_schema") or {}).get("input_schema")
        if not isinstance(input_schema, dict):
            raise TypeError(f"connector operation missing tool schema: {name}")
        connection_key = name.replace("_", "-")[:64]
        if connection_key in seen_connections or name in seen_skills:
            raise ValueError(f"duplicate connector operation: {name}")
        seen_connections.add(connection_key)
        seen_skills.add(name)
        description = str(op.get("description") or name).strip()
        write = not bool(op.get("read_only", True))
        requires_confirmation = bool(op.get("requires_approval")) or write

        await service_apps.create_connection(
            tenant,
            actor,
            app_key,
            {
                "key": connection_key,
                "name": f"{connector_name}·{description}"[:100],
                "executor_kind": "http",
                "endpoint": f"{base}{path}",
                "method": method,
                "public_headers": {},
                "auth_kind": "none",
                "timeout_seconds": 10,
                "max_response_bytes": 16000,
                "config": {"template": True, "operation": name, "connector": connector.get("key")},
            },
            scope=scope,
        )
        connection_keys.append(connection_key)
        await service_apps.create_skill(
            tenant,
            actor,
            app_key,
            {
                "key": name,
                "type": "action" if write else "query",
                "name": description[:100],
                "description": f"{connector_name}：{description}{seeds.text('disabled', locale)}"[
                    :1000
                ],
                "enabled": False,
                "connection_key": connection_key,
                "parameters": input_schema,
                "argument_mapping": {},
                "result_mapping": dict(op.get("response_mapping") or {}),
                "result_schema": {"type": "object", "additionalProperties": True},
                "write_operation": write,
                "safety": {
                    "requires_confirmation": requires_confirmation,
                    "max_amount": None,
                    "allowed_roles": [],
                    "idempotency": "required" if write else "none",
                    "timeout_seconds": 10,
                    "on_error": "handoff" if write else "fail",
                    "allow_confirmation_exemption": False,
                },
            },
            scope=scope,
        )
        skill_keys.append(name)
    return connection_keys, skill_keys


async def import_examples(
    service_apps,
    knowledge,
    workspace,
    engine,
    tenant: str,
    scope,
    embed_profile: dict,
    ids: dict,
    team_ids: dict,
    library_ids: dict,
    root: Path,
    *,
    locale: str = "zh-CN",
) -> dict:
    from agent_platform.business_capabilities.customer_service.service_apps.models import (
        ReceptionPolicy,
    )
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

            reception_payload = None
            quality_team = None
            library_keys: list[str] = []
            async with engine.connect() as c:
                agent = await _require_react_employee(
                    c, tenant, scope, ids[employee_ref], employee_ref
                )
                team_ref = app_spec.get("team_ref")
                service_team = None
                members = {}
                if team_ref:
                    if team_ref not in team_ids:
                        raise ValueError(f"missing team id: {team_ref}")
                    service_team, members = await _validated_team_members(
                        c, tenant, scope, team_ids[team_ref], team_ref
                    )
                    if str(agent["id"]) not in members:
                        raise ValueError(f"primary employee not in team {team_ref}: {employee_ref}")
                quality_ref = app_spec.get("quality_team_ref")
                if quality_ref:
                    if quality_ref not in team_ids:
                        raise ValueError(f"missing team id: {quality_ref}")
                    quality = await _validated_team_members(
                        c, tenant, scope, team_ids[quality_ref], quality_ref
                    )
                    quality_team = {
                        "ref": quality_ref,
                        "id": str(quality[0]["id"]),
                        "member_count": len(quality[1]),
                    }
                reception_spec = app_spec.get("reception")
                if reception_spec is not None:
                    if service_team is None:
                        raise ValueError("reception policy requires team_ref")
                    routes = []
                    for route in reception_spec.get("routes") or []:
                        ref = route.get("employee_ref")
                        if ref not in ids:
                            raise ValueError(f"missing route employee id: {ref}")
                        if str(ids[ref]) not in members:
                            raise ValueError(f"route employee not in team {team_ref}: {ref}")
                        routes.append({"keyword": route.get("keyword"), "agent_id": str(ids[ref])})
                    payload = {
                        key: reception_spec[key]
                        for key in (
                            "handoff_words",
                            "start_hour",
                            "end_hour",
                            "utc_offset",
                            "max_turns",
                        )
                        if key in reception_spec
                    }
                    payload["team_id"] = str(service_team["id"])
                    payload["routes"] = routes
                    try:
                        reception_payload = ReceptionPolicy.model_validate(payload).model_dump(
                            mode="json"
                        )
                    except ValueError as exc:
                        raise ValueError(f"invalid reception policy: {exc}") from None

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
                f"{manifest['name']}{seeds.text('case_kb', locale)}",
                docs,
                embed_profile,
            )
            kb_ids = [str(kb["id"])]
            for key in app_spec.get("library_refs") or []:
                kid = library_ids.get(key)
                if not kid:
                    raise ValueError(f"missing knowledge library: {key}")
                async with engine.connect() as c:
                    found = await one(
                        c,
                        """SELECT id FROM knowledge_bases
WHERE id=:id AND tenant_id=:t AND business_id=:b AND workspace_id=:w AND enabled""",
                        id=UUID(str(kid)),
                        t=tenant,
                        b=scope.business_id,
                        w=scope.workspace_id,
                    )
                if found is None:
                    raise ValueError(f"knowledge library unavailable: {key}")
                if str(kid) not in kb_ids:
                    kb_ids.append(str(kid))
                library_keys.append(key)

            rules = {"fallback": "handoff", "handoff_queue": "customer-service"}
            if reception_payload is not None:
                rules["reception"] = reception_payload
            config = {
                "schema_version": "v2",
                "name": app_spec["name"],
                "description": app_spec.get("description", ""),
                "agent": {
                    "id": str(agent["id"]),
                    "version": int(agent["published_version"]),
                },
                "rules": rules,
            }
            if quality_team is not None:
                config["metadata"] = {
                    "quality_team_ref": quality_team["ref"],
                    "quality_team_id": quality_team["id"],
                }
            body = _Body(
                key=app_key,
                name=app_spec["name"],
                description=app_spec.get("description", ""),
                config=config,
            )
            fixed_connector = _connector_is_fixed(connector)
            connection_keys: list[str] = []
            connector_skills: list[str] = []

            # One transaction for the draft, its knowledge skill and every
            # connector template so a mid-way failure never leaves a partial draft.
            async with engine.connect() as connection:
                original_engine = service_apps.engine
                service_apps.engine = _Transaction(connection)
                transaction = await connection.begin()
                try:
                    application = await service_apps.create(
                        tenant, actor, app_key, body, scope=scope, locale=locale
                    )
                    skill_body = {
                        "key": f"{case_key}-knowledge",
                        "type": "knowledge",
                        "name": f"{manifest['name']}{seeds.text('search', locale)}",
                        "description": app_spec.get("description", "")[:1000],
                        "enabled": True,
                        "knowledge_base_ids": kb_ids,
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
                    if fixed_connector:
                        connection_keys, connector_skills = await _import_connector_template(
                            service_apps, tenant, actor, app_key, scope, connector, locale=locale
                        )
                    await transaction.commit()
                except Exception:
                    await transaction.rollback()
                    raise
                finally:
                    service_apps.engine = original_engine

            result["applications"].append(
                {
                    "key": app_key,
                    "id": application.get("id"),
                    "employee": employee_ref,
                    "team": app_spec.get("team_ref"),
                    "quality_team": quality_team,
                    "libraries": library_keys,
                    "knowledge_base_id": kb["id"],
                    "knowledge_bases": kb_ids,
                    "knowledge_skill": skill_key,
                    "connections": connection_keys,
                    "connector_skills": connector_skills,
                }
            )
            if connection_keys:
                result["notes"].append(
                    {
                        "key": case_key,
                        "connector": connector.get("name"),
                        "note": seeds.text("connector_note", locale),
                        "skills": connector_skills,
                    }
                )
            elif not connector.get("enabled"):
                result["notes"].append(
                    {
                        "key": case_key,
                        "connector": connector.get("name"),
                        "note": seeds.text("empty_url", locale),
                    }
                )
        except Exception as exc:  # noqa: BLE001
            result["failed"].append({"key": case_key, **_failure(exc)})
    return result


async def bind_system_assistant(engine, settings, scope, actor, people, ids) -> dict:
    """Bind the bundled system assistant when the workspace has no binding yet."""
    from agent_platform.core_platform.platform_services.persistence.store import DomainError
    from agent_platform.core_platform.platform_services.platform_settings import managed

    targets = [person for person in people if person.get("system_assistant")]
    if not targets:
        return {}
    person = targets[0]
    aid = ids.get(person["key"])
    if not aid:
        return {"skipped": person["key"], "reason": "assistant_unavailable"}
    async with engine.connect() as c:
        current = await managed.read_group(c, settings, "general", scope)
    existing = current["values"].get("assistantAgentId")
    if existing:
        return {"preserved": True, "assistantAgentId": existing}
    try:
        await managed.change(
            engine,
            settings,
            "general",
            actor,
            current["version"],
            "update",
            {"assistantAgentId": str(aid)},
            None,
            scope=scope,
        )
    except DomainError as exc:
        return {"failed": [{"key": person["key"], "error": exc.code, "status": exc.status}]}
    return {"bound": person["key"], "assistantAgentId": str(aid)}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


async def import_all(
    settings, scope, *, root: Path | None = None, include_examples: bool = True, once: bool = False
) -> dict:
    from sqlalchemy import text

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
    installation = f"{ACTOR_PREFIX}:realtime-v1"
    if tenant != scope.tenant_id:
        raise ValueError("Tenant must match configured tenant")
    locale = seed_language(settings)
    names = await asyncio.to_thread(department_names, root)
    people, team_specs = load(root)
    report: dict = {}
    lock_key = (
        f"official-resources-import:{scope.tenant_id}:{scope.business_id}:{scope.workspace_id}"
    )
    async with runtime_services(settings) as runtime:
        groups_ = runtime.groups
        engine = groups_.runtime.engine
        # Serialize concurrent startups of the same scope; the lock is session
        # level because the import touches several pooled connections.
        lock_connection = await engine.connect()
        token = None
        try:
            await lock_connection.execute(
                text("SELECT pg_advisory_lock(hashtext(:key))"), {"key": lock_key}
            )
            token = bind_scope(scope)
            # Older catalog installations predate tenant-level departments.
            async with engine.begin() as conn:
                report["departments"] = await install_departments(conn, scope, names)
            # Recheck under the same lock as import, including concurrent app starts.
            # A completed catalog version must not resurrect removed demo records.
            if once and await lock_connection.scalar(
                text("""SELECT 1 FROM audit_records WHERE tenant_id=:tenant_id
                AND business_id=:business_id AND workspace_id=:workspace_id
                AND actor=:actor AND resource=:installation AND action='demo.catalog_installed' LIMIT 1"""),
                {**scope.model_dump(), "actor": actor, "installation": installation},
            ):
                return {**report, "catalog": {"preserved": True}}
            report["profiles"] = profiles = await ensure_demo_profiles(
                groups_.runtime.gateway.catalog, tenant, actor, locale=locale
            )
            report["skills"] = await import_skills(
                groups_.business.skill_library,
                engine,
                tenant,
                scope,
                profiles["chat"],
                root,
                locale=locale,
            )
            report["employees"] = employees = await import_employees(
                groups_.business.agents, engine, tenant, scope, profiles["chat"], people, root
            )
            report["teams"] = team_result = await import_teams(
                engine, tenant, scope, team_specs, employees["ids"], root, locale=locale
            )
            report["assistant"] = await bind_system_assistant(
                engine, settings, scope, actor, people, employees["ids"]
            )
            report["knowledge"] = knowledge_result = await import_knowledge(
                groups_.business.knowledge,
                groups_.business.knowledge_workspace,
                engine,
                tenant,
                scope,
                profiles["embed"],
                root,
            )
            if include_examples:
                library_ids = {
                    item["key"]: item["id"]
                    for item in knowledge_result["libraries"]
                    if item.get("id")
                }
                report["examples"] = await import_examples(
                    groups_.business.service_apps,
                    groups_.business.knowledge,
                    groups_.business.knowledge_workspace,
                    engine,
                    tenant,
                    scope,
                    profiles["embed"],
                    employees["ids"],
                    team_result["ids"],
                    library_ids,
                    root,
                    locale=locale,
                )
            if once and not any(
                group.get("failed") or group.get("drafts") for group in report.values()
            ):
                from agent_platform.core_platform.platform_services.persistence.store import audit

                await audit(lock_connection, tenant, actor, "demo.catalog_installed", installation)
                await lock_connection.commit()
        finally:
            if token is not None:
                reset_scope(token)
            try:
                if token is not None:
                    await lock_connection.execute(
                        text("SELECT pg_advisory_unlock(hashtext(:key))"), {"key": lock_key}
                    )
            finally:
                await lock_connection.close()
    return report
