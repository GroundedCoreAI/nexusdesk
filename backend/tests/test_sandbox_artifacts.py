import hashlib
import subprocess
import sys
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from test_execution_migration import migration_database as _migration_database
from test_sandbox_gateway import env as _gateway_env
from test_sandbox_gateway import plan

from agent_platform.applications.platform_runtime.sandbox_files import PROBE, SandboxFiles, budget
from agent_platform.business_capabilities.attachments import artifacts, ingestion, projects, service
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import Claim
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

env = _gateway_env
migration_database = _migration_database


def test_budget():
    mb = 1024**2
    budget([("a.pdf", 50 * mb)] * 2, 100 * mb)
    budget([("a.txt", 1)] * 10, 10)
    for batch in [
        [("a.pdf", 50 * mb)] * 2 + [("b.txt", 1)],
        [("a.txt", 1)] * 11,
        [("a.txt", 2 * mb + 1)],
    ]:
        with pytest.raises(DomainError):
            budget(batch, 101 * mb)


def test_probe(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes(b"ok")
    (tmp_path / "link.txt").symlink_to(p)
    for name, ok in [("a.txt", True), ("link.txt", False)]:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", PROBE, str(tmp_path), name, "2", "output"],
            capture_output=True,
            check=False,
        )
        assert (proc.returncode == 0) == ok
    for path in [
        "../main.py",
        ".env",
        "node_modules/a.js",
        "src/.git/config",
        "venv/a.py",
        "/tmp/main.py",
        "build/out.js",
        "secrets/a.py",
    ]:
        assert not projects.allowed(path)
    assert projects.allowed("src/main.py")


class Box:
    def __init__(self, handle, raw):
        self.id = handle
        self.raw = raw
        self.files = self.commands = self

    async def run(self, args):
        digest = hashlib.sha256(self.raw).hexdigest()
        return SimpleNamespace(
            exit_code=0, error=None, logs=SimpleNamespace(stdout=[SimpleNamespace(text=digest)])
        )

    async def read_bytes_stream(self, path, range_header):
        assert path == "/workspace/output/main.py"

        async def chunks():
            yield self.raw

        return chunks()


async def bridge(env):
    async with env.engine.connect() as c:
        row = await one(c, "SELECT * FROM runtime_runs WHERE id=:id", id=env.a.run_id)
    return SandboxFiles(
        env.engine,
        env.settings.model_copy(update={"opensandbox_artifacts_enabled": True}),
        row,
        env.claim,
        Box(env.handle, b"print(25)"),
    )


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.parametrize("revoke", [True, False])
async def test_publication(env, revoke):
    files = await bridge(env)
    data = files.box.raw
    out = artifacts.Output("main.py", len(data), hashlib.sha256(data).hexdigest())
    publish = await files.collect([out], 1024, {"main.py": "src/main.py"})
    async with env.engine.begin() as c:
        assert not (await service.list_owned(c, env.binding, "", None, 0, 10))["items"]
    if revoke:
        env.actions.clear()
        with pytest.raises(DomainError):
            await env.runs.finish(env.claim, "succeeded", publish)
        async with env.engine.begin() as c:
            assert not (await service.list_owned(c, env.binding, "", None, 0, 10))["items"]
        return
    ref, project = await env.runs.finish(env.claim, "succeeded", publish)
    assert ref["version"] == 1
    async with env.engine.begin() as c:
        history = [{"role": "assistant", "run_id": env.a.run_id}]
        await service.history_files(c, env.binding, history)
        item = history[0]["attachments"][0]
        assert item["artifact"] == ref
        assert (await service.read(c, item["id"]))["chunks"][0]["content"] == "print(25)"
        other = env.binding.model_copy(update={"principal_id": str(uuid4())})
        with pytest.raises(DomainError):
            await service.owned(c, other, item["id"])
        snap = project["project"]
        for owner, checksum in [(other, snap["sha256"]), (env.binding, "f" * 64)]:
            with pytest.raises(DomainError):
                await projects.restore(c, files.settings, owner, snap["id"], 1, checksum)
        assert await projects.restore(
            c, files.settings, env.binding, snap["id"], 1, snap["sha256"]
        ) == {"src/main.py": data}
        with pytest.raises(DomainError):
            await files.check(c)


