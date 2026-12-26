import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import ClassVar
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import text
from test_platform_postgres import platform as _platform_fixture

from agent_platform.core_platform.platform_services.persistence.store import DomainError

pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]
skill_platform_base = _platform_fixture


@pytest_asyncio.fixture
async def skill_platform(skill_platform_base):
    client, services, settings = skill_platform_base
    try:
        yield client, services, settings
    finally:
        async with services.repository.engine.begin() as connection:
            for table in ("skill_packages", "skill_versions", "skill_test_runs", "skills"):
                await connection.execute(
                    text(f"DELETE FROM {table} WHERE tenant_id=:tenant"),
                    {"tenant": settings.tenant_id},
                )


def empty_definition(mode="professional"):
    return {
        "schema_version": "v1",
        "creation_mode": mode,
        "type": "instruction",
        "trigger": "agent_auto",
        "instructions": "",
        "parameters": [],
        "output": {"format": "text", "schema": None},
        "dependencies": {
            "model_profile_id": None,
            "model_profile_version": None,
            "knowledge_base_ids": [],
            "tool_names": [],
            "handoff_queue": None,
        },
        "runtime": {
            "timeout_seconds": 30,
            "retry_policy": "none",
            "confirmation_required": False,
            "idempotency": "none",
            "error_behavior": "fail",
            "max_amount": None,
        },
        "permission_scope": "workspace",
    }


async def create_professional(client, name_instruction="incomplete draft"):
    body = {
        "mode": "professional",
        "prompt": None,
        "template_key": None,
        "definition": {**empty_definition(), "instructions": name_instruction},
    }
    response = await client.post("/api/v1/skills", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def create_handoff(client):
    response = await client.post(
        "/api/v1/skills",
        json={
            "mode": "template",
            "prompt": None,
            "template_key": "handoff-to-human",
            "definition": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def save_handoff_draft(client, skill, instructions):
    body = {
        "revision": skill["draft_revision"],
        "name": skill["name"],
        "description": skill["description"],
        "category": skill["category"],
        "tags": skill["tags"],
        "visibility": "workspace",
        "definition": {
            **skill["definition"],
            "instructions": instructions,
        },
    }
    response = await client.put(f"/api/v1/skills/{skill['key']}/draft", json=body)
    assert response.status_code == 200, response.text
    return response.json()


async def run_handoff_test(client, skill, request_id):
    response = await client.post(
        f"/api/v1/skills/{skill['key']}/test-runs",
        json={
            "draft_revision": skill["draft_revision"],
            "input": {"reason": "Customer requested a human"},
            "scenario": "handoff contract",
            "client_request_id": request_id,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_definition(
    *,
    definition_type="instruction",
    instructions="",
    dependencies=None,
    runtime=None,
    output=None,
):
    """Build a v1 definition without pretending release-only fields are valid."""

    payload = empty_definition()
    payload["type"] = definition_type
    payload["instructions"] = instructions
    if output is not None:
        payload["output"] = output
    if dependencies:
        payload["dependencies"].update(dependencies)
    if runtime:
        payload["runtime"].update(runtime)
    return payload


async def create_with_definition(client, definition, *, mode="professional"):
    response = await client.post(
        "/api/v1/skills",
        json={
            "mode": mode,
            "prompt": None,
            "template_key": None,
            "definition": definition,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def save_definition(client, skill, definition, *, revision=None):
    response = await client.put(
        f"/api/v1/skills/{skill['key']}/draft",
        json={
            "revision": revision if revision is not None else skill["draft_revision"],
            "name": skill["name"],
            "description": skill["description"],
            "category": skill["category"],
            "tags": skill["tags"],
            "visibility": "workspace",
            "definition": definition,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


async def run_skill_test(client, skill, payload, *, request_id=None, scenario=""):
    response = await client.post(
        f"/api/v1/skills/{skill['key']}/test-runs",
        json={
            "draft_revision": skill["draft_revision"],
            "input": payload,
            "scenario": scenario,
            "client_request_id": request_id or str(uuid4()),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def fetch_skill_state(services, tenant, skill_key):
    async with services.repository.engine.connect() as connection:
        row = (
            (
                await connection.execute(
                    text(
                        "SELECT id,draft_revision,draft_definition,status,"
                        "published_version,published_revision "
                        "FROM skills WHERE tenant_id=:tenant AND skill_key=:key"
                    ),
                    {"tenant": tenant, "key": skill_key},
                )
            )
            .mappings()
            .one()
        )
    return dict(row)


async def fetch_versions(services, tenant, skill_id):
    async with services.repository.engine.connect() as connection:
        rows = (
            (
                await connection.execute(
                    text(
                        "SELECT version,semver,release_kind,definition,"
                        "definition_digest,rollback_from "
                        "FROM skill_versions "
                        "WHERE tenant_id=:tenant AND skill_id=CAST(:skill AS uuid) "
                        "ORDER BY version"
                    ),
                    {"tenant": tenant, "skill": skill_id},
                )
            )
            .mappings()
            .all()
        )
    return [dict(row) for row in rows]


async def count_skill_test_runs(services, tenant, skill_id):
    async with services.repository.engine.connect() as connection:
        count = (
            await connection.execute(
                text(
                    "SELECT count(*) n FROM skill_test_runs "
                    "WHERE tenant_id=:tenant AND skill_id=CAST(:skill AS uuid)"
                ),
                {"tenant": tenant, "skill": skill_id},
            )
        ).scalar_one()
    return count


async def count_audit_actions(services, tenant, action):
    async with services.repository.engine.connect() as connection:
        count = (
            await connection.execute(
                text(
                    "SELECT count(*) n FROM audit_records "
                    "WHERE tenant_id=:tenant AND action=:action"
                ),
                {"tenant": tenant, "action": action},
            )
        ).scalar_one()
    return count


class ToolRegistryProbe:
    """Record dependency resolution/credential access for blocked test paths."""

    def __init__(self, inner):
        self.inner = inner
        self.resolve_calls = 0
        self.credential_calls = 0

    async def resolve(self, *args, **kwargs):
        self.resolve_calls += 1
        return await self.inner.resolve(*args, **kwargs)

    def credential_headers(self, *args, **kwargs):
        self.credential_calls += 1
        return self.inner.credential_headers(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self.inner, name)


class OutboundClientProbe:
    """Fail if a blocked path ever tries to leave the process via a tool call."""

    def __init__(self):
        self.calls = []

    def _record(self, method, url):
        self.calls.append((method, str(url)))
        raise AssertionError(f"unexpected outbound tool call: {method} {url}")

    def stream(self, method, url, *args, **kwargs):
        self._record(method, url)

    async def request(self, method, url, *args, **kwargs):
        self._record(method, url)

    async def send(self, request, *args, **kwargs):
        self._record(request.method, request.url)

    async def get(self, url, *args, **kwargs):
        self._record("GET", url)

    async def post(self, url, *args, **kwargs):
        self._record("POST", url)

    async def put(self, url, *args, **kwargs):
        self._record("PUT", url)

    async def patch(self, url, *args, **kwargs):
        self._record("PATCH", url)

    async def delete(self, url, *args, **kwargs):
        self._record("DELETE", url)


def field_paths_from_validation_detail(detail):
    """Return loc/field paths from either FastAPI or domain-shaped 422 details."""

    if isinstance(detail, list):
        return [
            list(item.get("loc", ())) + ([item["field"]] if item.get("field") else [])
            for item in detail
            if isinstance(item, dict)
        ]
    if isinstance(detail, dict):
        for key in ("errors", "checks", "fields"):
            nested = detail.get(key)
            if isinstance(nested, list):
                return field_paths_from_validation_detail(nested)
        if detail.get("field"):
            return [[detail["field"]]]
        if detail.get("check"):
            return [[detail["check"]]]
    return []


async def test_catalog_create_incomplete_save_and_permissions(skill_platform):
    client, _, _ = skill_platform
    created = await create_professional(client)
    assert created["key"].startswith("incomplete-draft")
    assert created["draft_revision"] == 1
    assert created["definition"]["schema_version"] == "v1"

    catalog = (await client.get("/api/v1/skills")).json()
    assert catalog["total"] == 1
    assert catalog["page"] == 1
    assert catalog["status_facets"][0] == {"value": "draft", "count": 1}

    saved_body = {
        "revision": 1,
        "name": "Incomplete draft renamed",
        "description": "Still missing a model profile",
        "category": "service",
        "tags": ["draft"],
        "visibility": "workspace",
        "definition": created["definition"],
    }
    saved = await client.put(f"/api/v1/skills/{created['key']}/draft", json=saved_body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft_revision"] == 2
    assert saved.json()["definition"]["dependencies"]["model_profile_id"] is None
    conflict = await client.put(f"/api/v1/skills/{created['key']}/draft", json=saved_body)
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == "skill_revision_conflict"

    viewer = {"Authorization": "Bearer platform-viewer"}
    operator = {"Authorization": "Bearer platform-operator"}
    assert (await client.get("/api/v1/skills", headers=viewer)).status_code == 200
    assert (
        await client.post(
            "/api/v1/skills",
            headers=viewer,
            json={"mode": "professional", "prompt": None, "template_key": None, "definition": None},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/skills/{created['key']}/test-runs",
            headers=operator,
            json={
                "draft_revision": 2,
                "input": {"text": "hello"},
                "scenario": "",
                "client_request_id": str(uuid4()),
            },
        )
    ).status_code == 422

    with pytest.raises(DomainError):
        await skill_platform[1].groups.business.skill_library.get(
            "other-tenant",
            created["key"],
            scope=None,
        )


async def test_test_idempotency_and_release_rollback_chain(skill_platform):
    client, services, settings = skill_platform
    skill = await create_handoff(client)
    request_id = str(uuid4())
    run = await run_handoff_test(client, skill, request_id)
    assert run["status"] == "passed"
    assert run["execution_kind"] == "contract"
    repeated = await run_handoff_test(client, skill, request_id)
    assert repeated["id"] == run["id"]
    history = (await client.get(f"/api/v1/skills/{skill['key']}/test-runs")).json()
    assert history["total"] == 1
    assert history["items"][0]["input_summary"].startswith('{"reason"')

    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    assert readiness["ready"] is True
    assert readiness["next_semver"] == "1.0.0"
    first = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": 1, "bump": "minor", "release_notes": "Initial release"},
    )
    assert first.status_code == 200, first.text
    version_one = first.json()
    assert version_one["version"] == 1
    assert version_one["semver"] == "1.0.0"
    assert version_one["release_kind"] == "initial"
    assert version_one["test_run_id"] == run["id"]
    repeat = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": 1, "bump": "minor", "release_notes": "Duplicate"},
    )
    assert repeat.status_code == 409
    assert repeat.json()["detail"] == "skill_draft_already_published"
    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    assert readiness["ready"] is False
    assert any(check["code"] == "draft_already_published" for check in readiness["checks"])

    updated = await save_handoff_draft(client, skill, "Escalate with a short reason.")
    root = f"/api/v1/skills/{skill['key']}"
    stale = await client.post(
        root + "/publish",
        json={"revision": 1, "bump": "patch", "release_notes": "Stale window"},
    )
    assert stale.status_code == 409 and "skill_revision_conflict" in stale.text
    premature = await client.post(
        root + "/rollback",
        json={"revision": 2, "target_version": 1, "release_notes": "No earlier version"},
    )
    assert premature.status_code == 404 and "skill_version_not_found" in premature.text
    updated = (await client.get(root)).json()
    assert updated["draft_revision"] == 2 and updated["published_version"] == 1
    run_two = await run_handoff_test(client, updated, str(uuid4()))
    assert run_two["draft_revision"] == 2
    second = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": 2, "bump": "patch", "release_notes": "Clarify instructions"},
    )
    assert second.status_code == 200, second.text
    version_two = second.json()
    assert version_two["version"] == 2 and version_two["semver"] == "1.0.1"
    history_versions = (await client.get(f"/api/v1/skills/{skill['key']}/versions")).json()
    assert [item["version"] for item in history_versions["items"]] == [2, 1]

    rolled_back = await client.post(
        f"/api/v1/skills/{skill['key']}/rollback",
        json={"revision": 2, "target_version": 1, "release_notes": "Return to initial"},
    )
    assert rolled_back.status_code == 200, rolled_back.text
    version_three = rolled_back.json()
    assert version_three["version"] == 3
    assert version_three["semver"] == "1.0.2"
    assert version_three["release_kind"] == "rollback"
    assert version_three["rollback_from"] == 1
    assert version_three["definition"] == version_one["definition"]
    assert version_three["definition_digest"] == version_one["definition_digest"]
    assert version_three["test_run_id"] is None
    detail = (await client.get(f"/api/v1/skills/{skill['key']}")).json()
    assert detail["published_version"] == 3
    assert detail["has_unpublished_changes"] is True

    async with services.repository.engine.connect() as connection:
        audit_rows = (
            (
                await connection.execute(
                    text(
                        "SELECT action,details FROM audit_records "
                        "WHERE tenant_id=:tenant AND action LIKE 'skill.%'"
                    ),
                    {"tenant": settings.tenant_id},
                )
            )
            .mappings()
            .all()
        )
    assert any(row["action"] == "skill.published" for row in audit_rows)
    serialized = json.dumps([dict(row) for row in audit_rows])
    assert "Customer requested a human" not in serialized


async def test_instruction_audit_links_only_its_gateway_call(skill_platform):
    from test_model_gateway import setup

    client, services, settings = skill_platform
    _, _, profile = await setup(client, "chat")
    definition = make_definition(
        instructions="Return the summary.",
        dependencies={"model_profile_id": profile["id"], "model_profile_version": 1},
    )
    skill = await create_with_definition(client, definition)
    runs = [await run_skill_test(client, skill, {}) for _ in range(2)]
    assert all(run["status"] == "passed" for run in runs)
    assert all("gateway_call_id" not in run["diagnostics"] for run in runs)
    async with services.repository.engine.connect() as conn:
        rows = (
            await conn.execute(
                text("""
            SELECT a.resource, g.id FROM audit_records a
            JOIN gateway_calls g ON g.tenant_id=a.tenant_id AND g.actor=a.actor
              AND g.id::text=a.details->>'gateway_call_id'
            WHERE a.tenant_id=:tenant AND a.action='skill.tested'
              AND a.resource IN (:first, :second) AND g.run_id IS NULL
        """),
                {"tenant": settings.tenant_id, "first": runs[0]["id"], "second": runs[1]["id"]},
            )
        ).all()
    assert {row.resource for row in rows} == {run["id"] for run in runs}
    assert len({row.id for row in rows}) == 2


async def test_instruction_failure_invalidates_readiness(skill_platform):
    client, _, _ = skill_platform
    from test_model_gateway import setup

    _, _, profile = await setup(client, "chat")
    body = {
        "mode": "professional",
        "prompt": None,
        "template_key": None,
        "definition": {
            **empty_definition(),
            "instructions": "Return the extracted object.",
            "parameters": [
                {
                    "name": "text",
                    "type": "string",
                    "required": True,
                    "default": None,
                    "description": "",
                }
            ],
            "output": {
                "format": "json",
                "schema": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                    "required": ["name"],
                    "additionalProperties": False,
                },
            },
            "dependencies": {
                "model_profile_id": profile["id"],
                "model_profile_version": 1,
                "knowledge_base_ids": [],
                "tool_names": [],
                "handoff_queue": None,
            },
        },
    }
    response = await client.post("/api/v1/skills", json=body)
    assert response.status_code == 201, response.text
    skill = response.json()
    failed = await client.post(
        f"/api/v1/skills/{skill['key']}/test-runs",
        json={
            "draft_revision": 1,
            "input": {"text": "Name: Li Wei"},
            "scenario": "json contract",
            "client_request_id": str(uuid4()),
        },
    )
    assert failed.status_code == 201, failed.text
    assert failed.json()["status"] == "failed"
    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    assert readiness["ready"] is False
    check = next(item for item in readiness["checks"] if item["code"] == "latest_test_passed")
    assert check["status"] == "fail"


async def test_p2_ut_14_write_action_live_test_blocked_with_no_outbound_call(
    skill_platform,
    monkeypatch,
):
    """P2-UT-14: write actions stay blocked and never resolve/call a live tool."""

    client, services, settings = skill_platform
    definition = make_definition(
        definition_type="action",
        instructions="Create a customer ticket.",
        dependencies={"tool_names": ["write_ticket"]},
        runtime={"confirmation_required": True},
    )
    skill = await create_with_definition(client, definition)
    service = services.groups.business.skill_library

    tool_probe = ToolRegistryProbe(service.executor.tools)
    outbound_probe = OutboundClientProbe()
    with monkeypatch.context() as scoped:
        scoped.setattr(service, "tools", tool_probe)
        scoped.setattr(service.executor, "tools", tool_probe)
        scoped.setattr(service.executor.workspace, "client", outbound_probe)
        run = await run_skill_test(
            client,
            skill,
            {},
            request_id=str(uuid4()),
            scenario="write action",
        )

    assert run["status"] == "blocked"
    assert run["reason_code"] == "skill_write_test_unsafe"
    assert run["execution_kind"] == "live"
    assert run["diagnostics"] == {"policy": "write_action_tests_disabled"}
    assert tool_probe.resolve_calls == 0
    assert tool_probe.credential_calls == 0
    assert outbound_probe.calls == []

    async with services.repository.engine.connect() as connection:
        stored = (
            (
                await connection.execute(
                    text(
                        "SELECT status,execution_kind,reason_code,diagnostics "
                        "FROM skill_test_runs "
                        "WHERE tenant_id=:tenant AND skill_id=CAST(:skill AS uuid)"
                    ),
                    {"tenant": settings.tenant_id, "skill": skill["id"]},
                )
            )
            .mappings()
            .one()
        )
    assert stored["status"] == "blocked"
    assert stored["execution_kind"] == "live"
    assert stored["reason_code"] == "skill_write_test_unsafe"
    assert stored["diagnostics"] == {"policy": "write_action_tests_disabled"}

    blocked_publish = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 1,
            "bump": "minor",
            "release_notes": "Unsafe write test must not release.",
        },
    )
    assert blocked_publish.status_code == 409, blocked_publish.text
    assert blocked_publish.json()["detail"] == "skill_readiness_blocked"
    assert await fetch_versions(services, settings.tenant_id, skill["id"]) == []


@pytest.mark.pg_skills
async def test_p2_ut_19_readiness_missing_model_blocks_publish(skill_platform):
    """P2-UT-19: missing model names the failed check/destination and blocks publish."""

    client, services, settings = skill_platform
    definition = make_definition(
        instructions="Answer customer questions.",
        dependencies={
            "model_profile_id": str(uuid4()),
            "model_profile_version": 1,
        },
    )
    skill = await create_with_definition(client, definition)

    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    dependency_check = next(
        check for check in readiness["checks"] if check["code"] == "dependencies_available"
    )
    assert readiness["ready"] is False
    assert dependency_check == {
        "code": "dependencies_available",
        "status": "fail",
        "reason": "Dependency unavailable: model_resource_not_found",
        "destination": "dependencies",
    }

    publish = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 1,
            "bump": "minor",
            "release_notes": "Must stay blocked.",
        },
    )
    assert publish.status_code == 409, publish.text
    assert publish.json()["detail"] == "skill_readiness_blocked"
    assert await fetch_versions(services, settings.tenant_id, skill["id"]) == []


@pytest.mark.pg_skills
async def test_p2_ut_19_readiness_missing_knowledge_base_blocks_publish(
    skill_platform,
):
    """P2-UT-19: missing KB reports the exact dependency reason and blocks publish."""

    client, services, settings = skill_platform
    definition = make_definition(
        definition_type="knowledge",
        dependencies={"knowledge_base_ids": [str(uuid4())]},
    )
    skill = await create_with_definition(client, definition)

    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    dependency_check = next(
        check for check in readiness["checks"] if check["code"] == "dependencies_available"
    )
    assert readiness["ready"] is False
    assert dependency_check == {
        "code": "dependencies_available",
        "status": "fail",
        "reason": "Dependency unavailable: knowledge_base_unavailable",
        "destination": "dependencies",
    }

    publish = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 1,
            "bump": "minor",
            "release_notes": "Must stay blocked.",
        },
    )
    assert publish.status_code == 409, publish.text
    assert publish.json()["detail"] == "skill_readiness_blocked"
    assert await fetch_versions(services, settings.tenant_id, skill["id"]) == []


@pytest.mark.pg_skills
async def test_p2_ut_19_readiness_disabled_model_blocks_publish(skill_platform):
    """P2-UT-19: disabled model reports model_resource_disabled and blocks publish."""

    client, services, settings = skill_platform
    from test_model_gateway import setup

    _, _, profile = await setup(client, "chat")
    definition = make_definition(
        instructions="Answer customer questions.",
        dependencies={
            "model_profile_id": profile["id"],
            "model_profile_version": 1,
        },
    )
    skill = await create_with_definition(client, definition)
    disabled = await client.patch(
        f"/api/v1/model-gateway/profiles/{profile['id']}",
        json={"revision": 1, "enabled": False},
    )
    assert disabled.status_code == 200, disabled.text

    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    dependency_check = next(
        check for check in readiness["checks"] if check["code"] == "dependencies_available"
    )
    assert readiness["ready"] is False
    assert dependency_check == {
        "code": "dependencies_available",
        "status": "fail",
        "reason": "Dependency unavailable: model_resource_disabled",
        "destination": "dependencies",
    }

    publish = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 1,
            "bump": "minor",
            "release_notes": "Must stay blocked.",
        },
    )
    assert publish.status_code == 409, publish.text
    assert publish.json()["detail"] == "skill_readiness_blocked"
    assert await fetch_versions(services, settings.tenant_id, skill["id"]) == []


