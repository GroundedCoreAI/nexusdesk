"""Phase 4 deployment configuration checks (08 T14, P4-IT-29 static half).

Static YAML/env assertions only; the Linux production runtime half of
P4-IT-29 and the container restart drill (P4-IT-09) stay pending_env (08 R-3).
"""

import json
import posixpath
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]

FR10_KEYS = (
    "AGENT_EXECUTION_RUNTIME_HOST_ENABLED",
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


def test_quickstart_execution_defaults_are_on_and_rooted():
    """Quickstart runs the full execution lane because it ships the CLI.

    The Host switch and the Host id are pinned as a pair: Settings rejects an
    empty id while the switch is on, so the two can never half-enable the
    subsystem (08 R-7).
    """
    quick = _quick()
    env = quick["services"]["app"]["environment"]
    assert env["AGENT_EXECUTION_RUNTIME_HOST_ENABLED"] == (
        "${AGENT_EXECUTION_RUNTIME_HOST_ENABLED:-true}"
    )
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


def test_quickstart_and_production_both_opt_into_the_codex_lane():
    """Both deployment templates stage the lane; the entry points still differ.

    Quickstart is a single container that owns the Host, so every switch is a
    parameterized default. Production splits the API from the execution root, so
    the Host switch cannot live in the shared env_file at all (see the separate
    split-topology test): the two templates therefore agree on the Codex gate
    and disagree on where the Host switch is declared.
    """
    env = _quick()["services"]["app"]["environment"]
    assert env["AGENT_EXECUTION_PHASE3_ENABLED"] == (
        "${AGENT_EXECUTION_PHASE3_ENABLED:-true}"
    )
    assert env["AGENT_EXECUTION_ORCHESTRATOR_ENABLED"] == (
        "${AGENT_EXECUTION_ORCHESTRATOR_ENABLED:-true}"
    )
    assert env["AGENT_CODEX_CLI_ENABLED"] == "${AGENT_CODEX_CLI_ENABLED:-true}"
    assert env["AGENT_CODEX_STAGE_A_VERIFIED"] == (
        "${AGENT_CODEX_STAGE_A_VERIFIED:-true}"
    )
    assert env["AGENT_CODEX_ALLOWED_VERSIONS"] == (
        '${AGENT_CODEX_ALLOWED_VERSIONS:-["0.177.0"]}'
    )
    assert env["AGENT_CODEX_TRUSTED_TENANTS"] == (
        '${AGENT_CODEX_TRUSTED_TENANTS:-["local"]}'
    )
    # The 1 GiB floor is enforced by Settings for a fully staged lane (D-3).
    assert env["AGENT_EXECUTION_RESOURCE_MEMORY_BYTES"] == (
        "${AGENT_EXECUTION_RESOURCE_MEMORY_BYTES:-1073741824}"
    )
    # Provider metadata stays parameterized: only variable NAMES appear here,
    # and the model points at a provider the operator supplies a key for.
    assert env["AGENT_CODEX_MODEL"] == "${AGENT_CODEX_MODEL:-deepseek-flash}"
    assert env["AGENT_CODEX_MODEL_PROVIDER"] == "${AGENT_CODEX_MODEL_PROVIDER:-deepseek}"
    assert env["AGENT_CODEX_MODEL_BASE_URL"] == (
        "${AGENT_CODEX_MODEL_BASE_URL:-https://api.deepseek.com/v1}"
    )
    assert env["AGENT_CODEX_CREDENTIAL_ENV_KEY"] == (
        "${AGENT_CODEX_CREDENTIAL_ENV_KEY:-OPENAI_API_KEY}"
    )
    assert "AGENT_CODEX_APP_SERVER_ENABLED" not in env

    prod = _production_env()
    assert prod["AGENT_CODEX_CLI_ENABLED"] == "true"
    assert prod["AGENT_CODEX_STAGE_A_VERIFIED"] == "true"
    # Stage B has no implementation in this phase, so the template must not
    # stage it even though the switch parses.
    assert prod["AGENT_CODEX_APP_SERVER_ENABLED"] == "false"
    assert prod["AGENT_CODEX_SESSION_PERSISTENCE_ENABLED"] == "false"
    assert prod["AGENT_EXECUTION_ORCHESTRATOR_ENABLED"] == "true"
    assert prod["AGENT_EXECUTION_PHASE3_ENABLED"] == "true"
    assert int(prod["AGENT_EXECUTION_RESOURCE_MEMORY_BYTES"]) >= 1073741824


def test_deployment_codex_gate_values_are_internally_consistent():
    """A staged lane that disagrees with itself fails only at Run time.

    Three values have to agree by construction, and none of them is derived at
    runtime: the pinned allowlist with the version the image was built with, the
    trusted tenant with the tenant the seeded admin belongs to, and the child
    PATH with the directory holding the registered executable.
    """
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    built = re.search(r"^ARG CODEX_CLI_VERSION=(\S+)$", dockerfile, re.MULTILINE)
    assert built is not None
    env = _quick()["services"]["app"]["environment"]

    def default_of(value: str) -> str:
        return value.split(":-", 1)[1].removesuffix("}")

    prod = _production_env()
    assert json.loads(default_of(env["AGENT_CODEX_ALLOWED_VERSIONS"])) == [built.group(1)]
    assert json.loads(default_of(env["AGENT_CODEX_TRUSTED_TENANTS"])) == [env["AGENT_TENANT_ID"]]
    assert posixpath.dirname(default_of(env["AGENT_CODEX_CLI_EXECUTABLE_PATH"])) in (
        default_of(env["AGENT_CODEX_PATH_ENV"]).split(":")
    )

    # The production template must name the same image build and the same tenant
    # it seeds (AGENT_TENANT_ID). Either drifting leaves the lane staged but
    # permanently refused.
    assert json.loads(prod["AGENT_CODEX_ALLOWED_VERSIONS"]) == [built.group(1)]
    assert json.loads(prod["AGENT_CODEX_TRUSTED_TENANTS"]) == [prod["AGENT_TENANT_ID"]]


def test_quickstart_codex_mounts_are_narrow_and_read_only():
    volumes = _quick()["services"]["app"]["volumes"]
    assert "app_data:/data" in volumes
    # The override mounts must NOT land on the bundled CLI locations: an empty
    # default source would shadow the in-image /opt/nexusdesk/codex/bin and make
    # the bundled binary disappear.
    assert (
        "${NEXUSDESK_CODEX_BIN_DIR:-./codex-empty}:/opt/nexusdesk/codex/override/bin:ro"
        in volumes
    )
    assert (
        "${NEXUSDESK_CODEX_NODE_DIR:-./codex-empty}:/opt/nexusdesk/codex/override/node:ro"
        in volumes
    )
    codex_targets = [
        entry.removesuffix(":ro").rsplit(":", 1)[-1]
        for entry in volumes
        if ":/opt/nexusdesk/codex/" in entry
    ]
    assert codex_targets == [
        "/opt/nexusdesk/codex/override/bin",
        "/opt/nexusdesk/codex/override/node",
    ]
    assert all(":ro" in entry for entry in volumes if "/opt/nexusdesk/codex/" in entry)
    assert not any(
        forbidden in entry
        for entry in volumes
        for forbidden in ("/home/", ".codex", "auth.json", "/etc/ssh")
    )


def test_quickstart_codex_paths_match_the_bundled_cli_in_the_image():
    """Compose defaults and the image ENV must name the same bundled CLI.

    A compose ``environment:`` entry always beats the image ``ENV``, so the two
    copies of these paths drift silently: the image would carry the CLI while
    the deployment points the adapter at an empty path. Pin them together, and
    pin the build facts that make the path real.
    """
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    image_env = dict(re.findall(r"\b(AGENT_CODEX_[A-Z_]+)=(\S+)", dockerfile))
    env = _quick()["services"]["app"]["environment"]

    for key in ("AGENT_CODEX_CLI_EXECUTABLE_PATH", "AGENT_CODEX_PATH_ENV"):
        assert key in image_env, f"{key} must be declared in the image"
        assert env[key] == f"${{{key}:-{image_env[key]}}}"

    # The CLI must be copied from the build stage into the runtime image...
    assert "COPY --from=codex-cli" in dockerfile
    assert "/opt/nexusdesk/codex" in dockerfile
    # ...and the version must be pinned, never `latest`: npm publishes platform
    # builds as separate versions, and a missing one fails silently.
    assert re.search(r"^ARG CODEX_CLI_VERSION=\d+\.\d+\.\d+$", dockerfile, re.MULTILINE)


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
    # The execution root reads the deployment pair, never the shared env_file
    # switch: that base value stays false so the API and the other workers (which
    # must own no Host) can never assemble one, and Settings would reject them
    # for an empty host id if they inherited a true.
    assert env["AGENT_EXECUTION_RUNTIME_HOST_ENABLED"] == (
        "${NEXUSDESK_RUNTIME_HOST_ENABLED:-true}"
    )
    assert "execution_data" in prod["volumes"]


def test_production_host_switch_is_declared_only_where_the_root_lives():
    """The Host switch and the Host id must travel together or not at all.

    ``env_file`` reaches every backend role, so a true there would either
    assemble a second Host on the API or make Settings refuse the role outright
    for an empty host id. Both stay off the shared file and on the one service
    that owns the execution root.
    """
    prod = _prod()
    shared = prod["services"]["runtime-worker"]["environment"]
    assert shared["AGENT_EXECUTION_RUNTIME_HOST_ENABLED"].startswith("${NEXUSDESK_RUNTIME_HOST_ENABLED")
    for name in ("migrate", "api", "channel-worker", "knowledge-worker", "memory-worker"):
        environment = prod["services"][name].get("environment", {})
        assert "AGENT_EXECUTION_RUNTIME_HOST_ENABLED" not in environment, name
        assert "AGENT_EXECUTION_RUNTIME_HOST_ID" not in environment, name

    template = _production_env()
    # The shared base stays closed; the pair the worker service reads is on.
    assert template["AGENT_EXECUTION_RUNTIME_HOST_ENABLED"] == "false"
    assert template["NEXUSDESK_RUNTIME_HOST_ENABLED"] == "true"
    assert template["NEXUSDESK_RUNTIME_HOST_ID"]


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
    assert worker["depends_on"]["migrate"] == {
        "condition": "service_completed_successfully"
    }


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


def test_production_env_example_carries_the_fr10_block_with_no_secrets():
    text = (ROOT / "deploy/production/.env.example").read_text(encoding="utf-8")
    for key in FR10_KEYS:
        assert f"{key}=" in text, key
    assert "AGENT_EXECUTION_RUNTIME_HOST_ENABLED=false" in text
    # The host id must NOT be an env_file key (that would leak assembly to
    # every service); it is interpolated from NEXUSDESK_RUNTIME_HOST_ID.
    assert "AGENT_EXECUTION_RUNTIME_HOST_ID=" not in text
    assert "NEXUSDESK_RUNTIME_HOST_ID=production-runtime" in text
    phase4_lines = [
        line
        for line in text.splitlines()
        if line.startswith(FR10_KEYS) or line.startswith("NEXUSDESK_RUNTIME_HOST_ID=")
    ]
    assert all("REPLACE" not in line for line in phase4_lines)
    # The darwin enforcement note and the stop-timeout note are documented.
    assert "darwin" in text
    assert "stop_grace_period" in text


def test_backend_env_example_mirrors_the_fr10_defaults():
    text = (ROOT / "backend/.env.example").read_text(encoding="utf-8")
    for key in FR10_KEYS:
        assert key in text, key


@pytest.mark.parametrize("compose", ["deploy/quickstart/compose.yaml"])
def test_compose_files_stay_parseable_after_phase4(compose):
    data = yaml.safe_load((ROOT / compose).read_text(encoding="utf-8"))
    assert data is not None