@pytest.mark.asyncio
async def test_object_scope():
    with pytest.raises(DomainError):
        await ingestion.original(
            {
                "id": uuid4(),
                "original": None,
                "bucket": "other",
                "object_key": "unrelated",
                "size_bytes": 1,
            },
            None,
        )


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_edit_and_retry(env):
    files = await bridge(env)

    async def deliver():
        data = files.box.raw
        out = artifacts.Output("main.py", len(data), hashlib.sha256(data).hexdigest(), parent)
        callback = await files.collect([out], 1024)

        async def twice(c, row):
            first = await callback(c, row)
            assert await callback(c, row) == first
            return first

        return (await env.runs.finish(files.claim, "succeeded", twice))[0]

    parent = None
    first = await deliver()
    parent = UUID(first["id"])
    await env.runs.cleaned(Claim.from_row((await env.runs.recover())[0]), True)
    second = env.a.model_copy(update={"attempt": 2})
    await env.runs.submit(second)
    files.claim = Claim.from_row(await env.runs.dequeue(second.image, second.policy))
    files.box = Box(uuid4().hex, b"print(26)")
    await env.runs.bind(files.claim, files.box.id)
    await env.runs.command(files.claim)
    await env.auth.issue(second, files.claim, files.box.id, plan)
    updated = await deliver()
    assert updated["id"] != first["id"] and updated["version"] == 2
    async with env.engine.begin() as c:
        assert (
            await ingestion.original(
                await service.owned(c, env.binding, parent, "*"), files.settings
            )
            == b"print(25)"
        )
        assert len((await service.list_owned(c, env.binding, "", None, 0, 10))["items"]) == 2


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_s3(env):
    import secrets

    import boto3
    import moto
    from pydantic import SecretStr

    from agent_platform.core_platform.platform_services.storage.objects import S3Archive

    files = await bridge(env)
    with moto.mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        bucket = "private-" + uuid4().hex
        client.create_bucket(Bucket=bucket)
        files.settings = files.settings.model_copy(
            update={
                "knowledge_s3_bucket": bucket,
                "knowledge_s3_endpoint": None,
                "knowledge_s3_access_key": SecretStr(secrets.token_hex()),
                "knowledge_s3_secret_key": SecretStr(secrets.token_hex()),
            }
        )
        data = files.box.raw
        out = artifacts.Output("main.py", len(data), hashlib.sha256(data).hexdigest())
        callback = await files.collect([out], 1024)
        callback = await files.collect([out], 1024)
        ref = (await env.runs.finish(env.claim, "succeeded", callback))[0]
        async with env.engine.begin() as c:
            item = await service.owned(c, env.binding, UUID(ref["id"]), "*")
            assert item["original"] is None
            assert await ingestion.original(item, files.settings) == data
            assert client.list_objects_v2(Bucket=bucket)["KeyCount"] == 1
            await S3Archive(files.settings).put(item["object_key"], b"bad")
            with pytest.raises(DomainError, match="integrity"):
                await ingestion.original(item, files.settings)


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_stage_and_revoke(env, monkeypatch):
    from agent_platform.core_platform.platform_services.persistence.store import execute

    files = await bridge(env)
    aid = uuid4()
    raw = files.box.raw
    async with files.engine.begin() as c:
        await execute(
            c,
            """INSERT INTO workspace_attachments
            (id,tenant_id,business_id,workspace_id,principal_id,name,status,size_bytes,digest,original)
            VALUES (:id,:tenant,:business,:workspace,:principal,'test.py','ready',:size,:digest,:raw)""",
            **service.owner(env.binding),
            id=aid,
            size=len(raw),
            digest=hashlib.sha256(raw).hexdigest(),
            raw=raw,
        )
        await execute(
            c, "UPDATE runtime_runs SET owner=:owner WHERE id=:id", owner=uuid4(), id=env.a.run_id
        )
        await service.bind(c, env.binding, env.a.run_id, [aid])
        files.runtime = await one(c, "SELECT * FROM runtime_runs WHERE id=:id", id=env.a.run_id)
    sent = []

    async def write(path, data, digest):
        assert digest == hashlib.sha256(data).hexdigest()
        sent.append((path, data))
        env.actions.clear()

    monkeypatch.setattr(files, "send_input", write)
    with pytest.raises(DomainError, match="artifact_denied"):
        await files.stage(1024)
    assert sent == [("input-01.py", raw)]


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_workbook(env):
    from io import BytesIO

    from openpyxl import Workbook

    files = await bridge(env)
    book = Workbook()
    book.active.append(["金额"])
    for n in [10, 15, 25]:
        book.active.append([n])
    buffer = BytesIO()
    book.save(buffer)
    raw = buffer.getvalue()

    def declaration(data):
        return artifacts.Output("report.xlsx", len(data), hashlib.sha256(data).hexdigest())

    with pytest.raises(DomainError):
        await artifacts.prepare(
            files.engine,
            files.settings,
            env.binding,
            env.claim,
            env.handle,
            declaration(b"bad"),
            b"bad",
        )
    item = await artifacts.prepare(
        files.engine, files.settings, env.binding, env.claim, env.handle, declaration(raw), raw
    )
    assert "25" in item.parsed[0][0]["content"]