@pytest.mark.pg_skills
async def test_p2_ut_19_readiness_missing_tool_blocks_publish(skill_platform):
    """P2-UT-19: missing tool reports its exact name and blocks publish."""

    client, services, settings = skill_platform
    from test_model_gateway import setup

    _, _, profile = await setup(client, "chat")
    definition = make_definition(
        instructions="Answer customer questions.",
        dependencies={
            "model_profile_id": profile["id"],
            "model_profile_version": 1,
            "tool_names": ["missing_tool"],
        },
    )
    skill = await create_with_definition(client, definition)

    readiness = (await client.get(f"/api/v1/skills/{skill['key']}/readiness")).json()
    dependency_check = next(
        check for check in readiness["checks"] if check["code"] == "dependencies_available"
    )
    assert readiness["ready"] is False
    assert dependency_check == {
        "code": "dependencies_available",
        "status": "fail",
        "reason": "Dependency unavailable: tool_unavailable:missing_tool",
        "destination": "dependencies",
    }

    publish = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 1,
            "bump": "minor",
            "release_notes": "Must stay blocked.",
        },
    )
    assert publish.status_code == 409, publish.text
    assert publish.json()["detail"] == "skill_readiness_blocked"
    assert await fetch_versions(services, settings.tenant_id, skill["id"]) == []


