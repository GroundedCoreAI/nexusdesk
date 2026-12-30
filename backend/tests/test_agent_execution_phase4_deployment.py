"""Phase 4 deployment configuration checks (08 T14, P4-IT-29 static half).

Static YAML/env assertions only; the Linux production runtime half of
P4-IT-29 and the container restart drill (P4-IT-09) stay pending_env (08 R-3).
"""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]

FR10_KEYS = (
    "AGENT_EXECUTION_WORKDIR_ROOT",
    "AGENT_EXECUTION_SANDBOX_PROVIDER",
    "AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED",
    "AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS",
    "AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS",
    "AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS",
    "AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS",
    "AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES",
    "AGENT_EXECUTION_RESOURCE_CPU_SECONDS",
    "AGENT_EXECUTION_RESOURCE_MEMORY_BYTES",
    "AGENT_EXECUTION_RESOURCE_MAX_PROCESSES",
    "AGENT_EXECUTION_WORKDIR_MAX_BYTES",
    "AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES",
    "AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS",
    "AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS",
    "AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS",
    "AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS",
)


def _quick():
    return yaml.safe_load((ROOT / "deploy/quickstart/compose.yaml").read_text(encoding="utf-8"))


def _prod():
    return yaml.safe_load((ROOT / "deploy/production/compose.yaml").read_text(encoding="utf-8"))


def test_quickstart_execution_root_is_pinned():
    """Quickstart runs the full execution lane because it ships the CLI.

    There is no Host switch any more: the Host id is the only statement that
    this process owns the execution root, so the quickstart service carries an
    id and an absolute root, and nothing else can half-enable it (08 R-7).
    """
    quick = _quick()
    env = quick["services"]["app"]["environment"]
    assert "AGENT_EXECUTION_RUNTIME_HOST_ENABLED" not in env
    assert env["AGENT_EXECUTION_RUNTIME_HOST_ID"] == (
        "${AGENT_EXECUTION_RUNTIME_HOST_ID:-quickstart-runtime}"
    )
    assert env["AGENT_EXECUTION_WORKDIR_ROOT"] == "/data/execution"
    assert "app_data:/data" in quick["services"]["app"]["volumes"]
    assert quick["services"]["app"]["stop_grace_period"] == "45s"


def _production_env() -> dict[str, str]:
    """Uncommented ``KEY=value`` pairs from the production template.

    A commented example is documentation, not a setting, so it must never count
    as staged.
    """

    values: dict[str, str] = {}
    text = (ROOT / "deploy/production/.env.example").read_text(encoding="utf-8")
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        values[key] = value
    return values


def test_codex_is_remote_only():
    app = _quick()["services"]["app"]
    assert not any("codex" in mount for mount in app["volumes"])
    assert app["environment"]["AGENT_OPENSANDBOX_CODEX_ENABLED"].endswith(":-false}")
    assert "AGENT_CODEX_CLI_EXECUTABLE_PATH" not in app["environment"]
    assert "AGENT_CODEX_CLI_EXECUTABLE_PATH" not in _production_env()
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "@openai/codex" not in dockerfile and "/opt/nexusdesk/codex" not in dockerfile


def test_quickstart_codex_template_is_key_free():
    template = (ROOT / "deploy/quickstart/codex-config.toml.template").read_text()
    assert 'env_key = "__CODEX_ENV_KEY__"' in template
    assert 'wire_api = "responses"' in template
    assert "CANARY_VALUE" not in template


def test_quickstart_default_windows_fit_the_stop_grace():
    # 03 §4.3: default 5s+5s plus the 5s reconcile margin must fit the
    # existing 45s stop_grace_period, or the compose would have to raise it.
    from agent_platform.core_platform.platform_services.platform_settings.settings import (
        Settings,
    )

    settings = Settings(_env_file=None)
    quick = _quick()
    grace = int(quick["services"]["app"]["stop_grace_period"].removesuffix("s"))
    budget = (
        settings.execution_process_cancel_grace_seconds
        + settings.execution_process_kill_timeout_seconds
        + settings.execution_process_reconcile_interval_seconds
    )
    assert budget <= grace


def test_production_runtime_worker_declares_both_volumes_and_host_identity():
    prod = _prod()
    worker = prod["services"]["runtime-worker"]
    # YAML merge replaces whole keys (08 R-7): the anchor's credentials volume
    # must be redeclared next to the dedicated execution root.
    assert worker["volumes"] == [
        "credentials:/data/credentials",
        "execution_data:/data/execution",
    ]
    env = worker["environment"]
    # ...and the anchor environment likewise.
    for key in (
        "AGENT_ENVIRONMENT",
        "AGENT_QUICKSTART_MODE",
        "AGENT_EMBEDDED_WORKER",
        "AGENT_MODEL_CREDENTIAL_KEY_FILE",
    ):
        assert key in env
    assert env["AGENT_EXECUTION_RUNTIME_HOST_ID"] == (
        "${NEXUSDESK_RUNTIME_HOST_ID:-production-runtime}"
    )
    assert env["AGENT_EXECUTION_WORKDIR_ROOT"] == "/data/execution"
    # The host id is the whole statement: it lives on this service only, so the
    # API and the other workers (which must own no Host) cannot assemble one.
    assert "AGENT_EXECUTION_RUNTIME_HOST_ENABLED" not in env
    assert "execution_data" in prod["volumes"]


