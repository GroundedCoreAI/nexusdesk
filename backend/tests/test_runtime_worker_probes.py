"""Runtime worker probe: the status matrix the console renders and 0098's shape.

``probe_codex`` is the only place that knows *why* a worker cannot run the CLI,
and the 执行引擎 panel renders exactly these six states. Each one names a
different operator action, so a status the probe can return but the console
cannot explain is a dead end for whoever has to repair the deployment; every
branch is pinned here, plus the migration that stores the reports.
"""

import asyncio
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from agent_platform.applications.platform_runtime import worker_probe
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    CODEX_CLI_MIN_MEMORY_BYTES,
    Settings,
)

BACKEND = Path(__file__).resolve().parents[1]
REVISION = "0098_runtime_worker_probes"
PREVIOUS_REVISION = "0097_conversation_channel"

VERSION_LINE = "codex-cli 0.177.0"
EXEC_HELP = "Usage: codex exec [OPTIONS]\n  --ephemeral  Run without persisting session files\n"
EXEC_HELP_WITHOUT_EPHEMERAL = "Usage: codex exec [OPTIONS]\n  --sandbox <MODE>\n"


def _settings(path: str, versions: tuple[str, ...] = ()) -> Settings:
    return Settings(
        _env_file=None,
        codex_cli_executable_path=path,
        codex_allowed_versions=versions,
        # Pinning a CLI path is the fact that the 1 GiB ceiling keys on, so a
        # Settings built for the probe must satisfy it: the subject here is the
        # status matrix, not the sizing rule.
        execution_resource_memory_bytes=CODEX_CLI_MIN_MEMORY_BYTES,
    )


def _probe(
    monkeypatch,
    settings: Settings,
    *,
    version_out: str = VERSION_LINE,
    help_out: str = EXEC_HELP,
    error: Exception | None = None,
) -> tuple[tuple[str, str | None], list[tuple[str, tuple[str, ...]]]]:
    """Run the probe against a fake CLI process, recording what it was asked."""

    calls: list[tuple[str, tuple[str, ...]]] = []

    async def fake_cli(path: str, *args: str) -> str:
        calls.append((path, args))
        if error is not None:
            raise error
        return version_out if args == ("--version",) else help_out

    monkeypatch.setattr(worker_probe, "_cli_output", fake_cli)
    return asyncio.run(worker_probe.probe_codex(settings)), calls


def test_probe_reports_missing_when_no_cli_is_configured_or_discoverable(monkeypatch, tmp_path):
    monkeypatch.setattr(worker_probe, "_detected_cli", lambda: None)
    assert asyncio.run(worker_probe.probe_codex(_settings(""))) == ("missing", None)


def test_probe_refuses_a_shell_launcher_the_runtime_cannot_spawn(tmp_path):
    # The Host launches a binary directly; a npm-style .cmd/.ps1 shim is not a
    # spawn target, and reporting it as present would be false comfort.
    launcher = tmp_path / "codex.cmd"
    launcher.write_text("", encoding="utf-8")
    assert asyncio.run(worker_probe.probe_codex(_settings(str(launcher)))) == (
        "unsupported_launcher",
        None,
    )


def test_probe_stops_after_an_unreadable_version_and_never_probes_exec(monkeypatch, tmp_path):
    cli = str(tmp_path / "codex")
    (status, version), calls = _probe(
        monkeypatch, _settings(cli), version_out="codex 1.2.x nightly"
    )
    assert (status, version) == ("probe_failed", None)
    assert calls == [(cli, ("--version",))]


def test_probe_fails_when_the_binary_cannot_start(monkeypatch, tmp_path):
    (status, version), _ = _probe(
        monkeypatch, _settings(str(tmp_path / "codex")), error=OSError("permission denied")
    )
    assert (status, version) == ("probe_failed", None)


def test_probe_flags_a_cli_without_the_ephemeral_exec_surface(monkeypatch, tmp_path):
    # The adapter drives `codex exec --ephemeral`; an older CLI without it would
    # fail on the first turn, so it is a protocol mismatch, not a version one.
    (status, version), _ = _probe(
        monkeypatch,
        _settings(str(tmp_path / "codex"), ("0.177.0",)),
        help_out=EXEC_HELP_WITHOUT_EPHEMERAL,
    )
    assert (status, version) == ("incompatible", "0.177.0")


def test_probe_requires_a_version_allowlist_even_when_the_cli_is_configured(monkeypatch, tmp_path):
    # A configured path alone is not a verified lane: without a pinned allowlist
    # the deployment cannot say which binary it trusts.
    (status, version), _ = _probe(monkeypatch, _settings(str(tmp_path / "codex")))
    assert (status, version) == ("configuration_required", "0.177.0")


def test_probe_flags_a_version_outside_the_allowlist(monkeypatch, tmp_path):
    (status, version), _ = _probe(monkeypatch, _settings(str(tmp_path / "codex"), ("0.169.0",)))
    assert (status, version) == ("incompatible", "0.177.0")


def test_probe_verifies_the_pinned_cli(monkeypatch, tmp_path):
    (status, version), calls = _probe(monkeypatch, _settings(str(tmp_path / "codex"), ("0.177.0",)))
    assert (status, version) == ("cli_verified", "0.177.0")
    assert calls[-1][1] == ("exec", "--help")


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


def test_local_defaults_pin_only_the_detected_version_and_current_tenant(monkeypatch, tmp_path):
    cli = str(tmp_path / "codex")
    monkeypatch.setattr(worker_probe, "_detected_cli", lambda: cli)

    async def output(path, *args):
        assert path == cli
        return VERSION_LINE if args == ("--version",) else EXEC_HELP

    monkeypatch.setattr(worker_probe, "_cli_output", output)
    settings = Settings(_env_file=None, tenant_id="mine", environment="development")
    resolved = asyncio.run(worker_probe.local_codex_defaults(settings))
    assert resolved.codex_allowed_versions == ("0.177.0",)
    assert resolved.codex_trusted_tenants == ("mine",)
    assert resolved.execution_runtime_host_id.startswith("local-")
    assert resolved.execution_resource_memory_bytes >= CODEX_CLI_MIN_MEMORY_BYTES
    assert asyncio.run(worker_probe.probe_codex(resolved)) == ("cli_verified", "0.177.0")
    for override in ({"environment": "production"}, {"embedded_worker": False}):
        isolated = settings.model_copy(update=override)
        assert asyncio.run(worker_probe.local_codex_defaults(isolated)) is isolated
    denied = settings.model_copy(update={"codex_trusted_tenants": (), "codex_allowed_versions": ()})
    resolved = asyncio.run(worker_probe.local_codex_defaults(denied))
    assert resolved.codex_trusted_tenants == resolved.codex_allowed_versions == ()


def test_runtime_probe_requires_guarded_workdir(monkeypatch):
    async def verified(settings):
        return "cli_verified", "0.177.0"

    monkeypatch.setattr(worker_probe, "probe_codex", verified)
    for supported, status in [(False, "unsupported_workdir"), (True, "cli_verified")]:
        monkeypatch.setattr(worker_probe, "private_workdir_supported", lambda ok=supported: ok)
        assert asyncio.run(worker_probe.probe_runtime(Settings(_env_file=None))) == (
            status,
            "0.177.0",
        )