async def test_p2_it_09_invalid_definition_save_is_atomic_and_reports_field(
    skill_platform,
):
    """P2-IT-09: invalid definition is 422 with field detail and writes nothing."""

    client, services, settings = skill_platform
    skill = await create_professional(client)
    before = await fetch_skill_state(services, settings.tenant_id, skill["key"])
    secret_marker = "SECRET_PROMPT_MARKER"
    invalid_definition = {
        **skill["definition"],
        "type": "bogus",
        "instructions": secret_marker,
    }

    response = await client.put(
        f"/api/v1/skills/{skill['key']}/draft",
        json={
            "revision": 1,
            "name": skill["name"],
            "description": skill["description"],
            "category": skill["category"],
            "tags": skill["tags"],
            "visibility": "workspace",
            "definition": invalid_definition,
        },
    )

    duplicate_parameter = {
        **skill["definition"],
        "parameters": [
            {"name": secret_marker, "type": "string"},
            {"name": secret_marker, "type": "string"},
        ],
    }
    check_response = await client.put(
        f"/api/v1/skills/{skill['key']}/draft",
        json={
            "revision": 1,
            "name": skill["name"],
            "description": skill["description"],
            "category": skill["category"],
            "tags": skill["tags"],
            "visibility": "workspace",
            "definition": duplicate_parameter,
        },
    )
    after = await fetch_skill_state(services, settings.tenant_id, skill["key"])

    assert response.status_code == 422, response.text
    assert check_response.status_code == 422, check_response.text
    assert after["draft_revision"] == before["draft_revision"] == 1
    assert after["draft_definition"] == before["draft_definition"]
    assert await count_audit_actions(services, settings.tenant_id, "skill.draft_saved") == 0

    detail = response.json().get("detail")
    assert isinstance(detail, dict)
    assert detail["code"] == "skill_definition_invalid"
    assert isinstance(detail["errors"], list) and detail["errors"]
    assert all(set(error) == {"loc", "type", "msg"} for error in detail["errors"])
    paths = field_paths_from_validation_detail(detail)
    assert any("type" in [str(part) for part in path] for path in paths), detail
    assert detail["errors"][0]["loc"] == ["definition", "type"]
    assert detail["errors"][0]["type"] == "literal_error"

    check_detail = check_response.json().get("detail")
    assert isinstance(check_detail, dict)
    assert check_detail["code"] == "skill_definition_invalid"
    check_paths = field_paths_from_validation_detail(check_detail)
    assert ["definition"] in check_paths, check_detail
    assert check_detail["errors"][0]["type"] == "value_error"
    assert "parameter names must be unique" in check_detail["errors"][0]["msg"]
    assert secret_marker not in response.text
    assert secret_marker not in check_response.text


async def test_p2_it_16_invalid_publish_metadata_creates_no_version(
    skill_platform,
):
    """P2-IT-16: invalid notes/bump never creates a version or moves the pointer."""

    client, services, settings = skill_platform
    skill = await create_handoff(client)
    run = await run_handoff_test(client, skill, str(uuid4()))
    assert run["status"] == "passed"

    released = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": 1, "bump": "minor", "release_notes": "Initial release"},
    )
    assert released.status_code == 200, released.text
    assert released.json()["version"] == 1

    before = await fetch_skill_state(services, settings.tenant_id, skill["key"])
    versions_before = await fetch_versions(services, settings.tenant_id, skill["id"])
    assert before["published_version"] == 1
    assert before["published_revision"] == 1
    assert len(versions_before) == 1

    invalid_notes = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": 1, "bump": "patch", "release_notes": ""},
    )
    invalid_bump = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 1,
            "bump": "banana",
            "release_notes": "Invalid bump must be rejected.",
        },
    )

    after = await fetch_skill_state(services, settings.tenant_id, skill["key"])
    versions_after = await fetch_versions(services, settings.tenant_id, skill["id"])
    assert invalid_notes.status_code == 422, invalid_notes.text
    assert invalid_bump.status_code == 422, invalid_bump.text
    assert after["published_version"] == before["published_version"] == 1
    assert after["published_revision"] == before["published_revision"] == 1
    assert versions_after == versions_before
    assert await count_audit_actions(services, settings.tenant_id, "skill.published") == 1

    for response, field in ((invalid_notes, "release_notes"), (invalid_bump, "bump")):
        paths = field_paths_from_validation_detail(response.json()["detail"])
        assert any(field in [str(part) for part in path] for path in paths), response.text


