import io
import os
from datetime import UTC, datetime
from uuid import UUID

import pytest
from docx import Document
from openpyxl import Workbook
from test_platform_postgres import platform as _platform_fixture

from agent_platform.business_capabilities.knowledge.chunking import ChunkingPolicy, chunk_pages
from agent_platform.business_capabilities.knowledge.parsers import parse_file
from agent_platform.business_capabilities.knowledge.retrieval import fuse

platform = _platform_fixture

ROOT = "/api/v1/knowledge-workspace"


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_copy_library_shares_document_but_owns_chunks_and_delete_preserves_source(platform):
    client, services, settings = platform
    workspace = services.groups.business.knowledge_workspace
    source = (await client.post("/api/v1/knowledge-bases", json={"name": "Original"})).json()["id"]
    path = ROOT + "/libraries/"
    content = b"# Warranty\n\nWarranty applies for one year."
    upload = await client.post(
        ROOT + "/uploads", params={"filename": "warranty.md", "kb": source}, content=content
    )
    assert upload.status_code == 202, upload.text
    did = upload.json()["id"]
    assert (await client.delete(path + source)).status_code == 409
    assert await workspace.run_next(settings.tenant_id)
    source_view = (await client.get(path + source)).json()
    response = await client.post(path + source + "/copy", json={"name": "Copy"})
    assert response.status_code == 201, response.text
    copy = response.json()["id"]
    copied_view = (await client.get(path + copy)).json()
    source_doc = source_view["documents"][0]
    copied_doc = copied_view["documents"][0]
    assert copied_doc["document_id"] == source_doc["document_id"] == did
    assert copied_doc["draft_version"] != source_doc["draft_version"]
    assert copied_doc["chunk_count"] == source_doc["chunk_count"] == 1
    assert copied_doc["published_version"] is None
    for library in [source, copy]:
        publish = await client.post(path + library + "/publish")
        assert publish.status_code == 202, publish.text
        assert await workspace.run_next(settings.tenant_id)
    chunks = []
    for library in [source, copy]:
        results = await client.post(
            ROOT + "/search", json={"query": "Warranty", "kb_ids": [library]}
        )
        assert results.status_code == 200, results.text
        chunks.append(results.json()["items"][0])
    assert chunks[0]["chunk_id"] != chunks[1]["chunk_id"]
    assert chunks[0]["excerpt"] == chunks[1]["excerpt"]
    edit = await client.put(
        ROOT + f"/documents/{did}/draft",
        json={"revision": source_doc["current_version"], "chunks": [{"content": "Updated terms"}]},
    )
    assert edit.status_code == 200, edit.text
    assert edit.json()["version"] > copied_doc["draft_version"]
    assert (await client.get(path + copy)).json()["documents"][0]["draft_version"] == copied_doc[
        "draft_version"
    ]
    app = await client.post(
        ROOT + "/applications", json={"name": "References copy", "knowledge_base_ids": [copy]}
    )
    assert app.status_code == 201, app.text
    checks = await client.get(path + copy + "/delete-check")
    assert checks.status_code == 200, checks.text
    assert checks.json()["references"] == [
        {"kind": "knowledge_application", "name": "References copy"}
    ]
    assert (await client.delete(path + copy)).status_code == 409
    assert (await client.delete(ROOT + "/applications/" + app.json()["id"])).status_code == 204
    removed = await client.delete(path + copy)
    assert removed.status_code == 204, removed.text
    assert (await client.get(path + copy)).status_code == 404
    bases = (await client.get("/api/v1/knowledge-bases")).json()
    assert source in {base["id"] for base in bases}
    assert copy not in {base["id"] for base in bases}
    assert (await client.get(ROOT + "/documents/" + did + "/download")).content == content
    assert (await client.get(path + source)).json()["published_document_count"] == 1


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.pg_knowledge
async def test_semantic_preview_cache_reused_for_pages_and_save(platform):
    import asyncio
    from unittest.mock import AsyncMock

    from test_model_gateway import setup

    client, services, settings = platform
    _, _, profile = await setup(client, "embed")
    w = services.groups.business.knowledge_workspace
    upload = await client.post(
        ROOT + "/uploads?filename=semantic.md", content=("知识段落。" * 500).encode()
    )
    did = upload.json()["id"]
    await w.run_next(settings.tenant_id)
    policy = {
        "strategy": "semantic",
        "semantic_profile_id": profile["id"],
        "semantic_profile_version": 1,
    }
    original = w.gateway.invoke
    w.gateway.invoke = AsyncMock(wraps=original)
    try:
        path = ROOT + f"/documents/{did}"
        first, second = await asyncio.gather(
            client.post(path + "/preview?limit=1", json=policy),
            client.post(path + "/preview?limit=1&offset=1", json=policy),
        )
        assert first.status_code == second.status_code == 200
        calls = w.gateway.invoke.call_count
        assert calls > 0
        await client.post(path + "/preview?limit=1", json=policy)
        assert w.gateway.invoke.call_count == calls
        response = await client.put(
            path + "/draft",
            json={
                "revision": 1,
                "policy": policy,
                "offset": 0,
                "replace_count": 1,
                "regenerate": True,
                "chunks": [{"content": "编辑后的语义分片"}],
            },
        )
        assert response.status_code == 200, response.text
        assert w.gateway.invoke.call_count == calls
        changed = await client.post(path + "/preview", json={**policy, "semantic_threshold": 0.9})
        assert changed.status_code == 200
        assert w.gateway.invoke.call_count > calls
    finally:
        w.gateway.invoke = original


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.pg_knowledge
async def test_paginated_chunks_preview_and_partial_save(platform):
    client, services, settings = platform
    content = "\n\n".join(f"Section {i}: " + "content " * 100 for i in range(65))
    upload = await client.post(ROOT + "/uploads?filename=pagination.md", content=content.encode())
    did = upload.json()["id"]
    await services.groups.business.knowledge_workspace.run_next(settings.tenant_id)
    path = ROOT + f"/documents/{did}"
    first = (await client.get(path)).json()
    assert len(first["chunks"]) == 20 and first["total"] > 40
    assert "content" not in first["version"] and "pages" not in first["version"]
    second = (await client.get(path + "?offset=20&limit=20&revision=1")).json()
    assert not ({x["id"] for x in first["chunks"]} & {x["id"] for x in second["chunks"]})
    assert (await client.get(path + "?limit=101")).status_code == 422
    source = (await client.get(path + "/source")).json()
    assert len(source["text"]) == 10000 and source["total"] > 10000
    policy = first["version"]["chunking"]
    body = {
        "revision": 1,
        "policy": policy,
        "offset": 20,
        "replace_count": 20,
        "chunks": [{k: x[k] for k in ("content", "source", "enabled")} for x in second["chunks"]],
    }
    body["chunks"][0]["content"] = "Edited second page"
    assert (await client.put(path + "/draft", json=body)).status_code == 200
    after = (await client.get(path)).json()
    assert after["total"] == first["total"]
    assert [x["content"] for x in after["chunks"]] == [x["content"] for x in first["chunks"]]
    assert (await client.get(path + "?offset=20")).json()["chunks"][0][
        "content"
    ] == "Edited second page"
    assert (await client.get(path + "?revision=1")).status_code == 409
    assert (await client.put(path + "/draft", json=body)).status_code == 409
    preview = (
        await client.post(path + "/preview?offset=20&limit=10&revision=2", json=policy)
    ).json()
    assert len(preview["chunks"]) == 10 and preview["total"] > 40
    assert (await client.get(path + "?offset=10000")).json()["chunks"] == []


