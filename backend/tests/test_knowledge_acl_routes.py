from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from test_access_control import activate, invite
from test_knowledge_workspace import ROOT
from test_open_platform import PUBLIC, application
from test_open_platform import headers as open_headers
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform

from agent_platform.business_capabilities.knowledge import acl_reads
from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
from agent_platform.business_capabilities.skill_library.models import SkillDefinition
from agent_platform.business_capabilities.skill_library.testing import SkillTestExecutor

platform = _platform
pytestmark = [pytest.mark.postgres, pytest.mark.asyncio]


@pytest.mark.parametrize("mode", ["vector", "hybrid"])
async def test_protected_pgvector_filters_before_ranking_and_reranking(platform, monkeypatch, mode):
    from agent_platform.core_platform.platform_services.identity.directory import (
        ScopedDirectoryBinding,
    )
    from agent_platform.core_platform.platform_services.model_gateway.contracts import EmbedRequest

    client, runtime, settings = platform
    admin = await invite(client, "protected-vector-admin", "admin")
    _, headers = await activate(client, "protected-vector-admin", admin["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    kb = (await client.post("/api/v1/knowledge-bases", json={"name": "Protected vector"})).json()[
        "id"
    ]
    documents = []
    for name in ("allowed", "denied"):
        response = await client.post(
            f"/api/v1/knowledge-bases/{kb}/documents",
            json={"title": name, "content": f"retrieval fixture {name}"},
        )
        assert response.status_code == 201, response.text
        documents.append(response.json()["id"])
    settings.knowledge_acl_mode = "enforce"
    settings.knowledge_directory_scope = ScopedDirectoryBinding(
        tenant=settings.tenant_id,
        namespace="fixture",
        stream="main",
        business_id="customer-service",
        workspace_id="default",
        max_age_seconds=60,
    )
    scope = {"tenant": settings.tenant_id, "kb": UUID(kb)}
    engine = runtime.repository.engine
    profile = str(uuid4())
    collection = f"protected-{kb}"
    async with engine.begin() as conn:
        await conn.execute(
            text("""INSERT INTO knowledge_acl_revisions
            (tenant_id,business_id,workspace_id) VALUES (:tenant,'customer-service','default')"""),
            scope,
        )
        await conn.execute(
            text("""INSERT INTO knowledge_acl_enrollments
            (kb_id,tenant_id,business_id,workspace_id,disposition_id)
            VALUES (:kb,:tenant,'customer-service','default',gen_random_uuid())"""),
            scope,
        )
        await conn.execute(
            text("UPDATE knowledge_links SET published_version=draft_version WHERE kb_id=:kb"),
            scope,
        )
        await conn.execute(
            text("""INSERT INTO knowledge_chunks(id,document_id,version,ordinal,content,terms)
                SELECT gen_random_uuid(),l.document_id,l.published_version,n,
                       'retrieval fixture denied',to_tsvector('simple','retrieval fixture denied')
                FROM knowledge_links l CROSS JOIN generate_series(100,104) AS n
                WHERE l.kb_id=:kb AND l.document_id=:denied"""),
            scope | {"denied": UUID(documents[1])},
        )
        await conn.execute(
            text("""UPDATE knowledge_bases SET published_settings=
            jsonb_build_object('rerank',jsonb_build_object('id',CAST(:profile AS text),'version',1))
            WHERE id=:kb"""),
            scope | {"profile": profile},
        )
        await conn.execute(
            text("""INSERT INTO knowledge_vector_indexes
            (kb_id,tenant_id,business_id,workspace_id,collection_name,profile_id,profile_version,dimension,backend)
            VALUES (:kb,:tenant,'customer-service','default',:collection,:profile,1,2,'pgvector')"""),
            scope | {"collection": collection, "profile": UUID(profile)},
        )
        await conn.execute(
            text("""INSERT INTO knowledge_chunk_vectors
            (collection_name,chunk_id,tenant_id,business_id,workspace_id,kb_id,dimension,embedding)
            SELECT :collection,ch.id,:tenant,'customer-service','default',:kb,2,
                CAST(CASE WHEN ch.document_id=:denied THEN '[1,0]' ELSE '[0,1]' END AS vector)
            FROM knowledge_chunks ch JOIN knowledge_links l ON l.document_id=ch.document_id
            WHERE l.kb_id=:kb AND ch.version=l.published_version"""),
            scope | {"collection": collection, "denied": UUID(documents[1])},
        )
    for kind, target, effect in (("KB", kb, "ALLOW"), ("DOCUMENT", documents[1], "DENY")):
        result = await client.post(
            f"{ROOT}/acl/bindings",
            headers=headers | {"Idempotency-Key": str(uuid4())},
            json={
                "target_kind": kind,
                "target_id": target,
                "subject_type": "ROLE",
                "subject_id": "admin",
                "action": "SEARCH",
                "effect": effect,
            },
        )
        assert result.status_code == 201, result.text

    reranked = []
    embedded = []

    async def invoke(tenant, profile_id, version, request):
        if isinstance(request, EmbedRequest):
            embedded.append(request.inputs[0].text)
            return {"payload": {"vectors": [{"id": "query", "vector": [1.0, 0.0]}]}}
        reranked.extend(candidate.text for candidate in request.candidates)
        return {
            "payload": {
                "results": [{"id": candidate.id, "score": 1.0} for candidate in request.candidates]
            }
        }

    retrieval = runtime.groups.business.retrieval
    monkeypatch.setattr(retrieval.gateway, "invoke", invoke)
    monkeypatch.setattr(retrieval.vector.gateway, "invoke", invoke)
    try:
        body = {"kb_ids": [kb], "query": "retrieval", "mode": mode, "top_k": 1, "candidates": 5}
        response = await client.post(f"{ROOT}/search", headers=headers, json=body)
        assert response.status_code == 200, response.text
        items = response.json()["items"]
        assert [item["document_id"] for item in items] == documents[:1]
        assert "vector" in items[0]["channels"]
        assert reranked == ["retrieval fixture allowed"]
        assert embedded == ["retrieval"]

        async with engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM knowledge_chunk_vectors WHERE kb_id=:kb"),
                scope,
            )
        stale = await client.post(f"{ROOT}/search", headers=headers, json=body)
        assert stale.status_code == 409
        assert stale.json()["detail"] == "ACL_VECTOR_SNAPSHOT_UNAVAILABLE"

        monkeypatch.setattr(retrieval.vector.backend, "name", "milvus")
        unsupported = await client.post(f"{ROOT}/search", headers=headers, json=body)
        assert unsupported.status_code == 422
        assert unsupported.json()["detail"] == "ACL_SEARCH_MODE_UNAVAILABLE"
        assert embedded == ["retrieval"]
        assert reranked == ["retrieval fixture allowed"]
    finally:
        async with engine.begin() as conn:
            for table in ("knowledge_vector_indexes", "knowledge_acl_enrollments"):
                await conn.execute(text(f"DELETE FROM {table} WHERE kb_id=:kb"), scope)
            await conn.execute(text("DELETE FROM knowledge_chunk_vectors WHERE kb_id=:kb"), scope)


