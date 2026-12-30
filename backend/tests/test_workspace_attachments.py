import hashlib
import io
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from openpyxl import Workbook
from pydantic import ValidationError

from agent_platform.applications.platform_runtime import attachment_tools as tools
from agent_platform.applications.platform_runtime.api.schemas import ConversationMessage
from agent_platform.applications.platform_runtime.delegation import Employee
from agent_platform.business_capabilities.attachments import ingestion, service
from agent_platform.core_platform.platform_services.persistence.store import DomainError


def test_exact_coverage_without_injected_headings():
    content = "# 资金预算\n" + "甲" * 49990 + "尾"
    chunks, outline, grids = ingestion.parse("预算.md", content.encode(), None)
    assert len(chunks) == 21 and not grids
    assert "".join(c["content"] for c in chunks) == content
    assert outline["headings"][0]["title"] == "# 资金预算"
    assert not outline["pages"]
    assert all(len(c["content"]) <= 2400 for c in chunks)


def test_table_rows_and_columns():
    book = Workbook()
    book.active.title = "预算"
    book.active.append(["项目", "金额"])
    book.active.append(["设备", 42])
    book.active.append(["服务", 100])
    buf = io.BytesIO()
    book.save(buf)
    _, outline, grids = ingestion.parse("项目.xlsx", buf.getvalue(), None)
    assert outline["tables"] == [{"sheet": "预算", "index": 1, "rows": 3}]
    args = tools.Table(attachment_id=uuid4(), start_row=2, rows=1, start_column=2)
    assert tools.table_slice(grids, args) == {"rows": [["42"]], "next_row": 3}


@pytest.mark.parametrize(
    "name", ["../file.md", "foo.exe", "bad\\file.csv", "file.txt\x00", "x:foo.txt"]
)
def test_reject_invalid_name(name):
    with pytest.raises(DomainError):
        service.limits(name)


def test_limits_and_protocol():
    aid = uuid4()
    body = ConversationMessage(content="check", attachment_ids=[aid])
    employee = Employee(task="budget", employee_id=uuid4(), attachment_ids=body.attachment_ids)
    assert employee.materials == []
    service.check_ids(employee.attachment_ids, {"attachment_ids": [str(aid)]})
    for ids in ([aid, aid], [uuid4()], [aid, uuid4()]):
        with pytest.raises(DomainError):
            service.check_ids(ids, {"attachment_ids": [str(aid)]})
    with pytest.raises(ValidationError):
        ConversationMessage(content="x", attachment_ids=[uuid4() for _ in range(11)])
    with pytest.raises(DomainError):
        ingestion.parse("x.txt", b"x" * 1_000_001, None)
    with pytest.raises(DomainError):
        ingestion.parse("x.txt", b"a\x00b", None)
    assert service.limits("原件.pptx")[1] == 50 * 1024**2


@pytest.mark.asyncio
async def test_original_integrity():
    item = {"original": b"original", "digest": hashlib.sha256(b"original").hexdigest()}
    assert await ingestion.original(item, None) == b"original"
    item["original"] = b"modified"
    with pytest.raises(DomainError):
        await ingestion.original(item, None)


@pytest.mark.asyncio
async def test_real_handlers_check_scope_and_log_without_content(monkeypatch):
    aid = uuid4()
    binding = SimpleNamespace(run_id=uuid4(), tenant_id="t", principal_id="p")
    row = {"owner": uuid4(), "lease_epoch": 2, "config": {"attachment_ids": [str(aid)]}}
    engine = MagicMock()
    engine.begin.return_value.__aenter__ = AsyncMock(return_value=object())
    wrapper = tools.AttachmentTools(None, engine, row)
    monkeypatch.setattr(tools, "restore_binding", lambda _: binding)
    monkeypatch.setattr(tools, "one", AsyncMock(return_value=row))
    allowed = AsyncMock(return_value=True)
    monkeypatch.setattr(tools, "run_allowed", allowed)
    log = AsyncMock()
    monkeypatch.setattr(tools, "audit", log)
    doc = {
        "id": aid,
        "name": "x.csv",
        "chars": 42,
        "parts": 1,
        "status": "ready",
        "outline": {},
        "grids": [{"rows": [["42"]]}],
    }
    owned = AsyncMock(return_value=doc)
    monkeypatch.setattr(service, "owned", owned)
    monkeypatch.setattr(
        service, "read", AsyncMock(return_value={"chunks": [{"content": "private"}]})
    )
    assert len(wrapper.schemas) == 5
    for name in tools.TOOLS:
        args = {} if name == "list_attachments" else {"attachment_id": str(aid)}
        if name == "search_attachment":
            args["query"] = "private"
        result = await wrapper.execute(name, args)
        assert result["ok"] and result["effect"] == "read"
    assert log.await_count == 5 and "private" not in str(log.await_args_list)
    assert not (await wrapper.execute("read_attachment", {"attachment_id": str(uuid4())}))["ok"]
    allowed.return_value = False
    assert not (await wrapper.execute("list_attachments", {}))["ok"]
    assert not (
        await wrapper.execute("read_attachment", {"attachment_id": str(aid), "count": 100})
    )["ok"]
    assert log.await_count == 5