def test_office_and_table_extraction():
    doc = Document()
    doc.add_heading("退款规则", level=1)
    doc.add_paragraph("收到商品七天内可以申请退款。")
    out = io.BytesIO()
    doc.save(out)
    pages = parse_file("policy.docx", out.getvalue())
    assert "退款规则" in pages[0]["text"]
    book = Workbook()
    sheet = book.active
    sheet.append(["问题", "答案"])
    sheet.append(["如何退款", "在订单页面申请。" * 60])
    out = io.BytesIO()
    book.save(out)
    pages = parse_file("faq.xlsx", out.getvalue())
    chunks = chunk_pages(pages, ChunkingPolicy(strategy="faq", size=200, overlap=20))
    assert len(chunks) > 1
    assert all(
        c["content"].startswith("问题：如何退款") and len(c["content"]) <= 200 for c in chunks
    )
    assert chunks[0]["source"]["sheet"] == "Sheet"
    assert chunk_pages(pages, ChunkingPolicy(strategy="table", sheet_name="Missing")) == []


def test_rank_fusion_does_not_compare_raw_scores():
    a = {"chunk_id": "a", "score": 0.01}
    b = {"chunk_id": "b", "score": 1000}
    hits = fuse([("keyword", [a, b]), ("vector", [a])])
    assert hits[0]["chunk_id"] == "a"
    assert hits[0]["channels"] == ["keyword", "vector"]