async def test_acl_http_path_precedence_revoke_and_metadata_only_ledger(platform, monkeypatch):
    client, runtime, settings = platform
    member = await invite(client, "phase-two-test-admin", "admin")
    _, token_headers = await activate(client, "phase-two-test-admin", member["temporary_password"])
    headers = {**token_headers, "X-Workspace-ID": "default"}
    path_a = (await client.post("/api/v1/knowledge-bases", json={"name": "ACL A"})).json()["id"]
    path_b = (await client.post("/api/v1/knowledge-bases", json={"name": "ACL B"})).json()["id"]
    legacy_kb = (await client.post("/api/v1/knowledge-bases", json={"name": "ACL legacy"})).json()[
        "id"
    ]
    legacy = await client.post(
        f"/api/v1/knowledge-bases/{legacy_kb}/documents",
        json={"title": "Legacy", "content": "legacy fixture"},
    )
    assert legacy.status_code == 201
    legacy_url = f"{ROOT}/documents/{legacy.json()['id']}/source"
    legacy_baseline = (await client.get(legacy_url)).json()
    marker = "phase-two-fixture-text"
    payload = await client.post(
        f"/api/v1/knowledge-bases/{path_a}/documents",
        json={"title": "ACL document", "content": marker},
    )
    assert payload.status_code == 201, payload.text
    document = payload.json()["id"]
    assert (
        await client.post(f"{ROOT}/libraries/{path_b}/documents", json={"document_id": document})
    ).status_code == 200
    mixed = (await client.post("/api/v1/knowledge-bases", json={"name": "Mixed"})).json()["id"]
    assert (
        await client.post(f"{ROOT}/libraries/{mixed}/documents", json={"document_id": document})
    ).status_code == 200
    protected_app = await client.post(
        f"{ROOT}/applications", json={"name": "Restricted search", "knowledge_base_ids": [path_a]}
    )
    legacy_app = await client.post(
        f"{ROOT}/applications", json={"name": "Legacy search", "knowledge_base_ids": [legacy_kb]}
    )
    assert protected_app.status_code == legacy_app.status_code == 201
    db = runtime.repository.engine
    async with db.begin() as connection:
        await connection.execute(
            text("""INSERT INTO knowledge_acl_revisions(tenant_id,business_id,workspace_id)
                VALUES (:t,'customer-service','default')"""),
            {"t": settings.tenant_id},
        )
        await connection.execute(
            text("UPDATE knowledge_documents SET original=:body,filename=:name WHERE id=:doc"),
            {"body": marker.encode(), "name": "fixture.txt", "doc": UUID(document)},
        )
        for kb in (path_a, path_b):
            await connection.execute(
                text("""INSERT INTO knowledge_acl_enrollments(
                    kb_id,tenant_id,business_id,workspace_id,disposition_id
                ) VALUES (:kb,:t,'customer-service','default',:id)"""),
                {"t": settings.tenant_id, "kb": UUID(kb), "id": uuid4()},
            )

    task_id, review_id, job_id = uuid4(), uuid4(), uuid4()
    async with db.begin() as connection:
        await connection.execute(
            text("""INSERT INTO knowledge_tasks(id,tenant_id,kind,resource_id,config,status,result)
                VALUES (:task,:tenant,'preview',:doc,
                        jsonb_build_object('revision',1,'policy','{}'::jsonb),'completed',
                        jsonb_build_array(jsonb_build_object('content',CAST(:marker AS text))))"""),
            {
                "task": task_id,
                "tenant": settings.tenant_id,
                "doc": UUID(document),
                "marker": marker,
            },
        )
        await connection.execute(
            text("""INSERT INTO knowledge_reviews(id,tenant_id,kb_id,document_id,version)
                VALUES (:review,:tenant,:kb,:doc,1)"""),
            {
                "review": review_id,
                "tenant": settings.tenant_id,
                "kb": UUID(path_a),
                "doc": UUID(document),
            },
        )
        await connection.execute(
            text("""INSERT INTO knowledge_jobs(id,tenant_id,kb_id,filename,content,content_hash,config)
                VALUES (:job,:tenant,:kb,'fixture.txt',:content,'fixture-hash','{}')"""),
            {
                "job": job_id,
                "tenant": settings.tenant_id,
                "kb": UUID(path_a),
                "content": marker.encode(),
            },
        )

    async with db.begin() as connection:
        await connection.execute(
            text("""INSERT INTO audit_records(tenant_id,actor,action,resource,details)
                VALUES (:tenant,'test','knowledge.search','retrieval',
                    jsonb_build_object('library_ids',jsonb_build_array(CAST(:kb AS text)),
                                       'matched_library_ids',jsonb_build_array(CAST(:kb AS text)),
                                       'success',true,'hit',true))"""),
            [{"tenant": settings.tenant_id, "kb": kb} for kb in (path_a, legacy_kb)],
        )
    bases = await client.get("/api/v1/knowledge-bases", headers=headers)
    assert {row["id"] for row in bases.json()} == {legacy_kb}
    apps = await client.get(f"{ROOT}/applications", headers=headers)
    assert {row["id"] for row in apps.json()["items"]} == {legacy_app.json()["id"]}
    assert (
        await client.get(f"{ROOT}/applications/{protected_app.json()['id']}", headers=headers)
    ).status_code == 404
    overview = await client.get(f"{ROOT}/analytics/overview", headers=headers)
    assert overview.status_code == 200, overview.text
    assert overview.json()["document_total"] == 1
    assert overview.json()["search_total"] == 1
    assert {row["kb_id"] for row in overview.json()["library_usage"]} == {legacy_kb}
    assert (
        await client.get(f"{ROOT}/analytics/overview", params={"kb": path_a}, headers=headers)
    ).status_code == 404

    viewer = await invite(client, "phase-two-test-viewer", "viewer")
    _, viewer_token = await activate(client, "phase-two-test-viewer", viewer["temporary_password"])
    viewer_headers = {**viewer_token, "X-Workspace-ID": "default", "Idempotency-Key": str(uuid4())}
    reader_create = await client.post(
        f"{ROOT}/acl/bindings",
        headers=viewer_headers,
        json={
            "target_kind": "KB",
            "target_id": path_a,
            "action": "READ",
            "effect": "ALLOW",
            "subject_type": "ROLE",
            "subject_id": "viewer",
        },
    )
    reader_revoke = await client.delete(f"{ROOT}/acl/bindings/{uuid4()}", headers=viewer_headers)
    for response in (reader_create, reader_revoke):
        assert (response.status_code, response.json()["detail"]) == (403, "insufficient_role")
    async with db.connect() as connection:
        assert (
            await connection.scalar(
                text("""SELECT count(*) FROM audit_records WHERE tenant_id=:t
                AND action LIKE 'knowledge.acl.%'"""),
                {"t": settings.tenant_id},
            )
            == 0
        )

    source = f"{ROOT}/documents/{document}/source"
    assert (await client.get(source, params={"kb": path_a}, headers=headers)).status_code == 404
    settings.knowledge_acl_mode = "shadow"
    assert (await client.get(source, params={"kb": path_a}, headers=headers)).status_code == 404
    settings.knowledge_acl_mode = "enforce"
    assert (await client.get(source, params={"kb": path_a}, headers=headers)).status_code == 404

    async def bind(target, kind="KB", effect="ALLOW"):
        operation = {"Idempotency-Key": str(uuid4())}
        body = {
            "target_kind": kind,
            "target_id": target,
            "action": "READ",
            "effect": effect,
            "subject_type": "ROLE",
            "subject_id": "admin",
        }
        first = await client.post(f"{ROOT}/acl/bindings", json=body, headers=headers | operation)
        second = await client.post(f"{ROOT}/acl/bindings", json=body, headers=headers | operation)
        assert first.status_code == second.status_code == 201, first.text
        assert first.json() == second.json()
        return first.json()["id"]

    binding_a = await bind(path_a)
    await bind(path_b)
    deny_b = await bind(path_b, effect="DENY")
    allowed = await client.get(source, params={"kb": path_a}, headers=headers)
    assert allowed.status_code == 200 and allowed.json()["text"] == marker
    download = await client.get(
        f"{ROOT}/documents/{document}/download", params={"kb": path_a}, headers=headers
    )
    assert download.status_code == 200 and download.content == marker.encode()
    preview = await client.post(
        f"{ROOT}/documents/{document}/preview", params={"kb": path_a}, headers=headers, json={}
    )
    assert preview.status_code == 200 and marker in preview.text
    assert (await client.get(legacy_url)).json() == legacy_baseline
    task_result = await client.get(
        f"{ROOT}/tasks/{task_id}/result", params={"kb": path_a}, headers=headers
    )
    assert task_result.status_code == 200 and marker in task_result.text
    assert (
        await client.get(
            f"{ROOT}/tasks/{task_id}/result",
            params={"kb": path_b},
            headers=headers,
        )
    ).status_code == 404

    markdown = await client.get(
        f"{ROOT}/libraries/{path_a}/documents/{document}/markdown", headers=headers
    )
    assert markdown.status_code == 200 and markdown.json()["content"] == marker
    with monkeypatch.context() as patch:
        write = AsyncMock(side_effect=SQLAlchemyError())
        patch.setattr(acl_reads, "execute", write)
        decision_fault = await client.get(source, params={"kb": path_a}, headers=headers)
        assert decision_fault.status_code == 503
        assert decision_fault.json() == {"detail": "LEDGER_WRITE_FAILED"}
        write.assert_awaited_once()
    for mode in ("off", "shadow"):
        settings.knowledge_acl_mode = mode
        assert (await client.get(source, params={"kb": path_a}, headers=headers)).status_code == 404
    settings.knowledge_acl_mode = "enforce"
    assert (await client.get(source, params={"kb": path_b}, headers=headers)).status_code == 404
    assert (await client.get(source, headers=headers)).status_code == 404
    service = await client.get(source, params={"kb": path_a}, headers={"X-Workspace-ID": "default"})
    assert service.status_code == 404

    async def assert_both_readable():
        for kb in (path_a, path_b):
            response = await client.get(source, params={"kb": kb}, headers=headers)
            assert response.status_code == 200 and marker in response.text

    assert (
        await client.delete(f"{ROOT}/acl/bindings/{deny_b}", headers=headers)
    ).status_code == 204
    await assert_both_readable()
    document_deny = await bind(document, kind="DOCUMENT", effect="DENY")
    for kb in (path_a, path_b):
        assert (await client.get(source, params={"kb": kb}, headers=headers)).status_code == 404

    revoked = await client.delete(f"{ROOT}/acl/bindings/{document_deny}", headers=headers)
    assert revoked.status_code == 204, revoked.text
    await assert_both_readable()
    await bind(path_b, effect="DENY")
    revoked = await client.delete(f"{ROOT}/acl/bindings/{binding_a}", headers=headers)
    assert revoked.status_code == 204, revoked.text

    revoked_result = await client.get(
        f"{ROOT}/tasks/{task_id}/result", params={"kb": path_a}, headers=headers
    )
    assert revoked_result.status_code == 404 and marker not in revoked_result.text

    for method, suffix in [("GET", "source"), ("GET", "download"), ("POST", "preview")]:
        options = {"json": {}} if method == "POST" else {}
        denied = await client.request(
            method,
            f"{ROOT}/documents/{document}/{suffix}",
            params={"kb": path_a},
            headers=headers,
            **options,
        )
        assert denied.status_code == 404 and marker not in denied.text

    for path in (
        f"{ROOT}/libraries/{path_a}",
        f"{ROOT}/libraries/{path_a}/chunks",
        f"/api/v1/knowledge-bases/{path_a}/documents",
        f"/api/v1/knowledge-bases/{path_a}/vector-search?q=fixture",
    ):
        blocked = await client.get(path, headers=headers)
        assert blocked.status_code == 404 and marker not in blocked.text
    for method, path, body in [
        ("GET", f"/libraries/{path_a}/versions", None),
        ("GET", f"/libraries/{path_a}/audit", None),
        ("GET", f"/libraries/{path_a}/delete-check", None),
        ("GET", f"/documents/{document}/tasks", None),
        ("GET", f"/tasks?kb={path_a}", None),
        ("GET", f"/reviews/{review_id}/diff", None),
        ("PUT", f"/documents/{document}/draft", {"revision": 1}),
        ("PATCH", f"/libraries/{path_a}/chunks/{uuid4()}", {"content": "updated"}),
        ("POST", f"/libraries/{path_a}/documents/{document}/reprocess", {"policy": {}}),
        ("POST", f"/documents/{document}/preview-tasks?revision=1", {}),
        ("POST", f"/tasks/{task_id}/retry", None),
        ("POST", f"/tasks/{task_id}/cancel", None),
        ("POST", f"/libraries/{path_a}/copy", {"name": "blocked clone"}),
        ("POST", f"/libraries/{mixed}/copy", {"name": "blocked mixed clone"}),
        ("DELETE", f"/libraries/{path_a}/documents/{document}", None),
    ]:
        blocked = await client.request(method, ROOT + path, headers=headers, json=body)
        assert (blocked.status_code, marker in blocked.text) == (404, False), path
    assert not (await client.get(f"{ROOT}/reviews", headers=headers)).json()["items"]
    assert not (await client.get(f"{ROOT}/tasks", headers=headers)).json()
    assert (await client.get(f"/api/v1/knowledge-bases/{path_a}/jobs")).status_code == 404
    assert (await client.get(f"/api/v1/knowledge-jobs/{job_id}/pages")).status_code == 404
    eligible = await client.get("/api/v1/open-platform/knowledge-bases")
    assert eligible.status_code == 200
    assert {entry["id"] for entry in eligible.json()} == {legacy_kb}

    search = await client.get(
        "/api/v1/knowledge/search", params={"q": "fixture", "kb": path_a}, headers=headers
    )
    assert search.json() == []
    unified = await client.post(
        f"{ROOT}/search", json={"query": "fixture", "kb_ids": [path_a]}, headers=headers
    )
    assert unified.status_code == 404
    catalogue = await client.get(f"{ROOT}/documents", headers=headers)
    assert catalogue.status_code == 200
    assert {entry["id"] for entry in catalogue.json()["items"]} == {legacy.json()["id"]}

    original_authorize = acl_reads.AclReads.require_document
    for method, path, body in [
        ("GET", source, None),
        ("GET", f"{ROOT}/documents/{document}", None),
        ("GET", f"{ROOT}/documents/{document}/download", None),
        ("POST", f"{ROOT}/documents/{document}/preview", {}),
        ("GET", f"{ROOT}/libraries/{path_a}/documents/{document}/markdown", None),
        ("GET", f"{ROOT}/tasks/{task_id}/result", None),
    ]:
        active_id = UUID(await bind(path_a))
        revoke_count = 0

        async def revoke_after_decision(self, principal, did, kb_id=None, active_id=active_id):
            nonlocal revoke_count
            permit = await original_authorize(self, principal, did, kb_id)
            await AclRepository(db).revoke(principal, active_id)
            revoke_count += 1
            return permit

        with monkeypatch.context() as patch:
            patch.setattr(acl_reads.AclReads, "require_document", revoke_after_decision)
            denied = await client.request(
                method,
                path,
                params={"kb": path_a},
                headers=headers,
                json=body,
            )
        assert revoke_count == 1
        assert denied.status_code == 404 and marker not in denied.text, path

    async with db.begin() as connection:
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
        assert any(
            row["reason_code"] == "ACL_ALLOW" and row["matched_acl_ids"] == [binding_a]
            for row in decisions
        )
        assert any(
            row["reason_code"] == "ACL_DENY" and row["live_revision"] >= 6 for row in decisions
        )
        assert {row["mode"] for row in decisions} == {"off", "shadow", "enforce"}
        assert any(
            row["mode"] == "shadow"
            and row["decision"] == "deny"
            and row["candidate_decision"] == "allow"
            and row["matched_acl_ids"] == [binding_a]
            and row["comparison"] == "UNEXPLAINED_NEW_ALLOW"
            for row in decisions
        )
        assert any(
            row["mode"] == "shadow"
            and row["decision"] == "deny"
            and row["candidate_reason_code"] == "ACL_DENY"
            and row["comparison"] == "MATCH"
            for row in decisions
        )
        assert any(row["reason_code"] == "ACL_PRINCIPAL_UNSUPPORTED" for row in decisions)
        assert all(marker not in str(row) for row in decisions)
        assert (
            await connection.scalar(
                text(
                    "SELECT count(*) FROM knowledge_bases WHERE tenant_id=:t AND name LIKE 'blocked%'"
                ),
                {"t": settings.tenant_id},
            )
        ) == 0
        assert (
            await connection.scalar(
                text("SELECT status FROM knowledge_tasks WHERE id=:id"),
                {"id": task_id},
            )
        ) == "completed"
        await connection.execute(
            text("DELETE FROM knowledge_acl_enrollments WHERE tenant_id=:t"),
            {"t": settings.tenant_id},
        )