def test_delegation_schema_adapts_to_private_files():
    from agent_platform.applications.platform_runtime.delegation import DelegationTools

    base = SimpleNamespace(schemas=[])
    for has_files in (True, False):
        wrapper = DelegationTools(
            base, None, {"config": {"attachment_ids": [str(uuid4())] if has_files else []}}
        )
        for spec in wrapper.schemas:
            func = spec["function"]
            if func["name"].startswith("delegate_"):
                props = func["parameters"]["properties"]
                assert ("attachment_ids" in props) == has_files
                assert ("materials" in props) != has_files


@pytest.mark.asyncio
async def test_worker_failure_retry_and_cleanup(monkeypatch):
    data = b"abc"
    item = {
        "id": uuid4(),
        "name": "abc.txt",
        "status": "parsing",
        "expired": False,
        "digest": hashlib.sha256(data).hexdigest(),
        "original": data,
        "ocr_text": None,
    }
    settings = SimpleNamespace(
        tenant_id="t",
        knowledge_s3_bucket="files",
        knowledge_s3_endpoint="s3",
        knowledge_s3_access_key=None,
        knowledge_s3_secret_key=None,
    )
    database = AsyncMock()
    archive = AsyncMock()
    monkeypatch.setattr(ingestion, "S3Archive", lambda _: archive)
    monkeypatch.setattr(ingestion, "one", AsyncMock(return_value=item))
    execute = AsyncMock()
    monkeypatch.setattr(ingestion, "execute", execute)
    archive.put.side_effect = OSError()
    assert await ingestion.process(database, settings)
    assert "status='failed'" in execute.await_args.args[1]
    database.execute.assert_not_called()
    archive.put.side_effect = None
    archive.get.return_value = data
    archive.put.return_value = {"key": ingestion.object_key(item), "bucket": "files"}
    assert await ingestion.process(database, settings)
    assert "status='ready'" in execute.await_args.args[1]
    assert execute.await_args.kwargs["archived"]
    assert database.execute.await_args.args[1][0]["content"] == "abc"
    item.update(status="deleted", object_key=ingestion.object_key(item), bucket="files")
    archive.delete.side_effect = OSError()
    await ingestion.process(database, settings)
    assert "retry_after" in execute.await_args.args[1]
    archive.delete.side_effect = None
    await ingestion.process(database, settings)
    assert "DELETE FROM" in execute.await_args.args[1]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "sizes", "error"),
    [
        ("parsing", [1], "attachment_not_ready"),
        ("failed", [1], "attachment_not_ready"),
        ("ready", [50 * 1024**2, 50 * 1024**2, 1], "attachments_too_large"),
    ],
)
async def test_bind_rejects_invalid_files_before_publishing_config(
    monkeypatch, status, sizes, error
):
    owned = AsyncMock(side_effect=[{"status": status, "size_bytes": n} for n in sizes])
    execute = AsyncMock()
    monkeypatch.setattr(service, "owned", owned)
    monkeypatch.setattr(service, "execute", execute)
    with pytest.raises(DomainError) as exc:
        await service.bind(object(), object(), uuid4(), [uuid4() for _ in sizes])
    assert exc.value.code == error
    assert all("UPDATE runtime_runs" not in call.args[1] for call in execute.await_args_list)


@pytest.mark.asyncio
async def test_bind_locks_in_stable_order_but_keeps_user_order(monkeypatch):
    ids = sorted([uuid4(), uuid4()], reverse=True)
    owned = AsyncMock(return_value={"status": "ready", "size_bytes": 50 * 1024**2})
    execute = AsyncMock()
    monkeypatch.setattr(service, "owned", owned)
    monkeypatch.setattr(service, "execute", execute)
    rid = uuid4()
    await service.bind(object(), object(), rid, ids)
    assert [call.args[2] for call in owned.await_args_list] == sorted(ids)
    assert all(call.kwargs["lock"].strip() == "FOR UPDATE" for call in owned.await_args_list)
    assert execute.await_args.kwargs == {"rid": rid, "ids": json.dumps(list(map(str, ids)))}