def test_pdf_pptx_csv_and_whole_document_limits():
    from pptx import Presentation
    from pptx.util import Inches
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    pdf = PdfWriter()
    page = pdf.add_blank_page(width=300, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 200 Td (Refund within seven days) Tj ET")
    page[NameObject("/Contents")] = stream
    output = io.BytesIO()
    pdf.write(output)
    parsed = parse_file("policy.pdf", output.getvalue())
    assert "Refund" in parsed[0]["text"] and parsed[0]["source"]["page_num"] == 1
    slides = Presentation()
    slide = slides.slides.add_slide(slides.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text = "Support policy"
    output = io.BytesIO()
    slides.save(output)
    assert "Support policy" in parse_file("policy.pptx", output.getvalue())[0]["text"]
    csv = parse_file("faq.csv", "标题,\n问题,答案\n退款,七天内申请\n".encode())
    chunks = chunk_pages(csv, ChunkingPolicy(strategy="faq", header_row=2))
    assert "问题：退款" in chunks[0]["content"] and chunks[0]["source"]["row_start"] == 3
    with pytest.raises(ValueError, match="whole_document_exceeds"):
        chunk_pages(
            [{"page_num": 1, "text": "a" * 70}, {"page_num": 2, "text": "b" * 70}],
            ChunkingPolicy(strategy="whole", size=100, overlap=0),
        )


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_workspace_publish_draft_isolation_and_tenant(platform):
    client, services, settings = platform
    w = services.groups.business.knowledge_workspace
    kb = (await client.post("/api/v1/knowledge-bases", json={"name": "Workspace"})).json()
    state = (await client.get(ROOT + f"/libraries/{kb['id']}")).json()
    assert state["vector_ready"] is False and state["published_document_count"] == 0
    unavailable = await client.post(
        ROOT + "/search", json={"query": "退款", "kb_ids": [kb["id"]], "mode": "hybrid"}
    )
    assert unavailable.status_code == 409
    assert "knowledge_index_not_ready" in unavailable.text
    upload = await client.post(
        ROOT + "/uploads?filename=policy.md", content="# 退款\n七天内申请退款。".encode()
    )
    assert upload.status_code == 202, upload.text
    did = upload.json()["id"]
    assert await w.run_next(settings.tenant_id)
    detail = (await client.get(ROOT + f"/documents/{did}")).json()
    assert detail["processing"] == "ready", detail
    assert detail["chunks"]
    listed = (await client.get(ROOT + "/documents")).json()["items"][0]
    assert listed["chunk_count"] == detail["total"]
    assert listed["published_library_count"] == listed["pending_library_count"] == 0
    assert (await client.get(ROOT + "/documents")).json()["total"] == 1
    assert (
        await client.post(ROOT + f"/libraries/{kb['id']}/documents", json={"document_id": did})
    ).status_code == 200
    assert (await client.post(ROOT + f"/libraries/{kb['id']}/publish")).status_code == 202
    assert await w.run_next(settings.tenant_id)
    result = await client.post(ROOT + "/search", json={"query": "退款", "kb_ids": [kb["id"]]})
    assert result.status_code == 200, result.text
    assert result.json()["items"][0]["version"] == 1
    edited = await client.put(
        ROOT + f"/documents/{did}/draft",
        json={"revision": 1, "chunks": [{"content": "一年保修。"}]},
    )
    assert edited.status_code == 200, edited.text
    listed = (await client.get(ROOT + "/documents")).json()["items"][0]
    assert (
        listed["library_count"]
        == listed["published_library_count"]
        == listed["pending_library_count"]
        == 1
    )
    result = await client.post(ROOT + "/search", json={"query": "退款", "kb_ids": [kb["id"]]})
    assert result.json()["items"][0]["version"] == 1
    stale = await client.put(ROOT + f"/documents/{did}/draft", json={"revision": 1})
    assert stale.status_code == 409
    with pytest.raises(Exception, match="not_found"):
        await w.detail("other-tenant", UUID(did))
    assert (
        await client.patch(ROOT + f"/documents/{did}", json={"enabled": False})
    ).status_code == 200
    result = await client.post(ROOT + "/search", json={"query": "退款", "kb_ids": [kb["id"]]})
    assert result.json()["items"] == []
    analytics = await client.get(ROOT + "/analytics/overview", params={"kb": kb["id"]})
    assert analytics.status_code == 200, analytics.text
    stats = analytics.json()
    assert stats["search_total"] == 4
    assert stats["search_success_total"] == 3
    assert stats["search_hit_total"] == 2
    assert stats["library_usage"][0]["calls"] == 4
    assert stats["library_usage"][0]["hits"] == 2


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_workspace_import_applies_explicit_policy_and_creates_draft_link(platform):
    client, services, settings = platform
    library = await client.post("/api/v1/knowledge-bases", json={"name": "Import wizard"})
    kid = library.json()["id"]
    response = await client.post(
        ROOT + "/uploads",
        params={
            "filename": "wizard.md",
            "kb": kid,
            "strategy": "fixed",
            "size": 200,
            "overlap": 20,
        },
        content=("# Warranty\n\n" + "Warranty applies for one year. " * 100).encode(),
    )
    assert response.status_code == 202, response.text
    assert await services.groups.business.knowledge_workspace.run_next(settings.tenant_id)
    doc = (await client.get(ROOT + "/documents/" + response.json()["id"])).json()
    assert doc["processing"] == "ready"
    assert doc["version"]["chunking"]["strategy"] == "fixed"
    assert doc["version"]["chunking"]["size"] == 200
    assert doc["version"]["chunking"]["overlap"] == 20
    assert doc["libraries"][0]["kb_id"] == kid
    assert doc["libraries"][0]["published_version"] is None


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.pg_knowledge
async def test_knowledge_library_create_persists_metadata_and_chunking(platform):
    client, _, _ = platform
    created = await client.post(
        "/api/v1/knowledge-bases",
        json={
            "name": "New library",
            "business": "Support",
            "type": "FAQ",
            "description": "Real metadata",
            "chunking": {"strategy": "fixed", "size": 600, "overlap": 60},
        },
    )
    assert created.status_code == 201, created.text
    row = created.json()
    assert row["spec"]["description"] == "Real metadata"
    assert row["settings"]["chunking"]["size"] == 600
    listed = (await client.get("/api/v1/knowledge-bases")).json()
    assert next(item for item in listed if item["id"] == row["id"])["chunk_count"] == 0


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.pg_knowledge
async def test_document_center_rename_and_delete_folder(platform):
    client, _, _ = platform
    root = ROOT + "/folders"
    parent = (await client.post(root, json={"name": "Parent"})).json()["id"]
    child = (await client.post(root, json={"name": "Child", "parent_id": parent})).json()["id"]
    renamed = await client.patch(root + "/" + child, json={"name": "Renamed"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Renamed"
    assert (await client.post(root, json={"name": " Parent "})).status_code == 409
    assert (
        await client.post(root, json={"name": "renamed", "parent_id": parent})
    ).status_code == 409
    sibling = (await client.post(root, json={"name": "Sibling", "parent_id": parent})).json()["id"]
    assert (await client.patch(root + "/" + sibling, json={"name": "Renamed"})).status_code == 409
    assert (await client.delete(root + "/" + sibling)).status_code == 204
    other = (await client.post(root, json={"name": "Renamed"})).json()["id"]
    assert (await client.delete(root + "/" + other)).status_code == 204
    assert (await client.delete(root + "/" + parent)).status_code == 409
    uploaded = await client.post(
        ROOT + f"/uploads?filename=file.md&folder={child}", content=b"# File"
    )
    assert uploaded.status_code == 202
    assert (await client.delete(root + "/" + child)).status_code == 409
    assert (await client.delete(ROOT + "/documents/" + uploaded.json()["id"])).status_code == 200
    assert (await client.delete(root + "/" + child)).status_code == 204
    assert (await client.delete(root + "/" + parent)).status_code == 204


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_document_center_filters_and_preserves_shared_file(platform):
    client, services, settings = platform
    workspace = services.groups.business.knowledge_workspace
    uploaded = await client.post(ROOT + "/uploads?filename=shared.md", content=b"# Shared")
    assert uploaded.status_code == 202, uploaded.text
    document_id = uploaded.json()["id"]
    assert await workspace.run_next(settings.tenant_id)

    for name in ("First", "Second"):
        library = await client.post("/api/v1/knowledge-bases", json={"name": name})
        assert library.status_code == 201, library.text
        link = await client.post(
            ROOT + f"/libraries/{library.json()['id']}/documents",
            json={"document_ids": [document_id]},
        )
        assert len(link.json()["linked"]) == 1
        if name == "First":
            first_library_id = library.json()["id"]

    review_path = ROOT + f"/libraries/{first_library_id}/documents/{document_id}/review"
    first_review = await client.post(review_path)
    assert first_review.status_code == 200, first_review.text
    assert (await client.post(review_path)).json() == first_review.json()
    queue = await client.get(ROOT + "/reviews?status=pending")
    assert queue.json()["items"][0]["document_id"] == document_id
    assert queue.json()["items"][0]["quality_report"]["chunk_count"] > 0
    audit_rows = await client.get(ROOT + f"/libraries/{first_library_id}/audit")
    assert audit_rows.status_code == 200, audit_rows.text
    assert any(item["action"] == "knowledge.review_submitted" for item in audit_rows.json())
    tasks = await client.get(ROOT + f"/tasks?kb={first_library_id}")
    assert tasks.status_code == 200, tasks.text
    assert any(str(item["resource_id"]) == document_id for item in tasks.json())

    listing = await client.get(ROOT + "/documents?referenced=true&limit=1")
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["library_count"] == 2
    assert (await client.get(ROOT + "/documents?referenced=false")).json()["total"] == 0

    url = ROOT + f"/documents/{document_id}"
    assert (await client.delete(url + "?only_unreferenced=true")).status_code == 409
    assert (
        await client.delete(ROOT + f"/libraries/{first_library_id}/documents/{document_id}")
    ).status_code == 200
    assert (await client.get(url + "/download")).content == b"# Shared"
    assert (await client.get(ROOT + "/documents?referenced=true")).json()["items"][0][
        "library_count"
    ] == 1


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_workspace_cancel_and_viewer(platform):
    client, services, settings = platform
    uploaded = (await client.post(ROOT + "/uploads?filename=a.txt", content=b"hello world")).json()
    assert (await client.post(ROOT + f"/tasks/{uploaded['task_id']}/cancel")).status_code == 200
    assert not await services.groups.business.knowledge_workspace.run_next(settings.tenant_id)
    cancelled = (await client.get(ROOT + f"/documents/{uploaded['id']}")).json()
    assert cancelled["processing"] == "cancelled"
    denied = await client.post(
        ROOT + "/folders",
        json={"name": "forbidden"},
        headers={"Authorization": "Bearer platform-viewer"},
    )
    assert denied.status_code == 403


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.skipif(os.environ.get("KNOWLEDGE_LIVE") != "1", reason="Opt-in real Milvus test")
async def test_live_vector_publication_and_agent_retrieval(platform):
    from test_model_gateway import setup

    client, services, settings = platform
    _, _, embedding = await setup(client, "embed")
    _, _, rerank = await setup(client, "rerank")
    created = await client.post(
        "/api/v1/knowledge-bases",
        json={
            "name": "Milvus live",
            "mode": "hybrid",
            "embedding": {"id": embedding["id"], "version": 1},
        },
    )
    assert created.status_code == 201, created.text
    kid = created.json()["id"]
    settings_response = await client.put(
        ROOT + f"/libraries/{kid}/settings",
        json={
            "revision": 1,
            "settings": {
                "mode": "hybrid",
                "embedding": {"id": embedding["id"], "version": 1},
                "rerank": {"id": rerank["id"], "version": 1},
            },
        },
    )
    assert settings_response.status_code == 200, settings_response.text
    upload = await client.post(
        ROOT + f"/uploads?filename=live.md&mode=automatic&kb={kid}",
        content="# 退款政策\n签收七天内可申请退款。".encode(),
    )
    assert upload.status_code == 202, upload.text
    w = services.groups.business.knowledge_workspace
    await w.run_next(settings.tenant_id)
    await w.run_next(settings.tenant_id)
    tasks = (await client.get(ROOT + "/tasks")).json()
    assert all(t["status"] == "completed" for t in tasks), tasks
    response = await client.post(ROOT + "/search", json={"query": "退款", "kb_ids": [kid]})
    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["channels"] == ["keyword", "vector"]
    assert "rerank_score" in response.json()["items"][0]
    assert await services.groups.business.retrieval.for_agent(
        settings.tenant_id, "退款", [UUID(kid)]
    )
    did = upload.json()["id"]
    replacement = await client.post(
        ROOT + f"/documents/{did}/replace?filename=live.md",
        content="# 保修\n设备支持一年保修。".encode(),
    )
    assert replacement.status_code == 202, replacement.text
    await w.run_next(settings.tenant_id)
    await client.post(ROOT + f"/libraries/{kid}/documents", json={"document_id": did})
    await client.post(ROOT + f"/libraries/{kid}/publish")
    original_request = services.groups.business.vector_index.request
    from agent_platform.core_platform.platform_services.persistence.store import DomainError

    async def fail_upsert(path, body):
        if path == "entities/upsert":
            raise DomainError("test_index_provider_failure", 502)
        return await original_request(path, body)

    services.groups.business.vector_index.request = fail_upsert
    try:
        await w.run_next(settings.tenant_id)
    finally:
        services.groups.business.vector_index.request = original_request
    library = (await client.get(ROOT + f"/libraries/{kid}")).json()
    assert library["documents"][0]["published_version"] == 1
    response = await client.post(ROOT + "/search", json={"query": "退款", "kb_ids": [kid]})
    assert response.status_code == 200 and response.json()["items"][0]["version"] == 1
    # Dispose only the collection created by this test.
    from agent_platform.core_platform.platform_services.persistence.store import one

    async with services.groups.runtime.engine.connect() as c:
        index = await one(
            c, "SELECT collection_name FROM knowledge_vector_indexes WHERE kb_id=:k", k=UUID(kid)
        )
    await services.groups.business.vector_index.request(
        "collections/drop", {"collectionName": index["collection_name"]}
    )


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.pg_knowledge
async def test_draft_index_builds_after_upload_and_chunk_edit_without_publishing(platform):
    from test_model_gateway import setup

    client, services, settings = platform
    _, _, embedding = await setup(client, "embed")
    created = await client.post(
        "/api/v1/knowledge-bases",
        json={
            "name": "Draft index test",
            "mode": "hybrid",
            "embedding": {"id": embedding["id"], "version": 1},
            "chunking": {"strategy": "recursive", "size": 250, "overlap": 0},
        },
    )
    assert created.status_code == 201, created.text
    kid = created.json()["id"]
    immutable = await client.put(
        ROOT + f"/libraries/{kid}/settings",
        json={"revision": 1, "settings": {"mode": "keyword", "embedding": None}},
    )
    assert immutable.status_code == 409, immutable.text
    defaults = await client.put(
        ROOT + f"/libraries/{kid}/settings",
        json={
            "revision": 1,
            "settings": {
                "mode": "hybrid",
                "embedding": {"id": embedding["id"], "version": 1},
                "chunking": {"strategy": "hybrid", "size": 250, "overlap": 0},
            },
        },
    )
    assert defaults.status_code == 200, defaults.text
    upload = await client.post(
        ROOT + f"/uploads?filename=draft-index.md&kb={kid}",
        content=b"Refunds are available for seven days after purchase.",
    )
    assert upload.status_code == 202, upload.text
    w = services.groups.business.knowledge_workspace
    await w.run_next(settings.tenant_id)
    await w.run_next(settings.tenant_id)

    async def document():
        response = await client.get(ROOT + f"/libraries/{kid}")
        assert response.status_code == 200, response.text
        assert response.json()["documents"], [
            row["error_code"] for row in (await client.get(ROOT + "/tasks")).json()
        ]
        return response.json()["documents"][0]

    draft = await document()
    assert draft["published_version"] is None
    assert draft["embedding_count_source"] == "draft"
    first_publish = await client.post(ROOT + f"/libraries/{kid}/publish")
    assert first_publish.status_code == 202, first_publish.text
    await w.run_next(settings.tenant_id)
    assert (await document())["published_version"] == 1

    listing = await client.get(ROOT + f"/libraries/{kid}/chunks")
    chunk = listing.json()["items"][0]
    path = ROOT + f"/libraries/{kid}/chunks/{chunk['id']}"
    edit = await client.patch(path, json={"content": "Refunds are available for fifteen days."})
    assert edit.status_code == 200, edit.text
    assert (await client.patch(path, json={"content": "Stale edit"})).status_code == 409
    await w.run_next(settings.tenant_id)
    draft = await document()
    assert draft["published_version"] == 1
    assert draft["draft_version"] == 2
    assert draft["embedding_count_source"] == "draft"
    published = await client.get(ROOT + f"/libraries/{kid}/chunks?view=published")
    assert "seven" in published.json()["items"][0]["content"]
    working = await client.get(ROOT + f"/libraries/{kid}/chunks")
    assert "fifteen" in working.json()["items"][0]["content"]

    async def no_rebuild(*args, **kwargs):
        raise AssertionError("Publishing a current draft must reuse its index")

    w.vector.build = no_rebuild
    second_publish = await client.post(ROOT + f"/libraries/{kid}/publish")
    assert second_publish.status_code == 202, second_publish.text
    await w.run_next(settings.tenant_id)
    assert (await document())["published_version"] == 2

    original_build = type(w.vector).build.__get__(w.vector)
    w.vector.build = original_build
    did = upload.json()["id"]
    response = await client.post(
        ROOT + f"/libraries/{kid}/documents/{did}/reprocess",
        json={
            "policy": {"strategy": "fixed", "size": 250, "overlap": 0},
        },
    )
    assert response.status_code == 202, response.text
    await w.run_next(settings.tenant_id)
    await w.run_next(settings.tenant_id)
    reprocessed = await document()
    assert reprocessed["chunking_strategy"] == "fixed"
    assert reprocessed["draft_version"] == 3
    assert reprocessed["published_version"] == 2
    assert reprocessed["embedding_count_source"] == "draft"


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.pg_knowledge
async def test_legacy_library_gets_default_embedding_without_changing_explicit_keyword_library(
    platform,
):
    from sqlalchemy import text
    from test_model_gateway import setup

    client, services, _ = platform
    _, _, profile = await setup(client, "embed")
    explicit = (
        await client.post("/api/v1/knowledge-bases", json={"name": "Keyword library"})
    ).json()
    legacy = (await client.post("/api/v1/knowledge-bases", json={"name": "Legacy library"})).json()
    async with services.groups.runtime.engine.begin() as connection:
        await connection.execute(
            text("UPDATE knowledge_bases SET settings='{}' WHERE id=:k"),
            {"k": UUID(legacy["id"])},
        )
    first = (await client.get(ROOT + f"/libraries/{legacy['id']}")).json()
    second = (await client.get(ROOT + f"/libraries/{legacy['id']}")).json()
    assert first["settings"]["embedding"] == {"id": profile["id"], "version": 1}
    assert first["settings"]["mode"] == "hybrid"
    assert first["revision"] == second["revision"]
    assert not first["published_settings"].get("embedding")
    keyword = (await client.get(ROOT + f"/libraries/{explicit['id']}")).json()
    assert keyword["settings"]["embedding"] is None


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_exchange_policy_visible_only_after_second_publication(platform):
    client, services, settings = platform
    workspace = services.groups.business.knowledge_workspace
    kb = (await client.post("/api/v1/knowledge-bases", json={"name": "Exchanges"})).json()["id"]
    library = f"{ROOT}/libraries/{kb}"
    start = datetime.now(UTC).date()

    async def upload(name: str, content: bytes) -> None:
        response = await client.post(
            ROOT + "/uploads", params={"filename": name, "kb": kb}, content=content
        )
        assert response.status_code == 202, response.text
        assert await workspace.run_next(settings.tenant_id)

    async def publish() -> None:
        response = await client.post(library + "/publish")
        assert response.status_code == 202, response.text
        assert await workspace.run_next(settings.tenant_id)

    async def search() -> list[dict]:
        result = await client.post(ROOT + "/search", json={"query": "exchange", "kb_ids": [kb]})
        assert result.status_code == 200, result.text
        return result.json()["items"]

    await upload("returns.md", b"Returns within fourteen days.")
    await publish()
    await upload("exchange.md", b"Exchange within 21 days.")
    draft = (await client.get(library)).json()
    assert draft["published_document_count"] == 1
    assert len(draft["documents"]) == 2
    assert await search() == []
    await publish()
    live = (await client.get(library)).json()
    assert live["published_document_count"] == 2
    [hit] = await search()
    exchange = next(doc for doc in live["documents"] if doc["document_id"] == hit["document_id"])
    assert hit["version"] == exchange["published_version"] == exchange["draft_version"]
    assert exchange["chunk_count"] == 1 and "21 days" in hit["excerpt"]
    analytics = await client.get(
        ROOT + "/analytics/overview",
        params={"kb": kb, "start": start, "end": datetime.now(UTC).date()},
    )
    assert analytics.status_code == 200, analytics.text
    assert analytics.json()["search_total"] == 2
    assert analytics.json()["search_hit_total"] == 1