async def test_open_platform_and_skill_consumers_withhold_enrolled_library(platform):
    client, runtime, settings = platform
    aid = (await create_agent(client))[0]["id"]
    protected = (await client.post("/api/v1/knowledge-bases", json={"name": "Restricted"})).json()[
        "id"
    ]
    legacy = (await client.post("/api/v1/knowledge-bases", json={"name": "Public"})).json()["id"]
    _, key = await application(client, aid, knowledge_base_ids=[protected, legacy])
    headers = open_headers(key["key"])
    before = await client.get(f"{PUBLIC}/knowledge-bases", headers=headers)
    assert before.status_code == 200
    assert {row["id"] for row in before.json()} == {legacy, protected}

    async with runtime.repository.engine.begin() as connection:
        await connection.execute(
            text("""INSERT INTO knowledge_acl_revisions(tenant_id,business_id,workspace_id)
                VALUES (:t,'customer-service','default')"""),
            {"t": settings.tenant_id},
        )
        await connection.execute(
            text("""INSERT INTO knowledge_acl_enrollments(
                kb_id,tenant_id,business_id,workspace_id,disposition_id
            ) VALUES (:kb,:t,'customer-service','default',:id)"""),
            {"t": settings.tenant_id, "kb": UUID(protected), "id": uuid4()},
        )

    listing = await client.get(f"{PUBLIC}/knowledge-bases", headers=headers)
    assert listing.status_code == 200
    assert {row["id"] for row in listing.json()} == {legacy}
    sync_path = f"{PUBLIC}/knowledge-bases/{protected}/documents"
    assert (await client.get(sync_path, headers=headers)).status_code == 404
    blocked = await client.put(
        sync_path + "/source-1", headers=headers, json={"title": "Synthetic", "content": "Blocked"}
    )
    assert blocked.status_code == 404
    assert (
        await client.get(f"{PUBLIC}/knowledge-bases/{legacy}/documents", headers=headers)
    ).json() == []

    business = runtime.groups.business
    executor = SkillTestExecutor(settings, None, business.retrieval, None, None)
    outcome = await executor.execute(
        tenant=settings.tenant_id,
        actor="synthetic",
        definition=SkillDefinition(
            type="knowledge",
            dependencies={"knowledge_base_ids": [protected]},
        ),
        payload={"query": "marker"},
        scenario="default",
    )
    assert outcome.reason_code == "knowledge_base_not_found"
    assert outcome.status == "error" and outcome.output is None


