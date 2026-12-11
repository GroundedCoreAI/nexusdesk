"""Authorization Phase 3 Assistant/Profile checks against the real HTTP and run paths."""

from dataclasses import replace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from test_access_control import activate, invite
from test_platform_postgres import create_agent, platform  # noqa: F401

from agent_platform.applications.customer_service.main import create_app
from agent_platform.applications.platform_runtime.runtime_composition import _runtime_fingerprint
from agent_platform.business_capabilities.agent_config.profiles import AssistantProfiles
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


def test_profile_enforce_requires_explicit_scope_and_tool_enforce():
    assert Settings().assistant_profile_mode == "off"
    with pytest.raises(ValidationError, match="PROFILE_ENFORCE_NOT_READY"):
        Settings(assistant_profile_mode="enforce")


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_off_mode_does_not_enable_explicit_profile(platform):  # noqa: F811
    client, _, _ = platform
    member = await invite(client, "profile-off-operator", "operator")
    _, headers = await activate(client, "profile-off-operator", member["temporary_password"])

    async def submit(**kwargs):
        return await client.post(
            "/api/v1/runs",
            headers=headers,
            json={"conversation_id": str(uuid4()), "message": "Synthetic request", **kwargs},
        )

    discovery = await client.get("/api/v1/assistant-profiles", headers=headers)
    assert discovery.status_code == 404
    assert discovery.json() == {"detail": "PROFILE_DENY"}
    result = await submit(profile={"agent_id": str(uuid4()), "version": 1})
    assert result.status_code == 404
    assert result.json() == discovery.json()
    assert (await submit()).status_code == 202


def test_profile_rollout_preserves_pre_feature_fingerprint():
    off = Settings(embedded_channel_worker=False)
    shadow = _settings(off, "shadow")
    before_feature = off.model_copy()
    del before_feature.assistant_profile_mode
    del before_feature.assistant_profile_scope
    assert _runtime_fingerprint(off, []) == _runtime_fingerprint(before_feature, [])
    assert _runtime_fingerprint(shadow, []) == _runtime_fingerprint(off, [])


def test_profile_contract_requires_exact_version_and_authorized_scope():
    settings = _settings(
        Settings(), "enforce", authorization_mode="enforce", authorization_readiness_id=uuid4()
    )
    profiles = AssistantProfiles(AsyncMock(), settings, AsyncMock())
    scope = settings.assistant_profile_scope
    principal = Principal(
        settings.tenant_id, "operator", "operator", user_id=str(uuid4()), auth_source="local"
    )
    assert profiles._request_identity(principal, scope).principal_id == principal.user_id
    for subject, requested_scope in (
        (replace(principal, role="viewer"), scope),
        (replace(principal, auth_source="service_token"), scope),
        (principal, scope.model_copy(update={"workspace_id": "foreign-workspace"})),
        (principal, scope.model_copy(update={"business_id": "foreign-business"})),
        (principal, scope.model_copy(update={"tenant_id": "foreign-tenant"})),
    ):
        with pytest.raises(DomainError, match="PROFILE_DENY"):
            profiles._request_identity(subject, requested_scope)
    profiles._require_version(2, 2, 7)
    with pytest.raises(DomainError, match="RESOURCE_VERSION_MISMATCH"):
        profiles._require_version(2, 1, 7)
    with pytest.raises(DomainError, match="PROFILE_DENY"):
        profiles._require_version(None, 1, 7)


PROFILES = "/api/v1/assistant-profiles"
RUNS = "/api/v1/runs"
GRANTS = "/api/v1/authorization/grants"
SYNTHETIC_MESSAGE = "Synthetic profile input excluded from authorization decisions"


async def _member(client, login, role):
    member = await invite(client, login, role)
    _, headers = await activate(client, login, member["temporary_password"])
    return {**headers, "X-Workspace-ID": "default"}


def _settings(settings, mode, **overrides):
    return Settings.model_validate(
        {
            **settings.model_dump(),
            "embedded_channel_worker": False,
            "assistant_profile_mode": mode,
            "assistant_profile_scope": {
                "tenant_id": settings.tenant_id,
                "business_id": "customer-service",
                "workspace_id": "default",
            },
            **overrides,
        }
    )


