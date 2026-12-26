"""Exercise protected document disclosure through the real ReAct Worker."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import text
from test_authorization_phase_3_profiles import _member, _settings
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform

from agent_platform.applications.customer_service.main import create_app
from agent_platform.business_capabilities.knowledge.runtime_authorization import (
    ProtectedKnowledgeModel,
)
from agent_platform.core_platform.agent_runtime.schemas import RuntimeFault
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

platform = _platform
ROOT = "/api/v1/knowledge-workspace"
GRANTS = "/api/v1/authorization/grants"
RUNS = "/api/v1/runs"
MARKER = "synthetic-compensation-policy-5000"
DENIED_MARKER = "synthetic-vip-compensation-policy"


def test_protected_runtime_is_turned_on_by_its_scope_not_a_switch():
    # No switch exists: an unscoped deployment simply treats no Run as
    # protected, and a scope bound to another tenant is rejected outright.
    assert Settings(_env_file=None).knowledge_directory_scope is None
    assert "knowledge_runtime_enabled" not in Settings.model_fields
    with pytest.raises(ValidationError, match="PROTECTED_KNOWLEDGE_RUNTIME_NOT_READY"):
        Settings(
            _env_file=None,
            knowledge_directory_scope={
                "tenant": "another-tenant",
                "business_id": "customer-service",
                "workspace_id": "default",
                "namespace": "runtime",
                "stream": "main",
                "max_age_seconds": 60,
            },
        )


@pytest.mark.postgres
@pytest.mark.asyncio
@pytest.mark.parametrize("strategy", ["rag", "wiki", "hybrid"])
async def test_protected_tool_replay_uses_live_document_and_tool_grants(
    platform,
    monkeypatch,
    strategy,
):
    base, runtime, settings = platform
    admin = await _member(base, "knowledge-runtime-admin", "admin")
    operator = await _member(base, "knowledge-runtime-operator", "operator")
    library = await base.post("/api/v1/knowledge-bases", json={"name": "Runtime pilot"})
    assert library.status_code == 201, library.text
    kb = library.json()["id"]
    created = await base.post(
        f"/api/v1/knowledge-bases/{kb}/documents",
        json={"title": "Protected synthetic policy", "content": f"compensation {MARKER}"},
    )
    assert created.status_code == 201, created.text
    denied_doc = await base.post(
        f"/api/v1/knowledge-bases/{kb}/documents",
        json={"title": "Denied synthetic policy", "content": f"compensation {DENIED_MARKER}"},
    )
    assert denied_doc.status_code == 201, denied_doc.text
    if strategy == "rag":
        agent, _ = await create_agent(base, ["knowledge_search"], [kb])
    else:
        url = f"{ROOT}/libraries/{kb}"
        assert (await base.post(url + "/publish")).status_code == 202
        assert await runtime.groups.business.knowledge_workspace.run_next(settings.tenant_id)
        wiki = url + "/wiki"
        assert (await base.put(wiki, json={"enabled": True, "generation": 0})).status_code == 200
        async with runtime.repository.engine.connect() as c:
            chunk = (
                await c.execute(
                    text("SELECT id FROM knowledge_chunks WHERE document_id=:d"),
                    {"d": UUID(created.json()["id"])},
                )
            ).scalar_one()
        page = await base.post(
            wiki + "/pages",
            json={
                "title": "Compensation digest",
                "generation": 1,
                "expected_version": 0,
                "body": f"wiki-only-token {MARKER}",
                "sources": [
                    {
                        "chunk_id": str(chunk),
                        "published_version": 1,
                        "document_id": created.json()["id"],
                    }
                ],
            },
        )
        assert page.status_code == 201, page.text
        agent, body = await create_agent(base, ["knowledge_search"], [kb], publish=False)
        body["config"]["knowledge_strategies"] = {kb: strategy}
        path = f"/api/v1/agents/{agent['id']}"
        saved = await base.put(path, json={**body, "revision": 1})
        assert saved.status_code == 200, saved.text
        assert (await base.post(path + "/publish", json={"revision": 2})).status_code == 409
        assert (
            await base.post(
                wiki + "/pages/" + page.json()["id"] + "/publish",
                json={"generation": 1, "expected_version": 1},
            )
        ).status_code == 200
        published = await base.post(path + "/publish", json={"revision": 2})
        assert published.status_code == 200, published.text
    assert (await base.post(f"{GRANTS}/seed", headers=admin)).status_code == 201
    engine = runtime.repository.engine
    params = {"tenant": settings.tenant_id, "kb": UUID(kb)}
    async with engine.begin() as conn:
        await conn.execute(
            text("""INSERT INTO knowledge_acl_revisions
            (tenant_id,business_id,workspace_id) VALUES (:tenant,'customer-service','default') ON CONFLICT DO NOTHING"""),
            params,
        )
        await conn.execute(
            text("""INSERT INTO knowledge_acl_enrollments
            (kb_id,tenant_id,business_id,workspace_id,disposition_id)
            VALUES (:kb,:tenant,'customer-service','default',gen_random_uuid())"""),
            params,
        )
        await conn.execute(
            text("UPDATE knowledge_links SET published_version=draft_version WHERE kb_id=:kb"),
            params,
        )
    enforce = _settings(
        settings,
        knowledge_directory_scope={
            "tenant": settings.tenant_id,
            "business_id": "customer-service",
            "workspace_id": "default",
            "namespace": "runtime",
            "stream": "main",
            "max_age_seconds": 60,
        },
    )
    app = create_app(enforce)
    try:
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            acl = await client.post(
                f"{ROOT}/acl/bindings",
                headers=admin | {"Idempotency-Key": str(uuid4())},
                json={
                    "target_kind": "KB",
                    "target_id": kb,
                    "subject_type": "ROLE",
                    "subject_id": "operator",
                    "action": "SEARCH",
                    "effect": "ALLOW",
                },
            )
            assert acl.status_code == 201, acl.text
            if strategy != "rag":
                read = await client.post(
                    f"{ROOT}/acl/bindings",
                    headers=admin | {"Idempotency-Key": str(uuid4())},
                    json={
                        "target_kind": "KB",
                        "target_id": kb,
                        "subject_type": "ROLE",
                        "subject_id": "operator",
                        "action": "READ",
                        "effect": "ALLOW",
                    },
                )
                assert read.status_code == 201, read.text
            forbidden = await client.post(
                f"{ROOT}/acl/bindings",
                headers=admin | {"Idempotency-Key": str(uuid4())},
                json={
                    "target_kind": "DOCUMENT",
                    "target_id": denied_doc.json()["id"],
                    "subject_type": "ROLE",
                    "subject_id": "operator",
                    "action": "SEARCH",
                    "effect": "DENY",
                },
            )
            assert forbidden.status_code == 201, forbidden.text
            overview = await client.get(
                "/api/v1/authorization/workspace/knowledge-rules", headers=admin
            )
            assert overview.status_code == 200, overview.text
            rules = {row["target_id"]: row for row in overview.json()["items"]}
            assert rules[kb]["library_name"] == "Runtime pilot"
            assert rules[kb]["subject_type"] == "ROLE"
            assert str(UUID(rules[kb]["subject_id"])) == rules[kb]["subject_id"]
            assert rules[denied_doc.json()["id"]]["document_title"] == "Denied synthetic policy"
            worker = app.state.runtime.worker
            repository = app.state.runtime.repository
            payloads = []
            tool_call = True
            fail_model = False

            async def invoke(tenant, profile_id, version, request, run_id=None, **kwargs):
                nonlocal tool_call
                payloads.append(request.model_dump_json())
                if fail_model:
                    raise RuntimeFault("synthetic_failure")
                content = {"content": "Safe follow-up", "tool_calls": []}
                if tool_call:
                    tool_call = False
                    content = {
                        "content": "",
                        "tool_calls": [
                            {
                                "name": "knowledge_search",
                                "args": {"query": "compensation"},
                                "id": "synthetic-knowledge-call",
                            }
                        ],
                    }
                elif MARKER in payloads[-1]:
                    content["content"] = f"The policy is {MARKER}"
                return {"payload": content, "usage": None, "call_id": uuid4(), "model_name": "demo"}

            monkeypatch.setattr(worker.runtime.bindings.gateway, "invoke", invoke)

            async def turn(message, expected_status="completed", conversation="knowledge-runtime"):
                response = await client.post(
                    RUNS,
                    headers=operator,
                    json={
                        "conversation_id": conversation,
                        "message": message,
                        "profile": {"agent_id": agent["id"], "version": 1},
                    },
                )
                assert response.status_code == 202, response.text
                run_id = response.json()["id"]
                row = await repository.claim(worker.owner, 30, settings.tenant_id)
                assert str(row["id"]) == run_id
                await worker._execute(row)
                result = (await client.get(f"{RUNS}/{run_id}", headers=operator)).json()
                assert result["status"] == expected_status, result
                return result

            denied = await turn("Try lookup without a Tool grant")
            assert MARKER not in str(denied) and "GRANT_DENY" in payloads[-1]

            grant = await client.post(
                GRANTS,
                headers=admin,
                json={
                    "subject_type": "ROLE",
                    "subject_id": "operator",
                    "resource_id": "tool:knowledge.search",
                    "resource_version": "v1",
                    "effect": "ALLOW",
                    "reason": "PILOT",
                    "effective_at": datetime.now(UTC).isoformat(),
                },
            )
            assert grant.status_code == 201, grant.text

            original_record = DecisionLedger.record

            async def ledger_failure(self, **kwargs):
                if kwargs.get("resource") == "tool:knowledge.search":
                    from agent_platform.core_platform.platform_services.persistence.store import (
                        DomainError,
                    )

                    raise DomainError("LEDGER_WRITE_FAILED", 503)
                return await original_record(self, **kwargs)

            with monkeypatch.context() as patch:
                patch.setattr(DecisionLedger, "record", ledger_failure)
                tool_call = True
                blocked = await turn("Try lookup while the ledger is unavailable")
                assert MARKER not in str(blocked)
                assert "LEDGER_WRITE_FAILED" in payloads[-1]
                events = await repository.events(
                    UUID(blocked["id"]),
                    settings.tenant_id,
                    scope=enforce.assistant_profile_scope,
                )
                assert not any(event["type"] == "knowledge.retrieved" for event in events)

            tool_call = True
            allowed = await turn("Look up the compensation policy")
            assert MARKER in allowed["output"]
            assert all(DENIED_MARKER not in payload for payload in payloads)
            events = await app.state.runtime.repository.events(
                UUID(allowed["id"]),
                settings.tenant_id,
                scope=enforce.assistant_profile_scope,
            )
            retrieval = next(
                event["data"] for event in events if event["type"] == "knowledge.retrieved"
            )
            assert MARKER not in str(retrieval)
            if strategy != "rag":
                assert "wiki-only-token" in payloads[-1]
                assert {s["retrieval"] for s in retrieval["sources"]} == (
                    {"wiki", "rag"} if strategy == "hybrid" else {"wiki"}
                )
                assert any(s.get("page_id") == page.json()["id"] for s in retrieval["sources"])
            assert retrieval["sources"][0]["document_id"] == created.json()["id"]
            assert retrieval["sources"][0]["kb_id"] == kb

            payloads.clear()
            await turn("Continue while access is active")
            assert MARKER in payloads[0]

            connector_rule = {
                "subject_type": "ROLE",
                "subject_id": "operator",
                "resource_type": "CONNECTOR",
                "action": "INVOKE",
                "resource_id": "connector:platform-builtin",
                "resource_version": "v1",
                "effect": "ALLOW",
                "reason": "PILOT",
                "effective_at": datetime.now(UTC).isoformat(),
            }
            connector = await client.post(GRANTS, headers=admin, json=connector_rule)
            assert connector.status_code == 201, connector.text
            disclose = ProtectedKnowledgeModel.ainvoke
            connector_rounds = 0

            async def revoke_connector_before_disclosure(self, messages):
                nonlocal connector_rounds
                connector_rounds += 1
                if connector_rounds == 2:
                    revoked = await client.delete(
                        f"{GRANTS}/{connector.json()['id']}", headers=admin
                    )
                    assert revoked.status_code == 204, revoked.text
                return await disclose(self, messages)

            with monkeypatch.context() as patch:
                patch.setattr(
                    ProtectedKnowledgeModel, "ainvoke", revoke_connector_before_disclosure
                )
                payloads.clear()
                tool_call = True
                raced = await turn(
                    "Ask before connector access changes", "failed", "connector-revocation-race"
                )
                assert raced["error_code"] == "CONNECTOR_GRANT_DENY"
                assert connector_rounds == 2 and len(payloads) == 1
                assert MARKER not in payloads[0]

            restored = await client.post(GRANTS, headers=admin, json=connector_rule)
            assert restored.status_code == 201, restored.text

            async with engine.begin() as conn:
                await conn.execute(
                    text("""UPDATE runtime_conversations SET summary=CAST(:summary AS jsonb)
                         WHERE id=:conversation"""),
                    {
                        "summary": '{"summary":"unverified old model summary"}',
                        "conversation": UUID(allowed["conversation_id"]),
                    },
                )
            fail_model = True
            failed = await turn("Attempt before revocation", expected_status="failed")
            fail_model = False
            assert "unverified old model summary" not in payloads[-1]

            original_model = ProtectedKnowledgeModel.ainvoke
            rounds = 0

            async def revoke_before_model(self, messages):
                nonlocal rounds
                rounds += 1
                if rounds == 2:
                    revoked = await client.delete(
                        f"{ROOT}/acl/bindings/{acl.json()['id']}", headers=admin
                    )
                    assert revoked.status_code == 204, revoked.text
                return await original_model(self, messages)

            with monkeypatch.context() as patch:
                patch.setattr(ProtectedKnowledgeModel, "ainvoke", revoke_before_model)
                payloads.clear()
                tool_call = True
                raced = await turn(
                    "Ask before access changes", "failed", "knowledge-revocation-race"
                )
                assert raced["error_code"] == "ACL_REPLAY_UNVERIFIED"
                assert rounds == 2 and len(payloads) == 1

            payloads.clear()
            attempt = await repository.prepare_retry(UUID(failed["id"]), settings.tenant_id)
            assert attempt is not None
            row = await repository.claim(worker.owner, 30, settings.tenant_id)
            assert row["id"] == attempt["id"]
            await worker._execute(row)
            retry = await repository.get(row["id"], settings.tenant_id)
            assert retry["status"] == "completed", retry
            assert payloads and all(MARKER not in payload for payload in payloads)
            events = await repository.events(
                row["id"],
                settings.tenant_id,
                scope=enforce.assistant_profile_scope,
            )
            assert any(event["type"] == "authorization.replay.omitted" for event in events)

            payloads.clear()
            tool_call = True
            await turn("Continue after revocation")
            assert all(MARKER not in payload for payload in payloads)
            assert "ACL_DENY" in payloads[-1]
    finally:
        async with engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM knowledge_acl_enrollments WHERE kb_id=:kb"), params
            )