async def test_directory_acl_disclosure_rechecks_membership_and_policy(platform, monkeypatch):
    from contextlib import asynccontextmanager
    from datetime import UTC, datetime, timedelta
    from types import SimpleNamespace

    from test_authorization_phase_0 import _identity, _submit

    from agent_platform.applications.platform_runtime.knowledge_run_guard import KnowledgeRunGuard
    from agent_platform.core_platform.agent_runtime.worker import RuntimeWorker
    from agent_platform.core_platform.platform_services.identity.directory import (
        DirectoryRepository,
        ScopedDirectoryBinding,
    )

    client, runtime, settings = platform
    admin = await invite(client, "directory-admin", "admin")
    _, admin_headers = await activate(client, "directory-admin", admin["temporary_password"])
    viewer = await invite(client, "directory-viewer", "viewer")
    _, viewer_headers = await activate(client, "directory-viewer", viewer["temporary_password"])
    admin_headers["X-Workspace-ID"] = viewer_headers["X-Workspace-ID"] = "default"
    settings.knowledge_acl_mode = "enforce"
    settings.knowledge_directory_scope = activation = ScopedDirectoryBinding(
        tenant=settings.tenant_id,
        namespace="fixture",
        stream="main",
        business_id="customer-service",
        workspace_id="default",
        max_age_seconds=60,
    )
    uid = UUID(viewer["member"]["id"])
    db = runtime.repository.engine
    directory = DirectoryRepository(db, max_age=timedelta(seconds=60))
    kb = (await client.post("/api/v1/knowledge-bases", json={"name": "Organization"})).json()["id"]
    created = await client.post(
        f"/api/v1/knowledge-bases/{kb}/documents",
        json={"title": "Scoped", "content": "organization fixture"},
    )
    assert created.status_code == 201
    doc = created.json()["id"]
    async with db.begin() as connection:
        await connection.execute(
            text("""INSERT INTO knowledge_acl_revisions(tenant_id,business_id,workspace_id)
                    VALUES (:tenant,'customer-service','default')"""),
            {"tenant": settings.tenant_id},
        )
        await connection.execute(
            text("""INSERT INTO knowledge_acl_enrollments(kb_id,tenant_id,business_id,workspace_id,
                    disposition_id) VALUES (:kb,:tenant,'customer-service','default',:id)"""),
            {"tenant": settings.tenant_id, "kb": UUID(kb), "id": uuid4()},
        )
        await connection.execute(
            text("UPDATE knowledge_links SET published_version=draft_version WHERE kb_id=:kb"),
            {"kb": UUID(kb)},
        )
    now = datetime.now(UTC)
    first = {
        "cursor": 1,
        "event_id": "assign",
        "observed_at": now,
        "nodes": [
            {"external_id": "dept-old", "kind": "DEPARTMENT"},
            {"external_id": "dept-new", "kind": "DEPARTMENT"},
        ],
        "memberships": [{"external_id": "dept-old", "user_id": uid}],
    }
    assert (await directory.sync(activation.binding(), first)).reason == "APPLIED"
    membership = await directory.membership(activation.binding(), uid)
    _, subject = next(iter(membership.subjects))
    write = await client.post(
        f"{ROOT}/acl/bindings",
        headers=admin_headers | {"Idempotency-Key": str(uuid4())},
        json={
            "target_kind": "KB",
            "target_id": kb,
            "subject_type": "DEPARTMENT",
            "subject_id": str(subject),
            "action": "READ",
            "effect": "ALLOW",
        },
    )
    assert write.status_code == 201, write.text

    async def bind_search(subject_id):
        result = await client.post(
            f"{ROOT}/acl/bindings",
            headers=admin_headers | {"Idempotency-Key": str(uuid4())},
            json={
                "target_kind": "KB",
                "target_id": kb,
                "subject_type": "DEPARTMENT",
                "subject_id": str(subject_id),
                "action": "SEARCH",
                "effect": "ALLOW",
            },
        )
        assert result.status_code == 201, result.text
        return result.json()["id"]

    async def search():
        response = await client.post(
            f"{ROOT}/search",
            headers=viewer_headers,
            json={"kb_ids": [kb], "query": "organization", "mode": "keyword"},
        )
        assert response.status_code == 200, response.text
        return response.json()["items"]

    await bind_search(subject)
    allowed_hits = await search()
    assert len(allowed_hits) == 1 and "organization fixture" in allowed_hits[0]["excerpt"]

    identity = _identity(str(uid), role="viewer", tenant_id=settings.tenant_id)
    config = {
        "fingerprint": "review",
        "agent": {"id": str(uuid4()), "version": 1, "config": {"knowledge_base_ids": [kb]}},
    }
    queued = await _submit(runtime.repository, identity, config, "before-directory-move")
    async with db.begin() as connection:
        await connection.execute(
            text("""UPDATE runtime_conversations SET
                history='[{"role":"assistant","content":"organization fixture"}]'::jsonb
                WHERE authorization_owner_id=:owner AND tenant_id=:tenant"""),
            {"tenant": settings.tenant_id, "owner": str(uid)},
        )

    source = f"{ROOT}/documents/{doc}/source?kb={kb}"
    allowed = await client.get(source, headers=viewer_headers)
    assert allowed.status_code == 200, allowed.text
    assert "organization fixture" in allowed.text

    original_disclosure = acl_reads.AclReads.disclosure

    @asynccontextmanager
    async def move_before_disclosure(reads, permit):
        assert (
            await directory.sync(
                activation.binding(),
                first
                | {
                    "cursor": 2,
                    "event_id": "move",
                    "memberships": [{"external_id": "dept-new", "user_id": uid}],
                },
            )
        ).reason == "APPLIED"
        async with original_disclosure(reads, permit) as connection:
            yield connection

    with monkeypatch.context() as patch:
        patch.setattr(acl_reads.AclReads, "disclosure", move_before_disclosure)
        raced = await client.get(source, headers=viewer_headers)
    assert raced.status_code == 404 and "organization fixture" not in raced.text
    denied = await client.get(source, headers=viewer_headers)
    assert denied.status_code == 404 and "organization fixture" not in denied.text

    async def assert_replay_denied(run_id, *, historical=False):
        gateway = SimpleNamespace(run=AsyncMock())
        worker = RuntimeWorker(
            runtime.repository,
            gateway,
            settings,
            "review",
            protected_run_check=KnowledgeRunGuard(db, settings),
        )
        claimed = await runtime.repository.claim(worker.owner, 30, settings.tenant_id)
        assert claimed["id"] == run_id
        if historical:
            assert claimed["history"][0]["content"] == "organization fixture"
        await worker._execute(claimed)
        result = await runtime.repository.get(run_id, settings.tenant_id)
        assert result["status"] == "failed"
        assert result["error_code"] == "AUTHORIZATION_REVISION_CHANGED"
        assert not result["output"]
        gateway.run.assert_not_called()

    await assert_replay_denied(queued["id"], historical=True)
    assert await search() == []
    _, new_subject = next(iter((await directory.membership(activation.binding(), uid)).subjects))
    new_binding = await bind_search(new_subject)
    assert len(await search()) == 1

    policy_queued = await _submit(runtime.repository, identity, config, "before-policy-change")
    revoked = await client.delete(f"{ROOT}/acl/bindings/{new_binding}", headers=admin_headers)
    assert revoked.status_code == 204
    assert await search() == []

    await assert_replay_denied(policy_queued["id"])