@pytest.mark.postgres
def test_migration(migration_database):
    from test_ticket_migrations import migrate, query

    url = migration_database
    migrate(url, "0124_codex_artifacts")
    migrate(url, "0123a_codex_gateway", direction="downgrade")
    assert query(url, "SELECT to_regclass('codex_artifacts') IS NULL")[0][0]
    migrate(url, "0124_codex_artifacts")
    query(
        url,
        """WITH r AS (INSERT INTO codex_sandbox_runs
        (correlation_id,tenant_id,business_id,workspace_id,actor,run_id,execution_id,attempt,
        fingerprint,deployment,image,policy,deadline)
        VALUES (gen_random_uuid(),'t','b','w','a',gen_random_uuid(),gen_random_uuid(),1,
        'f','d','i','p',now()) RETURNING correlation_id)
        INSERT INTO codex_artifacts(id,correlation_id,logical_name,version,mime,digest,size_bytes)
        SELECT gen_random_uuid(),correlation_id,'test.txt',1,'text/plain','hash',4 FROM r""",
    )
    result = migrate(url, "0123a_codex_gateway", direction="downgrade", success=False)
    assert "Retain private artifact versions" in result.stderr
    assert query(url, "SELECT count(*) FROM codex_artifacts")[0][0] == 1


def test_nested_source(tmp_path):
    from agent_platform.applications.platform_runtime.sandbox_exports import source_output
    from agent_platform.applications.platform_runtime.sandbox_files import PROJECT_DIRS

    assert source_output("main.py") == "main.py"
    assert source_output("lib/main.py") != source_output("src/main.py")
    for invalid in (
        "../src/main.py",
        "src/.env",
        "node_modules/main.py",
        "a//main.py",
        "a/b/../x.py",
        "v" * 200 + ".py",
    ):
        with pytest.raises(DomainError):
            source_output(invalid)
    (tmp_path / "link").symlink_to(tmp_path)
    for path, valid in [("a/b/main.py", True), ("link/b/main.py", False), ("../main.py", False)]:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", PROJECT_DIRS, str(tmp_path), path],
            capture_output=True,
            check=False,
        )
        assert (proc.returncode == 0) == valid
    assert (tmp_path / "a/b").is_dir() and not (tmp_path / "b").exists()