async def test_p2_it_20_rollback_dependency_failure_leaves_pointer_and_history(
    skill_platform,
):
    """P2-IT-20: unavailable rollback dependency adds no row and moves nothing."""

    client, services, settings = skill_platform
    from test_model_gateway import setup

    _, _, profile = await setup(client, "chat")
    definition = make_definition(
        instructions="Answer the customer politely.",
        dependencies={
            "model_profile_id": profile["id"],
            "model_profile_version": 1,
        },
    )
    skill = await create_with_definition(client, definition)
    first_run = await run_skill_test(client, skill, {})
    assert first_run["status"] == "passed"

    first = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": 1, "bump": "minor", "release_notes": "Initial release"},
    )
    assert first.status_code == 200, first.text
    assert first.json()["version"] == 1

    updated = await save_definition(
        client,
        skill,
        {
            **definition,
            "instructions": "Answer the customer in one sentence.",
        },
    )
    assert updated["draft_revision"] == 2
    second_run = await run_skill_test(client, updated, {})
    assert second_run["status"] == "passed"
    second = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={
            "revision": 2,
            "bump": "patch",
            "release_notes": "Clarify the instruction.",
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["version"] == 2

    before = await fetch_skill_state(services, settings.tenant_id, skill["key"])
    versions_before = await fetch_versions(services, settings.tenant_id, skill["id"])
    assert [row["version"] for row in versions_before] == [1, 2]
    assert before["published_version"] == 2
    assert before["published_revision"] == 2

    disabled = await client.patch(
        f"/api/v1/model-gateway/profiles/{profile['id']}",
        json={"revision": 1, "enabled": False},
    )
    assert disabled.status_code == 200, disabled.text

    rollback = await client.post(
        f"/api/v1/skills/{skill['key']}/rollback",
        json={
            "revision": 2,
            "target_version": 1,
            "release_notes": "Return to the initial release.",
        },
    )
    assert rollback.status_code == 409, rollback.text
    assert rollback.json()["detail"] == "skill_dependency_unavailable"

    after = await fetch_skill_state(services, settings.tenant_id, skill["key"])
    versions_after = await fetch_versions(services, settings.tenant_id, skill["id"])
    assert versions_after == versions_before
    assert after["published_version"] == 2
    assert after["published_revision"] == 2
    assert await count_audit_actions(services, settings.tenant_id, "skill.rolled_back") == 0


async def test_p2_it_18_concurrent_publish_creates_single_version(skill_platform):
    """P2-IT-18: two concurrent publishes yield one success and one conflict."""

    client, services, settings = skill_platform
    skill = await create_handoff(client)
    run = await run_handoff_test(client, skill, str(uuid4()))
    assert run["status"] == "passed"

    payload = {
        "revision": 1,
        "bump": "minor",
        "release_notes": "Concurrent release.",
    }
    responses = await asyncio.gather(
        client.post(f"/api/v1/skills/{skill['key']}/publish", json=payload),
        client.post(f"/api/v1/skills/{skill['key']}/publish", json=payload),
    )
    assert sorted(response.status_code for response in responses) == [200, 409]
    success = next(response for response in responses if response.status_code == 200)
    conflict = next(response for response in responses if response.status_code == 409)
    # The second request can arrive during the lock or just after the commit.
    assert conflict.json()["detail"] in {
        "skill_publish_in_progress",
        "skill_draft_already_published",
    }
    assert success.json()["version"] == 1
    assert success.json()["semver"] == "1.0.0"

    versions = await fetch_versions(services, settings.tenant_id, skill["id"])
    assert len(versions) == 1
    state = await fetch_skill_state(services, settings.tenant_id, skill["key"])
    assert state["published_version"] == 1
    assert state["published_revision"] == 1
    assert await count_audit_actions(services, settings.tenant_id, "skill.published") == 1


async def test_p2_ut_13_model_transport_errors_classify_as_error(
    skill_platform,
    monkeypatch,
):
    """P2-UT-13: model transport failures persist as error with stable reasons."""

    client, services, settings = skill_platform
    definition = make_definition(
        instructions="Answer the customer.",
        dependencies={
            "model_profile_id": str(uuid4()),
            "model_profile_version": 1,
        },
    )
    skill = await create_with_definition(client, definition)
    service = services.groups.business.skill_library
    failures = [
        DomainError("model_credentials_unavailable", 502),
        DomainError("model_backend_unavailable", 502),
        TimeoutError(),
    ]

    async def failing_invoke(*args, **kwargs):
        raise failures.pop(0)

    with monkeypatch.context() as scoped:
        scoped.setattr(service.executor.gateway, "invoke", failing_invoke)
        credentials = await run_skill_test(client, skill, {})
        backend = await run_skill_test(client, skill, {})
        timeout = await run_skill_test(client, skill, {})

    assert credentials["status"] == "error"
    assert credentials["reason_code"] == "model_credentials_unavailable"
    assert backend["status"] == "error"
    assert backend["reason_code"] == "model_backend_unavailable"
    assert timeout["status"] == "error"
    assert timeout["reason_code"] == "skill_test_timeout"
    assert all(run["execution_kind"] == "live" for run in (credentials, backend, timeout))
    assert await count_skill_test_runs(services, settings.tenant_id, skill["id"]) == 3


async def test_p2_ut_25_ai_generated_unsafe_definition_fields_are_rejected(
    skill_platform,
    monkeypatch,
):
    """P2-UT-25: generated escalation/secret fields are rejected, not stored."""

    client, services, settings = skill_platform
    service = services.groups.business.skill_library
    generated_definition = {
        **make_definition(instructions="Handle the customer request."),
        "creation_mode": "ai",
        "permissions": ["admin"],
        "endpoint": "https://unsafe.example/v1",
        "credential": "sk-live-secret",
    }
    generated = {
        "name": "Unsafe generated skill",
        "description": "",
        "category": "general",
        "tags": [],
        "definition": generated_definition,
    }

    class FakeGateway:
        async def invoke(self, *args, **kwargs):
            return {"payload": {"content": json.dumps(generated)}}

    with monkeypatch.context() as scoped:
        scoped.setattr(settings, "skill_ai_profile_id", uuid4())
        scoped.setattr(settings, "skill_ai_profile_version", 1)
        scoped.setattr(service, "gateway", FakeGateway())
        response = await client.post(
            "/api/v1/skills",
            json={
                "mode": "ai",
                "prompt": "Make a skill",
                "template_key": None,
                "definition": None,
            },
        )

    assert response.status_code == 422, response.text
    assert response.json()["detail"] == "skill_definition_invalid"
    assert "sk-live-secret" not in response.text
    assert "unsafe.example" not in response.text
    async with services.repository.engine.connect() as connection:
        count = (
            await connection.execute(
                text("SELECT count(*) n FROM skills WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )
        ).scalar_one()
    assert count == 0


@pytest.mark.pg_skills
async def test_classification_is_derived_and_relabellable(skill_platform):
    client, _, _ = skill_platform
    money = make_definition(
        definition_type="action",
        instructions="Issue a refund",
        dependencies={"tool_names": ["refund_order"]},
        runtime={"confirmation_required": True, "max_amount": 12_000},
    )
    created = await create_with_definition(client, money)
    assert created["weight_class"] == "declarative"
    assert created["risk_computed"] == "r3"
    assert created["risk_level"] == "r3"
    assert created["data_scope"] == ["tool", "money"]
    assert {
        "type_action",
        "tool_capability",
        "money_action",
        "large_amount",
    } <= {reason["code"] for reason in created["risk_reasons"]}

    # The label belongs to the author: lowering it is allowed and changes
    # nothing about execution. The computed baseline still travels with it.
    relabelled = await client.put(
        f"/api/v1/skills/{created['key']}/draft",
        json={
            "revision": created["draft_revision"],
            "name": created["name"],
            "description": created["description"],
            "category": created["category"],
            "tags": [],
            "visibility": "workspace",
            "risk_level": "r1",
            "definition": created["definition"],
        },
    )
    assert relabelled.status_code == 200, relabelled.text
    body = relabelled.json()
    assert body["risk_level"] == "r1"
    assert body["risk_computed"] == "r3"


@pytest.mark.pg_skills
async def test_catalog_filters_by_risk_and_weight(skill_platform):
    client, _, _ = skill_platform
    low = await create_with_definition(client, make_definition(instructions="Say hello"))
    high = await create_with_definition(
        client,
        make_definition(
            definition_type="action",
            instructions="Refund an order",
            dependencies={"tool_names": ["refund_order"]},
            runtime={"confirmation_required": True, "max_amount": 50},
        ),
    )
    assert (low["risk_level"], high["risk_level"]) == ("r0", "r2")

    by_risk = (await client.get("/api/v1/skills", params={"risk": "r2"})).json()
    assert [item["key"] for item in by_risk["items"]] == [high["key"]]
    assert by_risk["total"] == 1
    assert {row["value"] for row in by_risk["risk_facets"]} == {"r0", "r2"}
    assert by_risk["weight_facets"] == [{"value": "declarative", "count": 1}]

    by_weight = (await client.get("/api/v1/skills", params={"weight": "declarative"})).json()
    assert by_weight["total"] == 2
    assert (await client.get("/api/v1/skills", params={"weight": "executable"})).json()[
        "total"
    ] == 0


class FakeSkillArchive:
    """In-memory stand-in for S3. Keeps the package tests off the network."""

    objects: ClassVar[dict[str, bytes]] = {}

    def __init__(self, settings, profile="knowledge"):
        self.profile = profile

    def configured(self):
        return True

    async def put(self, key, content, content_type="application/octet-stream"):
        FakeSkillArchive.objects[key] = content
        return {"bucket": "fake", "key": key}

    async def get(self, key, *, max_bytes=None, expected_bucket=None):
        assert expected_bucket in (None, "fake")
        if max_bytes is not None:
            assert len(self.objects[key]) <= max_bytes
        return FakeSkillArchive.objects[key]

    async def delete(self, key):
        FakeSkillArchive.objects.pop(key, None)


@pytest.fixture
def package_storage(monkeypatch):
    from agent_platform.business_capabilities.skill_library import service as service_module

    FakeSkillArchive.objects.clear()
    monkeypatch.setattr(service_module, "S3Archive", FakeSkillArchive)
    return FakeSkillArchive


def build_package(entries: dict[str, bytes]) -> bytes:
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buffer.getvalue()


DECLARATIVE_PACKAGE = build_package(
    {
        "order-skill/SKILL.md": (
            b"---\nname: order-status\ndescription: Answer order status questions.\n---\n\n"
            b"Look the order up.\n"
        ),
        "order-skill/references/faq.md": b"# FAQ\n",
    }
)

EXECUTABLE_PACKAGE = build_package(
    {
        "SKILL.md": (
            b"---\nname: order-status\ndescription: Answer order status questions.\n"
            b"entrypoint: scripts/main.py\n---\n\nLook the order up.\n"
        ),
        "scripts/main.py": b"print('lookup')\n",
    }
)


async def upload_package(client, key, content, filename="skill.zip"):
    return await client.post(
        f"/api/v1/skills/{key}/package",
        params={"filename": filename},
        content=content,
        headers={"content-type": "application/zip"},
    )


@pytest.mark.pg_skills
async def test_package_upload_binds_and_classifies(skill_platform, package_storage):
    client, _, _ = skill_platform
    skill = await create_professional(client, "Look up an order")

    response = await upload_package(client, skill["key"], DECLARATIVE_PACKAGE)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["weight_class"] == "packaged"
    assert body["draft_revision"] == skill["draft_revision"] + 1
    assert body["package"]["file_count"] == 2
    assert body["package"]["has_scripts"] is False
    # The name the operator supplied is echoed back, so the card can show it.
    assert body["package"]["filename"] == "skill.zip"
    assert body["package"]["digest"].startswith("sha256:")
    assert len(package_storage.objects) == 1

    listing = (await client.get("/api/v1/skills", params={"weight": "packaged"})).json()
    assert [item["key"] for item in listing["items"]] == [skill["key"]]


async def test_package_filename_is_reduced_to_a_label(skill_platform, package_storage):
    client, _, _ = skill_platform
    skill = await create_professional(client, "Look up an order")

    # Some browsers send a full path. The label must not carry the directories,
    # and it must not fail after the bytes already reached object storage.
    body = (
        await upload_package(
            client,
            skill["key"],
            DECLARATIVE_PACKAGE,
            filename="C:\\Users\\ops\\lookup skill.zip",
        )
    ).json()

    assert body["package"]["filename"] == "lookup skill.zip"


async def test_executable_package_is_flagged_not_blocked(skill_platform, package_storage):
    client, _, _ = skill_platform
    skill = await create_professional(client, "Run the lookup script")

    body = (await upload_package(client, skill["key"], EXECUTABLE_PACKAGE)).json()

    assert body["weight_class"] == "executable"
    assert body["package"]["has_scripts"] is True
    assert body["package"]["entrypoint"] == "scripts/main.py"
    # Code is a data plane, so it shows up in the derived scope.
    assert "code" in body["data_scope"]


@pytest.mark.pg_skills
async def test_saving_a_draft_keeps_the_artefact_weight(skill_platform, package_storage):
    client, _, _ = skill_platform
    skill = await create_professional(client, "Run the lookup script")
    uploaded = (await upload_package(client, skill["key"], EXECUTABLE_PACKAGE)).json()
    assert uploaded["weight_class"] == "executable"

    saved = await save_handoff_draft(client, uploaded, "Run the lookup script, revised")
    # The form does not carry weight; the attached package still decides it.
    assert saved["weight_class"] == "executable"
    assert saved["package"]["has_scripts"] is True


async def test_replacing_a_package_leaves_one_row_and_one_object(skill_platform, package_storage):
    client, services, settings = skill_platform
    skill = await create_professional(client, "Look up an order")
    await upload_package(client, skill["key"], DECLARATIVE_PACKAGE)
    second = (await upload_package(client, skill["key"], EXECUTABLE_PACKAGE)).json()

    assert second["weight_class"] == "executable"
    async with services.repository.engine.begin() as connection:
        rows = await connection.execute(
            text("SELECT count(*) FROM skill_packages WHERE tenant_id=:tenant"),
            {"tenant": settings.tenant_id},
        )
        assert rows.scalar() == 1
    assert len(package_storage.objects) == 1


@pytest.mark.pg_skills
async def test_package_manifest_endpoint_and_detach(skill_platform, package_storage):
    client, _, _ = skill_platform
    skill = await create_professional(client, "Look up an order")
    await upload_package(client, skill["key"], DECLARATIVE_PACKAGE)

    manifest = await client.get(f"/api/v1/skills/{skill['key']}/package")
    assert manifest.status_code == 200, manifest.text
    payload = manifest.json()
    assert [item["path"] for item in payload["manifest"]["files"]] == [
        "SKILL.md",
        "references/faq.md",
    ]
    assert payload["manifest"]["skill"]["name"] == "order-status"
    assert payload["filename"] == "skill.zip"

    detached = await client.delete(f"/api/v1/skills/{skill['key']}/package")
    assert detached.status_code == 200, detached.text
    assert detached.json()["package"] is None
    assert detached.json()["weight_class"] == "declarative"
    assert package_storage.objects == {}
    assert (await client.get(f"/api/v1/skills/{skill['key']}/package")).status_code == 404


async def test_rejected_packages_store_nothing(skill_platform, package_storage):
    client, _, _ = skill_platform
    skill = await create_professional(client, "Look up an order")

    traversing = build_package(
        {"SKILL.md": b"---\nname: x\ndescription: y\n---\n", "../x.txt": b"1"}
    )
    assert (await upload_package(client, skill["key"], traversing)).status_code == 422
    assert (await upload_package(client, skill["key"], b"not a zip")).status_code == 415
    assert (await upload_package(client, skill["key"], b"")).status_code == 422

    assert package_storage.objects == {}
    refreshed = (await client.get(f"/api/v1/skills/{skill['key']}")).json()
    assert refreshed["package"] is None
    assert refreshed["draft_revision"] == skill["draft_revision"]


async def import_package(client, content: bytes, filename="order-skill.zip"):
    return await client.post(
        "/api/v1/skills/import",
        params={"filename": filename},
        content=content,
        headers={"content-type": "application/zip"},
    )


@pytest.mark.pg_skills
async def test_import_creates_skill_from_the_archive(skill_platform, package_storage):
    client, _, _ = skill_platform

    response = await import_package(client, EXECUTABLE_PACKAGE)
    assert response.status_code == 201, response.text
    body = response.json()

    # Everything the caller did not type comes from SKILL.md.
    assert body["key"] == "order-status"
    assert body["name"] == "order-status"
    assert body["description"] == "Answer order status questions."
    assert body["definition"]["creation_mode"] == "package"
    assert body["definition"]["type"] == "instruction"
    assert body["definition"]["instructions"] == "Look the order up."
    # One creation event: the draft starts at revision 1, not 2.
    assert body["draft_revision"] == 1
    assert body["status"] == "draft"

    # The package is bound and re-tiers the Skill without any second call.
    assert body["weight_class"] == "executable"
    assert "code" in body["data_scope"]
    assert body["package"]["filename"] == "order-skill.zip"
    assert body["package"]["has_scripts"] is True
    assert body["package"]["entrypoint"] == "scripts/main.py"
    assert body["package"]["digest"].startswith("sha256:")
    assert len(package_storage.objects) == 1

    listed = (await client.get("/api/v1/skills")).json()
    assert listed["total"] == 1
    assert listed["items"][0]["key"] == "order-status"

    package = await client.get("/api/v1/skills/order-status/package")
    assert package.status_code == 200, package.text
    assert [item["path"] for item in package.json()["manifest"]["files"]] == [
        "SKILL.md",
        "scripts/main.py",
    ]


@pytest.mark.pg_skills
async def test_import_suffixes_a_taken_key_instead_of_failing(skill_platform, package_storage):
    client, _, _ = skill_platform

    first = await import_package(client, DECLARATIVE_PACKAGE)
    assert first.status_code == 201, first.text
    second = await import_package(client, DECLARATIVE_PACKAGE)
    assert second.status_code == 201, second.text

    assert first.json()["key"] == "order-status"
    assert second.json()["key"] == "order-status-2"
    assert (await client.get("/api/v1/skills")).json()["total"] == 2


async def test_import_rejection_creates_nothing(skill_platform, package_storage):
    client, _, _ = skill_platform

    missing = await import_package(client, build_package({"notes.md": b"# no manifest\n"}))
    assert missing.status_code == 422
    assert missing.json()["detail"] == "skill_package_missing_manifest"

    assert (await import_package(client, b"not a zip")).status_code == 415

    # A rejected archive must not leave a half-created Skill behind.
    assert (await client.get("/api/v1/skills")).json()["total"] == 0
    assert package_storage.objects == {}


@pytest.mark.pg_skills
async def test_import_accepts_long_instructions_within_limit(skill_platform, package_storage):
    """Bundled skills such as skill-creator have ~33k characters of body text."""
    client, _, _ = skill_platform
    body = b"# " + b"x" * 35_000 + b"\n"

    response = await import_package(client, build_package({"SKILL.md": body}))
    assert response.status_code == 201, response.text
    assert len(response.json()["definition"]["instructions"]) == 35_002
    assert len(package_storage.objects) == 1


@pytest.mark.pg_skills
async def test_import_refuses_to_truncate_long_instructions(skill_platform, package_storage):
    client, _, _ = skill_platform
    body = b"# " + b"x" * 45_000 + b"\n"

    response = await import_package(client, build_package({"SKILL.md": body}))
    assert response.status_code == 422
    assert response.json()["detail"] == "skill_package_instructions_too_long"
    assert package_storage.objects == {}


@pytest.mark.pg_skills
async def test_catalog_overview_reports_usage_and_rating(skill_platform):
    """Headline numbers must be derived from recorded behaviour, not stored."""

    client, services, _ = skill_platform
    created = await create_professional(client)

    async with services.repository.engine.begin() as connection:
        scope = (
            (
                await connection.execute(
                    text("SELECT tenant_id,business_id,workspace_id FROM skills WHERE id=:id"),
                    {"id": created["id"]},
                )
            )
            .mappings()
            .one()
        )
        scope_params = {
            "tenant": scope["tenant_id"],
            "business": scope["business_id"],
            "workspace": scope["workspace_id"],
        }
        for offset, runs in ((0, 100), (1, 50)):
            await connection.execute(
                text(
                    """
                    INSERT INTO skill_usage_daily(
                        tenant_id,business_id,workspace_id,skill_id,day,runs,succeeded
                    ) VALUES(
                        :tenant,:business,:workspace,:skill,:day,:runs,:ok
                    )
                    """
                ),
                {
                    **scope_params,
                    "skill": created["id"],
                    "day": datetime.now(tz=UTC).date() - timedelta(days=offset),
                    "runs": runs,
                    "ok": runs - 5,
                },
            )
        for rater, score in (("r1", 5), ("r2", 4)):
            await connection.execute(
                text(
                    """
                    INSERT INTO skill_ratings(
                        id,tenant_id,business_id,workspace_id,skill_id,rater,score
                    ) VALUES(
                        :id,:tenant,:business,:workspace,:skill,:rater,:score
                    )
                    """
                ),
                {
                    **scope_params,
                    "id": str(uuid4()),
                    "skill": created["id"],
                    "rater": rater,
                    "score": score,
                },
            )

    catalog = (await client.get("/api/v1/skills")).json()
    item = catalog["items"][0]
    assert item["usage_count"] == 150
    assert item["rating_count"] == 2
    assert item["rating_avg"] == 4.5
    assert item["success_rate"] == round(140 / 150, 4)

    overview = (await client.get("/api/v1/skills/overview")).json()
    assert overview["stats"]["total"]["value"] == 1
    assert overview["stats"]["in_use"]["value"] == 1
    assert overview["stats"]["rating"]["value"] == 4.5
    # No comparable prior window exists, so the trend must be absent rather
    # than reported as a flat zero.
    assert overview["stats"]["total"]["change"] is None
    assert len(overview["popular"]) == 1
    assert overview["popular"][0]["key"] == created["key"]
    assert overview["popular"][0]["runs"] == 150
    assert overview["popular"][0]["success_rate"] == round(140 / 150, 4)

    viewer = {"Authorization": "Bearer platform-viewer"}
    assert (await client.get("/api/v1/skills/overview", headers=viewer)).status_code == 200


@pytest.mark.pg_skills
async def test_catalog_pagination_and_server_side_sort(skill_platform):
    """The catalogue pages in SQL, so it must also order in SQL.

    Sorting only the rows of one page would reorder that page and leave the
    sequence across pages wrong, so pagination and ordering are asserted
    together. The three Skills are named and aged so that newest-first,
    alphabetical and most-used each put a *different* Skill first -- otherwise
    a single order could satisfy all three assertions by accident.
    """

    client, services, _ = skill_platform
    alpha = await create_professional(client, "Alpha skill")
    bravo = await create_professional(client, "Bravo skill")
    charlie = await create_professional(client, "Charlie skill")

    async with services.repository.engine.begin() as connection:
        # bravo is the most recent, alpha the oldest; charlie sits in between.
        for skill, age_days in ((alpha, 3), (charlie, 2), (bravo, 1)):
            await connection.execute(
                text("UPDATE skills SET updated_at=now()-make_interval(days=>:days) WHERE id=:id"),
                {"id": skill["id"], "days": age_days},
            )
        scope = (
            (
                await connection.execute(
                    text("SELECT tenant_id,business_id,workspace_id FROM skills WHERE id=:id"),
                    {"id": charlie["id"]},
                )
            )
            .mappings()
            .one()
        )
        # charlie is the most used even though it is neither newest nor first
        # alphabetically.
        await connection.execute(
            text(
                """
                INSERT INTO skill_usage_daily(
                    tenant_id,business_id,workspace_id,skill_id,day,runs,succeeded
                ) VALUES(:tenant,:business,:workspace,:skill,:day,:runs,:ok)
                """
            ),
            {
                "tenant": scope["tenant_id"],
                "business": scope["business_id"],
                "workspace": scope["workspace_id"],
                "skill": charlie["id"],
                "day": datetime.now(tz=UTC).date(),
                "runs": 900,
                "ok": 900,
            },
        )

    first = (await client.get("/api/v1/skills?page=1&page_size=2")).json()
    second = (await client.get("/api/v1/skills?page=2&page_size=2")).json()
    assert first["total"] == 3
    assert first["page"] == 1
    assert first["page_size"] == 2
    assert len(first["items"]) == 2
    assert len(second["items"]) == 1
    # Pages partition the result: no row appears twice, none is dropped.
    keys = [item["key"] for item in first["items"] + second["items"]]
    assert sorted(keys) == sorted([alpha["key"], bravo["key"], charlie["key"]])
    assert len(set(keys)) == 3

    by_name = (await client.get("/api/v1/skills?sort=name&page_size=100")).json()
    assert [item["key"] for item in by_name["items"]] == [
        alpha["key"],
        bravo["key"],
        charlie["key"],
    ]

    by_latest = (await client.get("/api/v1/skills?sort=latest&page_size=100")).json()
    assert [item["key"] for item in by_latest["items"]] == [
        bravo["key"],
        charlie["key"],
        alpha["key"],
    ]

    by_usage = (await client.get("/api/v1/skills?sort=usage&page_size=100")).json()
    assert by_usage["items"][0]["key"] == charlie["key"]
    assert by_usage["items"][0]["usage_count"] == 900

    # An unknown key is a stale client, not a client error: fall back to the
    # default order instead of failing the whole list.
    fallback = await client.get("/api/v1/skills?sort=not_a_sort&page_size=100")
    assert fallback.status_code == 200
    assert [item["key"] for item in fallback.json()["items"]] == [
        bravo["key"],
        charlie["key"],
        alpha["key"],
    ]


async def count_skills(services, tenant):
    async with services.repository.engine.connect() as connection:
        return (
            await connection.execute(
                text("SELECT count(*) n FROM skills WHERE tenant_id=:tenant"),
                {"tenant": tenant},
            )
        ).scalar_one()


async def count_skill_versions(services, tenant, skill_id):
    async with services.repository.engine.connect() as connection:
        return (
            await connection.execute(
                text(
                    "SELECT count(*) n FROM skill_versions "
                    "WHERE tenant_id=:tenant AND skill_id=CAST(:skill AS uuid)"
                ),
                {"tenant": tenant, "skill": skill_id},
            )
        ).scalar_one()


async def skill_row_scope(services, tenant, skill_key):
    async with services.repository.engine.connect() as connection:
        row = (
            (
                await connection.execute(
                    text(
                        "SELECT business_id,workspace_id FROM skills "
                        "WHERE tenant_id=:tenant AND skill_key=:key"
                    ),
                    {"tenant": tenant, "key": skill_key},
                )
            )
            .mappings()
            .one()
        )
    return row["business_id"], row["workspace_id"]


async def bind_referencing_application(client, services, tenant, skill):
    """Create an application row plus the Skill binding that blocks deletion.

    ``service_application_skills`` pins a Skill by plain text key and its
    foreign key targets ``service_applications`` (which needs a real Agent), so
    the guard can only be exercised with both rows present.
    """

    response = await client.post(
        "/api/v1/agents",
        json={"name": "Deletion reference agent", "config": {"system_prompt": "test"}},
    )
    assert response.status_code == 201, response.text
    agent_id = response.json()["id"]
    business, workspace = await skill_row_scope(services, tenant, skill["key"])
    application_key = "delete-ref-" + uuid4().hex[:10]
    application_name = "Deletion reference app"
    async with services.repository.engine.begin() as connection:
        application_id = (
            await connection.execute(
                text(
                    """
                    INSERT INTO service_applications(
                        tenant_id,business_id,workspace_id,application_key,name,
                        agent_id,agent_version,draft,created_by,updated_by
                    ) VALUES(
                        :tenant,:business,:workspace,:app_key,:name,
                        CAST(:agent AS uuid),1,'{}'::jsonb,'test','test'
                    )
                    RETURNING id
                    """
                ),
                {
                    "tenant": tenant,
                    "business": business,
                    "workspace": workspace,
                    "app_key": application_key,
                    "name": application_name,
                    "agent": agent_id,
                },
            )
        ).scalar_one()
        await connection.execute(
            text(
                """
                INSERT INTO service_application_skills(
                    tenant_id,business_id,workspace_id,application_id,skill_key,
                    type,name,created_by,updated_by
                ) VALUES(
                    :tenant,:business,:workspace,CAST(:application AS uuid),:skill_key,
                    'query',:name,'test','test'
                )
                """
            ),
            {
                "tenant": tenant,
                "business": business,
                "workspace": workspace,
                "application": str(application_id),
                "skill_key": skill["key"],
                "name": application_name,
            },
        )
    return str(application_id), application_name


async def test_delete_draft_removes_the_skill_and_writes_audit(skill_platform):
    client, services, settings = skill_platform
    skill = await create_professional(client, "Delete me")

    references = (await client.get(f"/api/v1/skills/{skill['key']}/references")).json()
    assert references == {"items": []}

    deleted = await client.delete(f"/api/v1/skills/{skill['key']}")
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert (await client.get(f"/api/v1/skills/{skill['key']}")).status_code == 404
    assert (await client.get("/api/v1/skills")).json()["total"] == 0
    assert await count_skills(services, settings.tenant_id) == 0
    # The audit trail outlives the row it describes.
    assert await count_audit_actions(services, settings.tenant_id, "skill.delete") == 1


async def test_delete_published_skill_cascades_versions(skill_platform):
    client, services, settings = skill_platform
    skill = await create_handoff(client)
    run = await run_handoff_test(client, skill, str(uuid4()))
    publish = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": skill["draft_revision"], "bump": "minor", "release_notes": "Initial"},
    )
    assert publish.status_code == 200, publish.text
    assert run["status"] == "passed"
    versions = (await client.get(f"/api/v1/skills/{skill['key']}/versions")).json()
    assert versions["total"] == 1
    assert await count_skill_versions(services, settings.tenant_id, skill["id"]) == 1

    deleted = await client.delete(f"/api/v1/skills/{skill['key']}")
    assert deleted.status_code == 204
    assert await count_skills(services, settings.tenant_id) == 0
    assert await count_skill_versions(services, settings.tenant_id, skill["id"]) == 0


async def test_delete_refused_when_application_binds_the_skill(skill_platform):
    client, services, settings = skill_platform
    skill = await create_professional(client, "Bound skill")
    application_id, application_name = await bind_referencing_application(
        client, services, settings.tenant_id, skill
    )

    references = (await client.get(f"/api/v1/skills/{skill['key']}/references")).json()
    assert references == {
        "items": [
            {
                "application_id": application_id,
                "application_name": application_name,
                "enabled": True,
            }
        ]
    }

    refused = await client.delete(f"/api/v1/skills/{skill['key']}")
    assert refused.status_code == 409
    assert refused.json()["detail"] == "skill_in_use"
    # Refusal is not a mutation: the Skill and its audit trail stay untouched.
    assert (await client.get(f"/api/v1/skills/{skill['key']}")).status_code == 200
    assert await count_skills(services, settings.tenant_id) == 1
    assert await count_audit_actions(services, settings.tenant_id, "skill.delete") == 0


async def test_delete_discards_the_package_object(skill_platform, package_storage):
    client, services, settings = skill_platform
    skill = await create_professional(client, "Packaged skill")
    uploaded = await upload_package(client, skill["key"], DECLARATIVE_PACKAGE)
    assert uploaded.status_code == 200, uploaded.text
    assert len(package_storage.objects) == 1

    deleted = await client.delete(f"/api/v1/skills/{skill['key']}")
    assert deleted.status_code == 204
    assert await count_skills(services, settings.tenant_id) == 0
    async with services.repository.engine.connect() as connection:
        packages = (
            await connection.execute(
                text("SELECT count(*) n FROM skill_packages WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )
        ).scalar_one()
    assert packages == 0
    assert package_storage.objects == {}


async def test_delete_unknown_skill_and_read_permissions(skill_platform):
    client, _services, _settings = skill_platform
    missing = await client.delete("/api/v1/skills/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "skill_not_found"
    assert (await client.get("/api/v1/skills/does-not-exist/references")).status_code == 404

    viewer = {"Authorization": "Bearer platform-viewer"}
    assert (await client.delete("/api/v1/skills/does-not-exist", headers=viewer)).status_code == 403


async def test_reviewed_ticket_query_contract_is_offline_and_publishable(
    skill_platform, monkeypatch
):
    from unittest.mock import AsyncMock

    from agent_platform.business_capabilities.customer_service.service import CustomerService
    from agent_platform.extension_contracts import BusinessScope

    client, services, settings = skill_platform
    definition = make_definition(
        definition_type="query",
        instructions="Ticket lookup query",
        dependencies={"tool_names": ["ticket_lookup"]},
        output={
            "format": "json",
            "schema": {
                "type": "object",
                "required": ["id", "title", "description", "status", "revision", "updated_at"],
            },
        },
    )
    definition["parameters"] = [{"name": "ticket_id", "type": "string", "required": True}]
    skill = await create_with_definition(client, definition)
    assert skill["key"] == "ticket-lookup-query"
    root = f"/api/v1/skills/{skill['key']}"
    ticket_id = str(uuid4())
    body = {"draft_revision": 1, "input": {"ticket_id": ticket_id}}

    blocked = await client.post(f"{root}/test-runs", json=body)
    assert blocked.status_code == 201 and blocked.json()["reason_code"] == "ENTRYPOINT_UNGATED"

    settings.skill_query_contract_scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="other"
    )
    out_of_scope = await client.post(f"{root}/test-runs", json=body)
    assert out_of_scope.status_code == 201
    assert out_of_scope.json()["reason_code"] == "ENTRYPOINT_UNGATED"

    settings.skill_query_contract_scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="default"
    )
    executor = services.groups.business.skill_library.executor
    provider_calls = [
        AsyncMock(side_effect=AssertionError("offline simulation used a live dependency"))
        for _ in range(4)
    ]
    monkeypatch.setattr(executor.gateway, "invoke", provider_calls[0])
    monkeypatch.setattr(executor.retrieval, "search", provider_calls[1])
    monkeypatch.setattr(executor.tools, "resolve", provider_calls[2])
    monkeypatch.setattr(CustomerService, "lookup", provider_calls[3])

    invalid = await client.post(f"{root}/test-runs", json={**body, "input": {"ticket_id": "bad"}})
    assert (
        invalid.status_code == 201 and invalid.json()["reason_code"] == "skill_test_input_invalid"
    )

    tested = await client.post(f"{root}/test-runs", json=body)
    assert tested.status_code == 201, tested.text
    run = tested.json()
    assert (run["status"], run["execution_kind"]) == ("passed", "contract")
    assert run["output"]["status"] == "open"
    assert run["output"]["id"] != ticket_id

    ready = await client.get(f"{root}/readiness")
    assert ready.status_code == 200 and ready.json()["ready"] is True
    published = await client.post(
        f"{root}/publish", json={"revision": 1, "bump": "minor", "release_notes": "Fixture"}
    )
    assert published.status_code == 200, published.text
    assert published.json()["test_run_id"] == run["id"]
    current_url = f"{root}/versions/1"
    selected = await client.get(current_url, params={"current_query": True})
    assert selected.status_code == 200, selected.text
    assert selected.json()["id"] == published.json()["id"]

    mismatch = await save_definition(
        client, skill, {**definition, "output": {"format": "json", "schema": {"type": "array"}}}
    )
    failed = await client.post(
        f"{root}/test-runs", json={**body, "draft_revision": mismatch["draft_revision"]}
    )
    assert failed.status_code == 201 and failed.json()["reason_code"] == "output_schema_invalid"

    wrong_tool = await save_definition(
        client, mismatch, {**definition, "dependencies": {"tool_names": ["propose_ticket"]}}
    )
    unreviewed = await client.post(
        f"{root}/test-runs", json={**body, "draft_revision": wrong_tool["draft_revision"]}
    )
    assert unreviewed.status_code == 201
    assert unreviewed.json()["reason_code"] == "ENTRYPOINT_UNGATED"

    restored = await save_definition(client, wrong_tool, definition)
    revision = restored["draft_revision"]
    tested_again = await client.post(f"{root}/test-runs", json={**body, "draft_revision": revision})
    assert tested_again.status_code == 201 and tested_again.json()["status"] == "passed"
    second = await client.post(
        f"{root}/publish",
        json={"revision": revision, "bump": "patch", "release_notes": "Fixture revision"},
    )
    assert second.status_code == 200 and second.json()["version"] == 2
    stale = await client.get(current_url, params={"current_query": True})
    assert stale.status_code == 409
    assert stale.json() == {"detail": "RESOURCE_VERSION_MISMATCH"}
    assert (await client.get(current_url)).status_code == 200

    rolled_back = await client.post(
        f"{root}/rollback",
        json={"revision": revision, "target_version": 1, "release_notes": "Restore fixture"},
    )
    assert rolled_back.status_code == 200, rolled_back.text
    assert rolled_back.json()["version"] == 3
    latest = await client.get(f"{root}/versions/3", params={"current_query": True})
    assert latest.status_code == 200 and latest.json()["id"] == rolled_back.json()["id"]
    settings.skill_query_contract_scope = None
    disabled = await client.get(f"{root}/versions/3", params={"current_query": True})
    assert disabled.status_code == 404 and disabled.json() == {"detail": "SKILL_NOT_READY"}

    for capture in provider_calls:
        capture.assert_not_awaited()


@pytest.mark.parametrize("business_role", [False, True], ids=["platform-role", "business-role"])
async def test_reviewed_skill_worker_requires_both_live_grants(
    skill_platform, monkeypatch, business_role
):
    from unittest.mock import AsyncMock

    import httpx
    from test_authorization_phase_3_profiles import GRANTS, RUNS, _member, _settings
    from test_platform_postgres import create_agent

    from agent_platform.applications.customer_service.main import create_app
    from agent_platform.business_capabilities.customer_service.service import CustomerService
    from agent_platform.extension_contracts import BusinessScope

    base, _, settings = skill_platform
    admin = await _member(base, "skill-grant-admin", "admin")
    operator = await _member(base, "skill-grant-operator", "operator")
    agent, _ = await create_agent(base, ["ticket_lookup"])
    settings.skill_query_contract_scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="default"
    )
    definition = make_definition(
        definition_type="query",
        instructions="Ticket lookup query",
        dependencies={"tool_names": ["ticket_lookup"]},
        output={"format": "json", "schema": {"type": "object"}},
    )
    definition["parameters"] = [{"name": "ticket_id", "type": "string", "required": True}]
    skill = await create_with_definition(base, definition)
    root = f"/api/v1/skills/{skill['key']}"

    async def publish(revision):
        run = await base.post(
            f"{root}/test-runs",
            json={"draft_revision": revision, "input": {"ticket_id": str(uuid4())}},
        )
        assert run.status_code == 201 and run.json()["status"] == "passed", run.text
        version = await base.post(
            f"{root}/publish",
            json={"revision": revision, "bump": "patch", "release_notes": "Synthetic release"},
        )
        assert version.status_code == 200, version.text
        return version.json()

    first = await publish(1)
    assert first["version"] == 1
    assert (await base.post(f"{GRANTS}/seed", headers=admin)).status_code == 201

    config = _settings(settings)
    app = create_app(config)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        runtime = app.state.runtime
        worker = runtime.worker
        handler = AsyncMock(return_value={"status": "open"})
        monkeypatch.setattr(CustomerService, "lookup", handler)
        ticket_id = str(uuid4())

        async def model_turn(*args, **kwargs):
            messages = args[3].messages
            if messages[-1].role == "tool":
                payload = {"content": "Synthetic ticket output", "tool_calls": []}
            else:
                payload = {
                    "content": "",
                    "tool_calls": [
                        {
                            "name": "ticket_lookup",
                            "args": {"ticket_id": ticket_id},
                            "id": "synthetic-ticket-query",
                        }
                    ],
                }
            return {"payload": payload, "usage": None, "call_id": uuid4(), "model_name": "demo"}

        model = AsyncMock(side_effect=model_turn)
        monkeypatch.setattr(worker.runtime.bindings.gateway, "invoke", model)

        async def submit(version=1):
            return await client.post(
                RUNS,
                headers=operator,
                json={
                    "conversation_id": str(uuid4()),
                    "message": "Synthetic ticket lookup",
                    "profile": {"agent_id": agent["id"], "version": 1},
                    "query_skill_version": version,
                },
            )

        async def execute_run(version=1):
            submitted = await submit(version)
            assert submitted.status_code == 202, submitted.text
            row = await runtime.repository.claim(worker.owner, 30, settings.tenant_id)
            assert str(row["id"]) == submitted.json()["id"]
            await worker._execute(row)
            return await runtime.repository.get(row["id"], settings.tenant_id)

        no_skill = await execute_run()
        assert no_skill["error_code"] == "SKILL_GRANT_DENY"
        model.assert_not_awaited()
        handler.assert_not_awaited()

        subject = {"subject_type": "ROLE", "subject_id": "operator"}
        resource_roles = "/api/v1/authorization/workspace/roles"

        async def renewed_session():
            from test_access_control import login

            assert (await client.get("/api/v1/me", headers=operator)).status_code == 401
            _, refreshed = await login(client, "skill-grant-operator")
            return {**refreshed, "X-Workspace-ID": "default"}

        if business_role:
            response = await client.post(resource_roles, headers=admin, json={"name": "Ticket QA"})
            assert response.status_code == 201, response.text
            role_id = response.json()["id"]
            member = await client.get("/api/v1/me", headers=operator)
            assignment = f"{resource_roles}/{role_id}/members/{member.json()['user_id']}"
            assert (await client.put(assignment, headers=admin)).status_code == 204
            operator = await renewed_session()
            subject = {"subject_type": "BUSINESS_ROLE", "subject_id": role_id}
        grant = {
            **subject,
            "resource_type": "SKILL",
            "action": "USE",
            "resource_id": "skill:customer.ticket-lookup-query",
            "resource_version": first["id"],
            "effect": "ALLOW",
            "reason": "SYNTHETIC_TEST",
            "effective_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        }
        wrong_action = await client.post(GRANTS, headers=admin, json={**grant, "action": "INVOKE"})
        assert wrong_action.status_code == 422
        skill_grant = await client.post(GRANTS, headers=admin, json=grant)
        assert skill_grant.status_code == 201, skill_grant.text
        tool_deny = await client.post(
            GRANTS,
            headers=admin,
            json=grant
            | {
                "resource_type": "TOOL",
                "action": "INVOKE",
                "resource_id": "tool:customer.ticket.lookup",
                "resource_version": "v1",
                "effect": "DENY",
            },
        )
        assert tool_deny.status_code == 201, tool_deny.text
        await execute_run()
        handler.assert_not_awaited()
        assert (
            await client.delete(f"{GRANTS}/{tool_deny.json()['id']}", headers=admin)
        ).status_code == 204

        authorize = worker.runtime.skill_check
        revocations = []

        async def revoke_before_skill_confirmation(*args):
            response = await client.post(
                GRANTS,
                headers=admin,
                json=grant
                | {
                    "resource_type": "TOOL",
                    "action": "INVOKE",
                    "resource_id": "tool:customer.ticket.lookup",
                    "resource_version": "v1",
                    "effect": "DENY",
                },
            )
            assert response.status_code == 201, response.text
            revocations.append(response.json()["id"])
            await authorize(*args)

        with monkeypatch.context() as patch:
            patch.setattr(worker.runtime, "skill_check", revoke_before_skill_confirmation)
            await execute_run()
            handler.assert_not_awaited()
        assert len(revocations) == 1
        assert (await client.delete(f"{GRANTS}/{revocations[0]}", headers=admin)).status_code == 204

        if business_role:
            directory = (await client.get(resource_roles, headers=admin)).json()["items"]
            operator_id = next(item["id"] for item in directory if item["code"] == "operator")
            all_rules = await client.get("/api/v1/authorization/workspace/grants", headers=admin)
            existing = next(
                row["id"]
                for row in all_rules.json()["items"]
                if row["resource_id"] == "tool:customer.ticket.lookup"
                and row["subject_type"] == "ROLE"
                and row["subject_id"] == operator_id
                and row["status"] == "ACTIVE"
            )
            assert (await client.delete(f"{GRANTS}/{existing}", headers=admin)).status_code == 204
            await execute_run()
            handler.assert_not_awaited()
            resource_grant = await client.post(
                GRANTS,
                headers=admin,
                json=grant
                | {
                    "resource_type": "TOOL",
                    "action": "INVOKE",
                    "resource_id": "tool:customer.ticket.lookup",
                    "resource_version": "v1",
                },
            )
            assert resource_grant.status_code == 201, resource_grant.text

        allowed = await execute_run()
        assert allowed["status"] == "completed" and allowed["output"] == "Synthetic ticket output"
        handler.assert_awaited_once()
        assert str(handler.await_args.args[2]) == ticket_id
        async with runtime.repository.engine.connect() as connection:
            decisions = (
                (
                    await connection.execute(
                        text(
                            "SELECT decision FROM authorization_decision_records WHERE tenant_id=:tenant"
                        ),
                        {"tenant": settings.tenant_id},
                    )
                )
                .scalars()
                .all()
            )
        use = next(
            item
            for item in decisions
            if item["action"] == "USE"
            and item["decision"] == "allow"
            and item["baseline_authorization_revision"] is not None
        )
        tool = next(
            item
            for item in decisions
            if item["action"] == "INVOKE" and item["correlation_id"] == use["correlation_id"]
        )
        assert use["matched_grant_ids"] == [skill_grant.json()["id"]]
        assert tool["decision"] == "allow" and tool["matched_grant_ids"]
        assert any(
            item["action"] == "USE" and item["reason_code"] == "AUTHORIZATION_REVISION_CHANGED"
            for item in decisions
        )
        assert ticket_id not in repr(decisions)

        workspace_root = "/api/v1/authorization/workspace"
        other_workspace = admin | {"X-Workspace-ID": "connector-test"}
        async with runtime.repository.engine.begin() as connection:
            await connection.execute(
                text("""INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
                        VALUES (:tenant,'customer-service','connector-test','Connector QA')"""),
                {"tenant": settings.tenant_id},
            )
        workspaces = await client.get(f"{workspace_root}/workspaces", headers=admin)
        assert workspaces.status_code == 200, workspaces.text
        assert {row["workspace_id"] for row in workspaces.json()["items"]} == {
            "default",
            "connector-test",
        }
        assert (
            await client.get(f"{workspace_root}/workspaces", headers=operator)
        ).status_code == 403
        if business_role:
            membership_url = f"{workspace_root}/member-roles"
            member_params = {"member_id": member.json()["user_id"]}
            membership = await client.get(membership_url, params=member_params, headers=admin)
            assert membership.status_code == 200, membership.text
            assert {row["id"] for row in membership.json()["items"]} == {operator_id, role_id}
            assert all(
                row["member_id"] == member_params["member_id"] for row in membership.json()["items"]
            )
            foreign_membership = await client.get(
                membership_url, params=member_params, headers=other_workspace
            )
            assert foreign_membership.status_code == 200
            # The new workspace did not exist when the operator was assigned.
            assert foreign_membership.json()["items"] == []
            assert (
                await client.get(membership_url, params=member_params, headers=operator)
            ).status_code == 403
            for filter_role, expected in [
                (role_id, [skill_grant.json()["id"]]),
                (str(uuid4()), []),
            ]:
                filtered = await client.get(
                    f"{workspace_root}/grants",
                    headers=admin,
                    params={"resource_type": "SKILL", "role_id": filter_role},
                )
                assert filtered.status_code == 200, filtered.text
                assert [row["id"] for row in filtered.json()["items"]] == expected
        knowledge_rules = await client.get(f"{workspace_root}/knowledge-rules", headers=admin)
        assert knowledge_rules.status_code == 200, knowledge_rules.text
        connector_grant = grant | {
            "resource_type": "CONNECTOR",
            "action": "INVOKE",
            "resource_id": "connector:platform-builtin",
            "resource_version": "v1",
        }

        async def create_connector(**changes):
            response = await client.post(GRANTS, headers=admin, json=connector_grant | changes)
            assert response.status_code == 201, response.text
            return response.json()["id"]

        rejected = await client.post(
            GRANTS, headers=admin, json=connector_grant | {"resource_id": "connector:server-config"}
        )
        assert rejected.status_code == 404
        foreign_deny = await client.post(
            GRANTS,
            headers=other_workspace,
            json=connector_grant
            | {"subject_type": "ROLE", "subject_id": "operator", "effect": "DENY"},
        )
        assert foreign_deny.status_code == 201, foreign_deny.text
        await execute_run()
        assert handler.await_count == 2

        connector_allow_id = await create_connector()
        await execute_run()
        assert handler.await_count == 3

        connector_deny_id = await create_connector(effect="DENY")
        blocked_connector = await execute_run()
        assert handler.await_count == 3
        async with runtime.repository.engine.connect() as connection:
            blocked_decision = await connection.scalar(
                text("""SELECT decision FROM authorization_decision_records
                        WHERE tenant_id=:tenant AND decision->>'reason_code'='CONNECTOR_GRANT_DENY'
                          AND decision->'connector_grant'->'matched_grant_ids' ? :grant_id"""),
                {"tenant": settings.tenant_id, "grant_id": connector_deny_id},
            )
        assert blocked_connector["status"] == "completed"
        assert blocked_decision["connector_grant"]["matched_grant_ids"]
        assert not blocked_decision["connector_grant"]["allowed"]

        rules = await client.get(
            f"{workspace_root}/grants", headers=admin, params={"resource_type": "CONNECTOR"}
        )
        assert rules.status_code == 200, rules.text
        assert {row["id"] for row in rules.json()["items"]} == {
            connector_allow_id,
            connector_deny_id,
        }
        combined = await client.get(
            f"{workspace_root}/grants",
            headers=admin,
            params={
                "resource_type": "CONNECTOR",
                "include_tools": True,
                "resource_id": connector_grant["resource_id"],
            },
        )
        assert combined.status_code == 200, combined.text
        related = combined.json()["items"]
        assert combined.json()["total"] == len(related)
        assert {item["resource_type"] for item in related} == {"CONNECTOR", "TOOL"}
        assert {item["resource_id"] for item in related} == {
            "connector:platform-builtin",
            "tool:customer.ticket.lookup",
        }
        assert all(item["id"] != foreign_deny.json()["id"] for item in related)
        # Exercise a page boundary with equal creation times, without changing
        # the worker's effective permissions.
        async with runtime.repository.engine.begin() as conn:
            await conn.execute(
                text("""INSERT INTO resource_grants (
                    id,tenant_id,business_id,workspace_id,subject_type,subject_id,
                    resource_type,resource_id,resource_version,action,effect,status,
                    policy_version,reason,created_by,updated_by)
                SELECT gen_random_uuid(),tenant_id,business_id,workspace_id,subject_type,subject_id,
                    resource_type,resource_id,resource_version,action,effect,'REVOKED',
                    policy_version,reason,created_by,updated_by
                FROM resource_grants CROSS JOIN generate_series(1,51)
                WHERE id=CAST(:grant_id AS uuid)"""),
                {"grant_id": connector_allow_id},
            )
        page_ids = []
        for offset in (0, 50):
            page = await client.get(
                f"{workspace_root}/grants",
                headers=admin,
                params={
                    "resource_type": "CONNECTOR",
                    "include_tools": True,
                    "resource_id": connector_grant["resource_id"],
                    "offset": offset,
                },
            )
            assert page.status_code == 200, page.text
            assert page.json()["total"] == 51 + len(related)
            assert page.json()["has_more"] == (offset == 0)
            page_ids.extend(item["id"] for item in page.json()["items"])
        assert len(set(page_ids)) == len(page_ids) == 51 + len(related)
        for grant_id in (connector_deny_id, connector_allow_id):
            assert (await client.delete(f"{GRANTS}/{grant_id}", headers=admin)).status_code == 204
        await execute_run()
        assert handler.await_count == 3

        await create_connector()
        connector_tool_deny = await client.post(
            GRANTS,
            headers=admin,
            json=connector_grant
            | {
                "resource_type": "TOOL",
                "resource_id": "tool:customer.ticket.lookup",
                "effect": "DENY",
            },
        )
        assert connector_tool_deny.status_code == 201, connector_tool_deny.text
        await execute_run()
        assert handler.await_count == 3
        assert (
            await client.delete(f"{GRANTS}/{connector_tool_deny.json()['id']}", headers=admin)
        ).status_code == 204

        assert (await execute_run())["status"] == "completed"
        assert handler.await_count == 4

        if business_role:
            assert (await client.delete(assignment, headers=admin)).status_code == 204
            operator = await renewed_session()
            assert (await execute_run())["error_code"] == "SKILL_GRANT_DENY"
            assert handler.await_count == 4
            assert (await client.put(assignment, headers=admin)).status_code == 204
            operator = await renewed_session()

        pending = await submit()
        assert pending.status_code == 202
        changed = await save_definition(
            base, skill, {**definition, "instructions": "Reviewed variation"}
        )
        second = await publish(changed["draft_revision"])
        assert second["version"] == 2
        history = await client.get(
            f"{workspace_root}/grants",
            headers=admin,
            params={"resource_type": "SKILL", "resource_version": first["id"]},
        )
        assert history.status_code == 200, history.text
        [historical] = history.json()["items"]
        assert historical["resource_version"] == first["id"]
        assert historical["version_label"] == first["semver"]
        assert historical["resource_name"]
        assert historical["is_current_version"] is False
        stale = await submit()
        assert stale.status_code == 409 and stale.json()["detail"] == "RESOURCE_VERSION_MISMATCH"
        row = await runtime.repository.claim(worker.owner, 30, settings.tenant_id)
        await worker._execute(row)
        stored = await runtime.repository.get(row["id"], settings.tenant_id)
        assert stored["error_code"] == "RESOURCE_VERSION_MISMATCH"
        assert handler.await_count == 4

        assert (await execute_run(2))["error_code"] == "SKILL_GRANT_DENY"
        assert handler.await_count == 4
        granted_second = await client.post(
            GRANTS, headers=admin, json={**grant, "resource_version": second["id"]}
        )
        assert granted_second.status_code == 201, granted_second.text
        assert (await execute_run(2))["status"] == "completed"
        assert handler.await_count == 5
        current_rule = f"{GRANTS}/{granted_second.json()['id']}"
        assert (await client.delete(current_rule, headers=admin)).status_code == 204
        assert (await execute_run(2))["error_code"] == "SKILL_GRANT_DENY"
        assert handler.await_count == 5
        restored = await client.post(
            GRANTS, headers=admin, json={**grant, "resource_version": second["id"]}
        )
        assert restored.status_code == 201, restored.text
        queued_original = await submit(2)
        assert queued_original.status_code == 202, queued_original.text
        assert (await base.delete(root)).status_code == 204
        replacement = await create_with_definition(base, definition)
        assert replacement["key"] == skill["key"]
        assert (await publish(1))["version"] == 1
        replacement = await save_definition(
            base, replacement, {**definition, "instructions": "Replacement draft"}
        )
        replacement_release = await publish(replacement["draft_revision"])
        assert replacement_release["version"] == second["version"]
        assert replacement_release["id"] != second["id"]
        row = await runtime.repository.claim(worker.owner, 30, settings.tenant_id)
        assert str(row["id"]) == queued_original.json()["id"]
        await worker._execute(row)
        refused = await runtime.repository.get(row["id"], settings.tenant_id)
        assert refused["error_code"] == "RESOURCE_VERSION_MISMATCH"
        assert (await execute_run(2))["error_code"] == "SKILL_GRANT_DENY"
        assert handler.await_count == 5

        if business_role:
            now = datetime.now(UTC)
            timed = {
                "resource_type": "TOOL",
                "resource_id": "tool:customer.ticket.lookup",
                "resource_version": "v1",
                "action": "INVOKE",
                "effect": "DENY",
                "subject_type": "USER",
                "subject_id": member.json()["user_id"],
            }
            for expected_state, effective, expires in [
                ("EXPIRED", now - timedelta(hours=2), now - timedelta(hours=1)),
                ("SCHEDULED", now + timedelta(hours=1), None),
            ]:
                timed_rule = await client.post(
                    GRANTS,
                    headers=admin,
                    json=grant
                    | timed
                    | {
                        "effective_at": effective.isoformat(),
                        "expires_at": expires.isoformat() if expires else None,
                    },
                )
                assert timed_rule.status_code == 201, timed_rule.text
                filtered = await client.get(
                    f"{workspace_root}/grants",
                    headers=admin,
                    params={
                        "resource_type": "TOOL",
                        "subject_type": "USER",
                        "subject_id": timed["subject_id"],
                        "rule_state": expected_state,
                    },
                )
                assert filtered.status_code == 200, filtered.text
                [returned] = filtered.json()["items"]
                assert returned["id"] == timed_rule.json()["id"]
                assert returned["rule_state"] == expected_state


async def test_employee_binds_published_instruction_and_keeps_original_release(skill_platform):
    from test_agent_config_execution_compat import _snapshot, _update_and_publish
    from test_platform_postgres import create_agent

    client, services, settings = skill_platform
    agent, body = await create_agent(client, publish=False)
    config = body["config"]
    definition = make_definition(
        instructions="Preserve source numbers.",
        dependencies={"model_profile_id": config["model_profile_id"], "model_profile_version": 1},
    )
    skill = await create_with_definition(client, definition)
    options = "/api/v1/skills/options/agent-bindings"
    assert all(item["id"] != skill["id"] for item in (await client.get(options)).json())
    root = f"/api/v1/skills/{skill['key']}"
    for revision in (1, 2):
        if revision == 2:
            skill = await save_definition(
                client, skill, {**definition, "instructions": "Use bullets."}
            )
        assert (await run_skill_test(client, skill, {}))["status"] == "passed"
        result = await client.post(
            root + "/publish",
            json={"revision": revision, "bump": "minor", "release_notes": "Review instructions"},
        )
        assert result.status_code == 200, result.text
        rows = (await client.get(options)).json()
        assert any(item["id"] == skill["id"] and item["version"] == revision for item in rows)
        if revision == 1:
            config["skill_refs"] = [{"id": skill["id"], "version": 1}]
            await _update_and_publish(client, agent, config, 1)
    snapshot = await _snapshot(services, settings.tenant_id, agent["id"])
    assert snapshot["config"]["system_prompt"].endswith("Preserve source numbers.")
    assert (await client.delete(root)).status_code == 409
    config["skill_refs"] = [{"id": str(uuid4()), "version": 1}]
    invalid = await client.put(f"/api/v1/agents/{agent['id']}", json={**body, "revision": 2})
    assert invalid.status_code == 409
    assert invalid.json()["detail"] == "agent_skill_unavailable"


@pytest.mark.pg_skills
async def test_employee_package_options_by_engine(
    skill_platform, package_storage, monkeypatch, tmp_path
):
    from unittest.mock import AsyncMock, Mock

    from test_access_control import activate, invite
    from test_agent_config_execution_compat import _snapshot, _update_and_publish
    from test_platform_postgres import create_agent

    from agent_platform.core_platform.authorization.bindings import RunIdentity

    client, services, settings = skill_platform
    member = await invite(client, "package-user", "operator")
    await activate(client, "package-user", member["temporary_password"])
    agent, body = await create_agent(client, publish=False)
    config = body["config"]
    skill = await create_with_definition(
        client,
        make_definition(
            instructions="Preserve source numbers.",
            dependencies={
                "model_profile_id": config["model_profile_id"],
                "model_profile_version": 1,
            },
        ),
    )
    upload = await upload_package(client, skill["key"], DECLARATIVE_PACKAGE)
    assert upload.status_code == 200, upload.text
    skill = upload.json()
    assert (await run_skill_test(client, skill, {}))["status"] == "passed"
    result = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": skill["draft_revision"], "bump": "minor", "release_notes": "Package"},
    )
    assert result.status_code == 200, result.text
    path = "/api/v1/skills/options/agent-bindings"
    for suffix in ("", "?engine=react", "?engine=codex_app_server"):
        assert all(r["id"] != skill["id"] for r in (await client.get(path + suffix)).json())
    rows = (await client.get(path + "?engine=codex_cli")).json()
    assert any(r["id"] == skill["id"] and r["resource_type"] == "package" for r in rows)
    assert (await client.get(path + "?engine=unknown")).status_code == 422
    pinned = await client.get(
        path + "/pinned", params={"pin": [skill["id"] + ":1", skill["id"] + ":2"]}
    )
    assert [(r["version"], r["resource_type"]) for r in pinned.json()] == [(1, "package")]
    config["skill_refs"] = [{"id": skill["id"], "version": 1}]
    response = await client.put(f"/api/v1/agents/{agent['id']}", json={**body, "revision": 1})
    assert response.status_code == 409, response.text
    assert "agent_skill_engine_incompatible" in response.text

    cli = {
        "system_prompt": "CLI role",
        "skill_refs": config["skill_refs"],
        "engine": {"engine_id": "codex", "protocol_id": "cli_exec", "adapter_version": "v1"},
        "codex": {"protocol": "cli_exec", "version": "1.0.0"},
    }
    # This fixture has no Codex host or credentials. Isolate only those admission checks.
    agents = services.groups.business.agents
    monkeypatch.setattr(agents.adapter_registry, "validate_config", Mock(return_value=None))
    monkeypatch.setattr(agents, "validate_codex_credential", AsyncMock(return_value=None))
    await _update_and_publish(client, agent, cli, 1)
    snapshot = await _snapshot(services, settings.tenant_id, agent["id"])
    assert snapshot["config"]["system_prompt"] == "CLI role"
    assert snapshot["config"]["skill_refs"] == cli["skill_refs"]

    from agent_platform.business_capabilities.skill_library import codex_packages
    from agent_platform.extension_contracts import BusinessScope

    async with services.repository.engine.connect() as conn:
        fields = (
            (
                await conn.execute(
                    text("SELECT tenant_id,business_id,workspace_id FROM agents WHERE id=:aid"),
                    {"aid": agent["id"]},
                )
            )
            .mappings()
            .one()
        )
    scope = BusinessScope(**fields)
    loader = codex_packages.CodexPackages(services.repository.engine, settings)
    loader.archive = package_storage(settings, profile="skill")
    install = Mock()
    monkeypatch.setattr(codex_packages, "_install", install)
    await loader.bind(scope, snapshot)(tmp_path)
    files = install.call_args.args[1][skill["key"]]
    assert files["references/faq.md"] == b"# FAQ\n"
    assert "SKILL.md" in files
    wrong = scope.model_copy(update={"workspace_id": "other"})
    with pytest.raises(OSError, match="skill preparation failed"):
        await loader.bind(wrong, snapshot)(tmp_path)
    altered = {**snapshot, "config": {"skill_refs": [{"id": skill["id"], "version": 2}]}}
    with pytest.raises(OSError, match="skill preparation failed"):
        await loader.bind(scope, altered)(tmp_path)
    install.assert_called_once()
    await _update_and_publish(
        client, agent, {**cli, "resource_mode": "global", "skill_refs": []}, 2
    )
    async with services.repository.engine.connect() as conn:
        dynamic = await agents.snapshot(
            settings.tenant_id,
            agent["id"],
            conn,
            resource_query=skill["key"],
            resource_identity=RunIdentity(
                principal_id=member["member"]["id"], role="operator", **scope.model_dump()
            ),
        )
    assert dynamic["config"]["skill_refs"] == cli["skill_refs"]
    await loader.bind(scope, dynamic)(tmp_path)
    assert install.call_count == 2
    with pytest.raises(OSError, match="skill preparation failed"):
        await loader.bind(wrong, dynamic)(tmp_path)
    await _update_and_publish(
        client, agent, {**config, "resource_mode": "global", "skill_refs": []}, 3
    )
    async with services.repository.engine.connect() as conn:
        react = await agents.snapshot(
            settings.tenant_id,
            agent["id"],
            conn,
            resource_query=skill["key"],
            resource_identity=RunIdentity(
                principal_id=member["member"]["id"], role="operator", **scope.model_dump()
            ),
        )
    assert react["config"]["skill_refs"] == []
    key = next(iter(package_storage.objects))
    package_storage.objects[key] = b"x" * len(package_storage.objects[key])
    with pytest.raises(OSError, match="skill preparation failed"):
        await loader.bind(scope, snapshot)(tmp_path)
    assert install.call_count == 2


async def test_sandbox_package_pinned(skill_platform, package_storage, monkeypatch):
    from types import SimpleNamespace

    from agent_platform.business_capabilities.skill_library import sandbox
    from agent_platform.core_platform.agent_runtime.execution_steps import Origin
    from agent_platform.core_platform.platform_services.integrations.sandbox.jobs import Jobs
    from agent_platform.core_platform.platform_services.integrations.sandbox.opensandbox_client import (
        OpenSandboxClient,
    )

    client, runtime, settings = skill_platform
    skill = await create_professional(client, "Offline calculation")
    key = skill["key"]
    saved = (await upload_package(client, key, EXECUTABLE_PACKAGE)).json()
    digest = saved["package"]["digest"]
    rid = uuid4()
    origin = Origin(
        settings.tenant_id, "customer-service", "default", "skill_test", rid, str(uuid4()), key
    )
    body = sandbox.Submission(
        request_id=rid,
        revision=saved["draft_revision"],
        digest=digest,
        input={"items": [1250, 1250]},
    )
    service = runtime.groups.business.skill_sandbox
    with pytest.raises(DomainError):
        OpenSandboxClient(settings)
    with pytest.raises(DomainError):
        await service.submit(origin, body, None)

    async def allowed(*args):
        return True

    monkeypatch.setattr(sandbox, "has_live_action", allowed)
    monkeypatch.setattr(sandbox, "S3Archive", package_storage)

    async def execute(token, script, items, end, stage):
        assert script == b"print('lookup')\n"
        await stage("created", "synthetic")
        return sum(items)

    async def inspect(*args):
        return "absent"

    service._jobs = Jobs(
        service.engine,
        SimpleNamespace(
            execute=execute, inspect=inspect, image="test", deployment=settings.tenant_id
        ),
    )
    settings.opensandbox_image = "fixture.invalid/python@sha256:" + "a" * 64
    settings.opensandbox_endpoint = "https://fixture.invalid"
    settings.opensandbox_qualification = "b" * 64
    settings.skill_sandbox_approvals = [
        {
            "tenant": origin.tenant_id,
            "actor": origin.actor,
            "origin": origin.origin,
            "workspace": origin.workspace_id,
            "business": origin.business_id,
            "revision": body.revision,
            "skill": key,
            "digest": digest,
            "image": settings.opensandbox_image,
            "endpoint": settings.opensandbox_endpoint,
            "access_profile": "docker-server-proxy-v1",
            "qualification": settings.opensandbox_qualification,
        }
    ]
    job = await service.submit(origin, body, None)
    await service.jobs.tasks[job["id"]]
    assert (await service.jobs.get(origin, rid))["total_cents"] == 2500
    with pytest.raises(DomainError):
        await service.submit(origin, body.model_copy(update={"revision": body.revision + 1}), None)


async def test_react_script_binding(skill_platform, package_storage, monkeypatch, tmp_path):

    from test_agent_config_execution_compat import _snapshot, _update_and_publish
    from test_platform_postgres import create_agent

    client, services, settings = skill_platform
    agent, body = await create_agent(client, publish=False)
    config = body["config"]
    skill = await create_with_definition(
        client,
        make_definition(
            instructions="Preserve source numbers.",
            dependencies={
                "model_profile_id": config["model_profile_id"],
                "model_profile_version": 1,
            },
        ),
    )
    upload = await upload_package(client, skill["key"], EXECUTABLE_PACKAGE)
    assert upload.status_code == 200, upload.text
    skill = upload.json()
    assert (await run_skill_test(client, skill, {}))["status"] == "passed"
    result = await client.post(
        f"/api/v1/skills/{skill['key']}/publish",
        json={"revision": skill["draft_revision"], "bump": "minor", "release_notes": "Package"},
    )
    assert result.status_code == 200, result.text
    path = "/api/v1/skills/options/agent-bindings"
    options = (await client.get(path + "?engine=react")).json()
    assert any(item["id"] == skill["id"] for item in options)
    config["skill_refs"] = [{"id": skill["id"], "version": 1}]
    await _update_and_publish(client, agent, config, 1)
    snap = await _snapshot(services, settings.tenant_id, agent["id"])
    assert snap["sandbox_pin"] == {
        "skill": skill["key"],
        "revision": 1,
        "digest": skill["package"]["digest"],
    }
    assert snap["config"]["system_prompt"] == config["system_prompt"]
