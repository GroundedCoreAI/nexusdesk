"""OpenSandbox readiness and existing probe schema."""

import asyncio
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from agent_platform.applications.platform_runtime import worker_probe
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    Settings,
)

BACKEND = Path(__file__).resolve().parents[1]
REVISION = "0098_runtime_worker_probes"
PREVIOUS_REVISION = "0097_conversation_channel"


def test_no_local_probe_even_with_legacy_path():
    settings = Settings(codex_allowed_versions=("0.177.0",))
    assert asyncio.run(worker_probe.probe_runtime(settings)) == ("configuration_required", None)
    assert worker_probe.VERIFIED_STATUS != "cli_verified"


def test_remote_probe_requires_authenticated_listing(monkeypatch):
    from unittest.mock import AsyncMock

    from agent_platform.applications.platform_runtime import sandbox_deployment
    from agent_platform.core_platform.platform_services.integrations.sandbox.codex_lifecycle import (
        Page,
    )

    monkeypatch.setattr(sandbox_deployment, "verify_listeners", AsyncMock())

    class Client:
        async def search(self, correlation, page):
            return Page(page, 0, (), False)

    monkeypatch.setattr(sandbox_deployment, "qualified_client", lambda settings: Client())
    assert asyncio.run(worker_probe.probe_runtime(Settings())) == (
        "opensandbox_verified",
        "0.177.0",
    )
    monkeypatch.setattr(Client, "search", None)
    assert asyncio.run(worker_probe.probe_runtime(Settings())) == ("probe_failed", None)


class _OperationRecorder:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, statement: str) -> None:
        self.statements.append(" ".join(statement.split()))


def _migration_module():
    config = Config(str(BACKEND / "alembic.ini"))
    return ScriptDirectory.from_config(config).get_revision(REVISION).module


def test_0098_sits_on_the_linear_chain_under_one_head():
    migration = _migration_module()
    assert migration.revision == REVISION
    assert migration.down_revision == PREVIOUS_REVISION
    assert migration.branch_labels is None
    assert migration.depends_on is None
    # One head is a planning invariant: two heads would leave the probe table
    # on a branch a plain `alembic upgrade head` may never reach. Later
    # migrations chain on top of this one, so the chain is asserted instead of
    # pinning the head to this revision forever.
    script = ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1, heads
    assert REVISION in {item.revision for item in script.walk_revisions()}


def test_0098_upgrade_is_one_table_and_the_tenant_beat_index(monkeypatch):
    migration = _migration_module()
    recorder = _OperationRecorder()
    monkeypatch.setattr(migration, "op", recorder)

    migration.upgrade()

    assert len(recorder.statements) == 2
    table = recorder.statements[0]
    assert table.startswith("CREATE TABLE runtime_worker_probes")
    for column in (
        "worker_id uuid PRIMARY KEY",
        "tenant_id text NOT NULL",
        "host text NOT NULL",
        "status text NOT NULL",
        "version text",
        "checked_at timestamptz NOT NULL",
        "beat_at timestamptz NOT NULL",
    ):
        assert column in table, column
    # Additive only: the probe must never rewrite an existing execution table.
    assert "ALTER TABLE" not in " ".join(recorder.statements)
    assert recorder.statements[1] == (
        "CREATE INDEX runtime_worker_probes_tenant_beat"
        " ON runtime_worker_probes (tenant_id, beat_at)"
    )


def test_0098_downgrade_drops_the_probe_table(monkeypatch):
    migration = _migration_module()
    recorder = _OperationRecorder()
    monkeypatch.setattr(migration, "op", recorder)

    migration.downgrade()

    assert recorder.statements == ["DROP TABLE runtime_worker_probes"]