async def _submit(client, headers, agent_id, version, *, conversation=None):
    return await client.post(
        RUNS,
        headers=headers,
        json={
            "conversation_id": conversation or str(uuid4()),
            "message": SYNTHETIC_MESSAGE,
            "profile": {"agent_id": agent_id, "version": version},
        },
    )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_published_profiles_and_runtime_tool_boundary(platform, monkeypatch):  # noqa: F811
    base, services, settings = platform
    operator = await _member(base, "profile-operator", "operator")
    admin = await _member(base, "profile-admin", "admin")
    viewer = await _member(base, "profile-viewer", "viewer")
    agent, body = await create_agent(base, ["ticket_lookup"])
    draft, _ = await create_agent(base, publish=False)
    registered = await base.post(
        "/api/v1/tools",
        json={
            "name": "synthetic_status_lookup",
            "description": "Synthetic availability fixture",
            "url": "http://127.0.0.1:8010/status",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    )
    assert registered.status_code == 201, registered.text
    unavailable_agent, _ = await create_agent(base, ["synthetic_status_lookup"])
    disabled_tool = await base.patch(
        f"/api/v1/tools/{registered.json()['id']}", json={"enabled": False}
    )
    assert disabled_tool.status_code == 200, disabled_tool.text
    archived, _ = await create_agent(base)
    result = await base.patch(
        f"/api/v1/agents/{archived['id']}/archive", json={"archived": True, "revision": 1}
    )
    assert result.status_code == 200, result.text

    foreign_settings = Settings.model_validate(
        {
            **settings.model_dump(),
            "tenant_id": f"{settings.tenant_id}-foreign",
            "embedded_channel_worker": False,
        }
    )
    foreign_app = create_app(foreign_settings)
    async with (
        foreign_app.router.lifespan_context(foreign_app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=foreign_app),
            base_url="http://test",
            headers=base.headers,
        ) as foreign_client,
    ):
        foreign_agent, _ = await create_agent(foreign_client)

    settings.authorization_mode = "shadow"
    settings.authorization_readiness_id = uuid4()
    grants = await base.post(f"{GRANTS}/seed", headers=admin)
    assert grants.status_code == 201, grants.text
    ready = await base.put(f"{GRANTS}/readiness", headers=admin)
    assert ready.status_code == 204, ready.text

    # Use the real API/DB startup check. Remove only the test operator's grant
    # after preparing readiness. No grant is created by allowing the profile.
    scope = {
        "tenant_id": settings.tenant_id,
        "business_id": "customer-service",
        "workspace_id": "default",
    }
    enforce = _settings(
        settings,
        "enforce",
        authorization_mode="enforce",
        authorization_explorer_mode="enforce",
        authorization_governance_scope=scope,
        knowledge_acl_mode="enforce",
        knowledge_directory_scope={
            "tenant": settings.tenant_id,
            "business_id": "customer-service",
            "workspace_id": "default",
            "namespace": "profile-pilot",
            "stream": "main",
            "max_age_seconds": 60,
        },
    )
    app = create_app(enforce)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        discovery = await client.get(PROFILES, headers=operator)
        assert discovery.headers["Cache-Control"] == "no-store"
        assert discovery.json()["items"] == [
            {"agent_id": agent["id"], "version": 1, "name": agent["name"]}
        ]
        assert (await client.get(PROFILES, headers=viewer)).status_code == 404
        assert (await client.get(PROFILES)).status_code == 401
        assert (await _submit(client, viewer, agent["id"], 1)).status_code == 403
        for denied_id in (
            draft["id"],
            archived["id"],
            unavailable_agent["id"],
            foreign_agent["id"],
            str(uuid4()),
        ):
            result = await _submit(client, operator, denied_id, 1)
            assert result.status_code == 404, result.text
            assert result.json() == {"detail": "PROFILE_DENY"}
        missing_scope = {k: value for k, value in operator.items() if k != "X-Workspace-ID"}
        assert (await _submit(client, missing_scope, agent["id"], 1)).status_code == 404

        assert (
            await base.delete(f"{GRANTS}/{grants.json()['ids'][1]}", headers=admin)
        ).status_code == 204
        accepted = await _submit(client, operator, agent["id"], 1)
        assert accepted.status_code == 202, accepted.text
        assert "config" not in accepted.json()

        repository = app.state.runtime.repository
        worker = app.state.runtime.worker
        row = await repository.claim(worker.owner, 30, settings.tenant_id)
        run_id = UUID(accepted.json()["id"])
        assert row["id"] == run_id
        assert row["config"]["fingerprint"] != worker.fingerprint
        assert row["authorization_binding"]["assistant_version"] == f"{agent['id']}:1"
        lookup = AsyncMock(side_effect=AssertionError("ungranted Ticket handler was called"))
        customer = app.state.runtime.groups.business.customer
        monkeypatch.setattr(type(customer), "lookup", lookup)
        gateway = worker.runtime.bindings.gateway
        model = AsyncMock(
            side_effect=[
                {
                    "payload": {
                        "content": "",
                        "tool_calls": [
                            {
                                "name": "ticket_lookup",
                                "args": {"ticket_id": str(uuid4())},
                                "id": "synthetic-tool-call",
                            }
                        ],
                    },
                    "usage": None,
                    "call_id": uuid4(),
                    "model_name": "demo",
                },
                {
                    "payload": {"content": "Synthetic output", "tool_calls": []},
                    "usage": None,
                    "call_id": uuid4(),
                    "model_name": "demo",
                },
            ]
        )
        monkeypatch.setattr(gateway, "invoke", model)
        await worker._execute(row)
        lookup.assert_not_awaited()
        assert model.await_count == 2
        completed = await client.get(f"{RUNS}/{run_id}", headers=operator)
        assert completed.json()["status"] == "completed"
        assert completed.json()["output"] == "Synthetic output"

        explorer = "/api/v1/authorization/governance/decisions"
        decisions = await client.get(explorer, headers=admin)
        assert decisions.status_code == 200, decisions.text
        assert any(
            item["action"] == "ADMIT"
            and item["correlation_id"] == str(run_id)
            and item["decision"] == "allow"
            for item in decisions.json()["items"]
        )
        assert any(
            item["action"] == "INVOKE" and item["reason_code"] == "GRANT_DENY"
            for item in decisions.json()["items"]
        )
        assert SYNTHETIC_MESSAGE not in decisions.text
        assert (await client.get(explorer, headers=operator)).status_code == 404

        # A queued profile run is fenced before model construction if
        # publication changed after its original authorized submission.
        second = await _submit(client, operator, agent["id"], 1)
        assert second.status_code == 202, second.text
        row = await repository.claim(worker.owner, 30, settings.tenant_id)
        published = await base.post(f"/api/v1/agents/{agent['id']}/publish", json={"revision": 1})
        assert published.json()["version"] == 2, published.text
        stale = await _submit(client, operator, agent["id"], 1)
        assert stale.status_code == 409
        assert stale.json() == {"detail": "RESOURCE_VERSION_MISMATCH"}
        assert (await client.get(PROFILES, headers=operator)).json()["items"][0]["version"] == 2
        runtime_start = AsyncMock(side_effect=AssertionError("stale run reached model"))
        monkeypatch.setattr(worker.runtime, "for_run", runtime_start)
        await worker._execute(row)
        runtime_start.assert_not_awaited()
        failed = await client.get(f"{RUNS}/{second.json()['id']}", headers=operator)
        assert failed.json()["status"] == "failed"
        assert failed.json()["error_code"] == "RESOURCE_VERSION_MISMATCH"

        # A failed mandatory allow audit must roll back queue and messages.
        original = DecisionLedger.record

        async def broken(self, **kwargs):
            if kwargs.get("action") == "ADMIT" and kwargs.get("allowed"):
                raise DomainError("LEDGER_WRITE_FAILED", 503)
            return await original(self, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(DecisionLedger, "record", broken)
            failed = await _submit(
                client, operator, agent["id"], 2, conversation="profile-audit-failure"
            )
            assert failed.status_code == 503
            assert failed.json() == {"detail": "LEDGER_WRITE_FAILED"}

        profiles = app.state.runtime.admission.profiles
        with monkeypatch.context() as patch:
            patch.setattr(profiles, "_live_revision", AsyncMock(side_effect=SQLAlchemyError()))
            unavailable = await _submit(client, operator, agent["id"], 2)
            assert unavailable.status_code == 503
            assert unavailable.json() == {"detail": "PROFILE_DECISION_UNAVAILABLE"}

        revision_bound = await _submit(client, operator, agent["id"], 2)
        assert revision_bound.status_code == 202
        row = await repository.claim(worker.owner, 30, settings.tenant_id)
        changed = await base.put(f"{GRANTS}/ticket-query", headers=admin, json={"enabled": False})
        assert changed.status_code == 204
        await worker._execute(row)
        denied = await client.get(f"{RUNS}/{revision_bound.json()['id']}", headers=operator)
        assert denied.json()["error_code"] == "AUTHORIZATION_REVISION_CHANGED"

        queued = await _submit(client, operator, agent["id"], 2)
        assert queued.status_code == 202
        row = await repository.claim(worker.owner, 30, settings.tenant_id)
        enforce.assistant_profile_mode = "off"
        await worker._execute(row)
        denied = await client.get(f"{RUNS}/{queued.json()['id']}", headers=operator)
        assert denied.json()["error_code"] == "PROFILE_DENY"
        assert (await client.get(PROFILES, headers=operator)).status_code == 404
        enforce.assistant_profile_mode = "enforce"
        runtime_start.assert_not_awaited()

        model_id = body["config"]["model_profile_id"]
        disabled = await base.patch(
            f"/api/v1/model-gateway/profiles/{model_id}",
            json={"enabled": False, "revision": 1},
        )
        assert disabled.status_code == 200, disabled.text
        assert (await client.get(PROFILES, headers=operator)).json()["items"] == []
        assert (await _submit(client, operator, agent["id"], 2)).status_code == 404
        assert (await base.delete(f"{GRANTS}/readiness", headers=admin)).status_code == 204
        assert (await client.get(PROFILES, headers=operator)).json() == {
            "detail": "PROFILE_ENFORCE_NOT_READY"
        }

        async with services.repository.engine.connect() as connection:
            params = {"tenant": settings.tenant_id, "run": run_id}
            records = (
                (
                    await connection.execute(
                        text(
                            "SELECT decision FROM authorization_decision_records "
                            "WHERE tenant_id=:tenant ORDER BY id"
                        ),
                        params,
                    )
                )
                .scalars()
                .all()
            )
            count = await connection.scalar(
                text("SELECT count(*) FROM runtime_runs WHERE tenant_id=:tenant"), params
            )
            assert count == 4
            published_audit = await connection.scalar(
                text(
                    "SELECT details FROM audit_records WHERE tenant_id=:tenant "
                    "AND resource=:agent_id AND action='agent.published' ORDER BY id DESC LIMIT 1"
                ),
                {"tenant": settings.tenant_id, "agent_id": agent["id"]},
            )
            assert published_audit["version"] == 2
            assert SYNTHETIC_MESSAGE not in repr(published_audit)
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM runtime_conversations "
                        "WHERE tenant_id=:tenant AND external_id='profile-audit-failure'"
                    ),
                    params,
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM resource_grants WHERE tenant_id=:tenant "
                        "AND resource_type <> 'TOOL'"
                    ),
                    params,
                )
                == 0
            )
        allow = next(
            item
            for item in records
            if item["action"] == "ADMIT" and item["correlation_id"] == str(run_id)
        )
        assert allow["decision"] == "allow" and allow["matched_grant_ids"] == []
        assert allow["tenant_id"] == settings.tenant_id
        assert allow["business_id"] == "customer-service" and allow["workspace_id"] == "default"
        assert allow["assistant_version"] == f"{agent['id']}:1"
        assert allow["authorization_revision"] >= 1
        assert allow["latency_ms"] >= 0
        assert any(
            item["action"] == "INVOKE"
            and item["reason_code"] == "GRANT_DENY"
            and item["matched_grant_ids"] == []
            for item in records
        )
        assert any(
            item["action"] == "RESTORE"
            and item.get("assistant_version") == f"{agent['id']}:1"
            and item["reason_code"] == "RESOURCE_VERSION_MISMATCH"
            and item["authorization_revision"] > item["baseline_authorization_revision"]
            for item in records
        )
        assert any(
            item["action"] == "ADMIT"
            and item["reason_code"] == "RESOURCE_VERSION_MISMATCH"
            and item["decision"] == "deny"
            and item["authorization_revision"] >= 1
            for item in records
        )
        assert SYNTHETIC_MESSAGE not in repr(records)
        assert not {"token", "password", "prompt", "arguments"} & allow.keys()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_shadow_keeps_profile_closed_and_preserves_legacy_admission(platform):  # noqa: F811
    base, services, settings = platform
    operator = await _member(base, "profile-shadow-operator", "operator")
    agent, _ = await create_agent(base)
    app = create_app(_settings(settings, "shadow"))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        denied = await client.get(PROFILES, headers=operator)
        assert denied.json() == {"detail": "PROFILE_DENY"}
        selected = await _submit(client, operator, agent["id"], 1)
        assert selected.status_code == 404 and selected.json() == denied.json()
        stale = await _submit(client, operator, agent["id"], 2)
        assert stale.status_code == 404 and stale.json() == denied.json()
        legacy = await client.post(
            RUNS,
            headers=operator,
            json={"conversation_id": str(uuid4()), "message": SYNTHETIC_MESSAGE},
        )
        assert legacy.status_code == 202, legacy.text

    async with services.repository.engine.connect() as connection:
        decisions = (
            (
                await connection.execute(
                    text("SELECT decision FROM authorization_decision_records WHERE tenant_id=:t"),
                    {"t": settings.tenant_id},
                )
            )
            .scalars()
            .all()
        )
    assert {(d["action"], d["decision"], d["reason_code"]) for d in decisions} == {
        ("DISCOVER", "deny", "PROFILE_SHADOW_MATCH"),
        ("ADMIT", "deny", "PROFILE_SHADOW_MATCH"),
        ("ADMIT", "deny", "PROFILE_SHADOW_VERSION_MISMATCH"),
    }


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_sso_profile_pagination_engine_filter_and_role_change(platform):  # noqa: F811
    base, services, settings = platform
    admin = await _member(base, "profile-sso-admin", "admin")
    first, _ = await create_agent(base)
    second, _ = await create_agent(base)
    excluded, _ = await create_agent(base)
    enterprise = services.groups.application.open_platform.enterprise

    async with services.repository.engine.begin() as connection:
        # Seed a historical snapshot that still carries a model binding, so this
        # case exercises the engine filter independently of the model join.
        await connection.execute(
            text(
                """UPDATE agent_versions
                   SET config=jsonb_set(config, '{engine,engine_id}', '"codex"')
                   WHERE agent_id=:id AND version=1"""
            ),
            {"id": UUID(excluded["id"])},
        )
        member = await enterprise.resolve(connection, "synthetic-sso", "operator", "SSO Operator")

    member_url = f"/api/v1/open-platform/identity/users/{member['id']}"
    role = await base.put(
        member_url,
        headers=admin,
        json={
            "name": member["name"],
            "role": "operator",
            "enabled": True,
            "revision": member["revision"],
        },
    )
    assert role.status_code == 200, role.text
    async with enterprise.engine.begin() as connection:
        session = await enterprise.issue(connection, role.json() | {"id": member["id"]})
    headers = {
        "Authorization": f"Bearer {session['access_token']}",
        "X-Workspace-ID": "default",
    }

    settings.authorization_mode = "shadow"
    settings.authorization_readiness_id = uuid4()
    assert (await base.post(f"{GRANTS}/seed", headers=admin)).status_code == 201
    assert (await base.put(f"{GRANTS}/readiness", headers=admin)).status_code == 204
    app = create_app(_settings(settings, "enforce", authorization_mode="enforce"))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        expected = sorted((first["id"], second["id"]))
        for page, ids, has_more in (
            (1, expected[:1], True),
            (2, expected[1:], False),
            (3, [], False),
        ):
            response = await client.get(
                PROFILES, headers=headers, params={"page": page, "page_size": 1}
            )
            assert response.status_code == 200, response.text
            result = response.json()
            assert [item["agent_id"] for item in result["items"]] == ids
            assert result["has_more"] is has_more
        denied = await _submit(client, headers, excluded["id"], 1)
        assert denied.status_code == 404
        assert denied.json() == {"detail": "PROFILE_DENY"}

        accepted = await _submit(client, headers, first["id"], 1)
        assert accepted.status_code == 202, accepted.text

        changed = await base.put(
            member_url,
            headers=admin,
            json={
                "name": member["name"],
                "role": "viewer",
                "enabled": True,
                "revision": role.json()["revision"],
            },
        )
        assert changed.status_code == 200, changed.text
        assert (await client.get(PROFILES, headers=headers)).status_code == 401

        runtime = app.state.runtime
        worker = runtime.worker
        row = await runtime.repository.claim(worker.owner, 30, settings.tenant_id)
        assert str(row["id"]) == accepted.json()["id"]
        assert row["authorization_binding"]["principal_id"] == str(member["id"])
        start = AsyncMock(side_effect=AssertionError("role-revoked run reached the runtime"))
        worker.runtime.for_run = start
        await worker._execute(row)
        start.assert_not_awaited()
        stored = await runtime.repository.get(row["id"], settings.tenant_id)
        assert stored["status"] == "failed"
        assert stored["error_code"] == "PROFILE_DENY"