def test_production_host_id_is_declared_only_where_the_root_lives():
    """The Host id must exist on exactly one service, with no switch beside it.

    ``env_file`` reaches every backend role, so an id there would assemble a
    second Host on the API. The id stays on the one service that owns the
    execution root, interpolated from the template variable.
    """
    prod = _prod()
    shared = prod["services"]["runtime-worker"]["environment"]
    assert shared["AGENT_EXECUTION_RUNTIME_HOST_ID"].startswith("${NEXUSDESK_RUNTIME_HOST_ID")
    for name in ("migrate", "api", "channel-worker", "knowledge-worker", "memory-worker"):
        environment = prod["services"][name].get("environment", {})
        assert "AGENT_EXECUTION_RUNTIME_HOST_ID" not in environment, name

    template = _production_env()
    # The template names the id once and carries no Host switch at all.
    assert template["NEXUSDESK_RUNTIME_HOST_ID"]
    assert "AGENT_EXECUTION_RUNTIME_HOST_ID" not in template
    assert "NEXUSDESK_RUNTIME_HOST_ENABLED" not in template


def test_production_other_workers_have_no_execution_surface():
    # One Host per execution root (03 §4.4): the volume's absence on every
    # other backend service is itself the AC-12 topology check.
    prod = _prod()
    for name in ("migrate", "api", "channel-worker", "knowledge-worker", "memory-worker"):
        service = prod["services"][name]
        volumes = service.get("volumes", [])
        assert not any("execution_data" in str(item) for item in volumes), name
        assert "AGENT_EXECUTION_RUNTIME_HOST_ID" not in service.get("environment", {})
        assert "AGENT_EXECUTION_WORKDIR_ROOT" not in service.get("environment", {})


def test_production_prepares_the_execution_volume_before_the_host_starts():
    """The execution root is created by Docker, not by the platform code.

    ``ensure_execution_root()`` applies 0700 through ``mkdir``, which cannot run
    when a named volume already occupies the path, and a fresh volume is
    root:root 0755. Without this one-shot preparation every first Run on a new
    production deployment fails with workdir_owner_mismatch and then
    workdir_root_invalid, and uid 10001 cannot repair it from inside the
    worker.
    """
    prod = _prod()
    init = prod["services"]["execution-volume-init"]
    # The image runs as nexusdesk, and the anchor drops every capability:
    # chown as root under cap_drop: ALL fails with EPERM, so both overrides are
    # load-bearing rather than stylistic.
    assert init["user"] == "0:0"
    assert init["cap_drop"] == []
    assert {"CHOWN", "FOWNER", "DAC_OVERRIDE"} <= set(init["cap_add"])
    assert init["restart"] == "no"
    script = " ".join(init["command"])
    assert "chown -R" in script
    assert "chmod 0700 /data/execution" in script
    # It touches the execution root only, never the credentials volume.
    assert init["volumes"] == ["execution_data:/data/execution"]

    worker = prod["services"]["runtime-worker"]
    assert worker["depends_on"]["execution-volume-init"] == {
        "condition": "service_completed_successfully"
    }
    # The ordering is a precondition, not a convenience: the Host must not
    # assemble onto a root whose shape is still wrong.
    assert worker["depends_on"]["migrate"] == {"condition": "service_completed_successfully"}


def test_only_the_init_and_the_host_mount_the_execution_volume():
    # AC-12 stays a positive whitelist: adding a service that mounts the volume
    # would silently create a second surface that can read every Run directory.
    prod = _prod()
    holders = {
        name
        for name, service in prod["services"].items()
        if any("execution_data" in str(item) for item in service.get("volumes", []))
    }
    assert holders == {"execution-volume-init", "runtime-worker"}


def test_production_template_uses_compose_and_settings_defaults():
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    prod = _production_env()
    assert "AGENT_EXECUTION_RUNTIME_HOST_ENABLED" not in prod
    assert "AGENT_EXECUTION_RUNTIME_HOST_ID" not in prod
    assert prod["NEXUSDESK_RUNTIME_HOST_ID"] == "production-runtime"
    assert prod["AGENT_EXECUTION_CREDENTIAL_KEY_FILE"] == "/data/credentials/execution.key"
    assert "AGENT_TOOL_ALLOW_PRIVATE_NETWORKS" not in prod
    assert "AGENT_MILVUS_TOKEN" not in prod
    for key in FR10_KEYS:
        if key in prod:
            assert "REPLACE" not in prod[key]
        else:
            assert not Settings.model_fields[key.removeprefix("AGENT_").lower()].is_required()
    assert set(prod).intersection(FR10_KEYS) == {"AGENT_EXECUTION_RESOURCE_MEMORY_BYTES"}


def test_backend_env_does_not_duplicate_execution_defaults():
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    text = (ROOT / "backend/.env.example").read_text(encoding="utf-8")
    active = {line.strip().partition("=")[0] for line in text.splitlines() if "=" in line}
    for key in FR10_KEYS:
        assert key not in active
        assert not Settings.model_fields[key.removeprefix("AGENT_").lower()].is_required()


@pytest.mark.parametrize("compose", ["deploy/quickstart/compose.yaml"])
def test_compose_files_stay_parseable_after_phase4(compose):
    data = yaml.safe_load((ROOT / compose).read_text(encoding="utf-8"))
    assert data is not None
