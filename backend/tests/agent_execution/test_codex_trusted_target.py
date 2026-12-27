"""P4/G4: the Codex CLI trusted target stays fail-closed unless fully enabled."""

from pathlib import Path

import pytest

from agent_platform.applications.platform_runtime import runtime_composition
from agent_platform.core_platform.agent_execution.adapters.codex.cli_exec import (
    CODEX_CLI_EXECUTABLE_ID,
    CODEX_CLI_FIXED_ARGV,
    CODEX_CLI_RESUME_EXECUTABLE_ID,
    CODEX_CLI_RESUME_PREFIX,
    CODEX_CLI_START_ARGV,
    CODEX_CLI_START_EXECUTABLE_ID,
)
from agent_platform.core_platform.agent_execution.host.host_models import (
    ProcessSpec,
    ResourcePolicy,
)
from agent_platform.core_platform.agent_execution.host.process_runner import UntrustedTargetError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

CLI_PATH = str(Path.cwd() / "codex-test-bin")


def _enabled_settings(**overrides):
    values = {
        "execution_runtime_host_id": "runtime-01",
        "codex_allowed_versions": ("0.169.0",),
        "codex_trusted_tenants": ("local",),
        "codex_cli_executable_path": CLI_PATH,
        # D-3: a deployment that pins the CLI needs a Node-sized address-space
        # ceiling (>= 1 GiB); the generic 512 MiB default kills V8 with SIGTRAP.
        "execution_resource_memory_bytes": 2_147_483_648,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _spec(argv, executable_id=CODEX_CLI_EXECUTABLE_ID):
    return ProcessSpec(
        executable_id=executable_id,
        argv=argv,
        workdir_relative_path="run",
        resource_policy=ResourcePolicy(
            cpu_seconds=10,
            memory_bytes=1024,
            max_processes=8,
            workdir_total_bytes=4096,
            workdir_file_bytes=1024,
            wall_seconds=10,
            output_max_bytes_per_stream=1024,
        ),
    )


def test_default_registers_no_trusted_target():
    assert Settings(_env_file=None).codex_cli_executable_path == ""
    assert runtime_composition._codex_trusted_targets(Settings(_env_file=None)) == ()
    subsystem = runtime_composition._build_execution_runtime_subsystem(
        Settings(_env_file=None), object()
    )
    assert subsystem is None


def test_partial_gate_registers_no_trusted_target():
    for overrides in (
        {"codex_allowed_versions": ()},
        {"codex_trusted_tenants": ()},
        {"codex_cli_executable_path": ""},
        {"execution_runtime_host_id": ""},
    ):
        settings = _enabled_settings(**overrides)
        assert runtime_composition._codex_trusted_targets(settings) == ()


def test_unpinning_the_executable_registers_no_trusted_target():
    enabled = _enabled_settings()
    unpinned = _enabled_settings(codex_cli_executable_path="")
    subsystem = runtime_composition._build_execution_runtime_subsystem(enabled, object())
    assert subsystem is not None
    assert subsystem.host._runner._registry.executable_ids == frozenset(
        {
            CODEX_CLI_EXECUTABLE_ID,
            CODEX_CLI_START_EXECUTABLE_ID,
            CODEX_CLI_RESUME_EXECUTABLE_ID,
        }
    )
    unpinned_subsystem = runtime_composition._build_execution_runtime_subsystem(unpinned, object())
    assert unpinned_subsystem.host._runner._registry.executable_ids == frozenset()


def test_relative_executable_path_is_rejected_before_registration():
    with pytest.raises(ValueError, match="absolute"):
        _enabled_settings(codex_cli_executable_path="bin/codex")


def test_descriptor_pins_the_full_argv_and_rejects_extra_parameters():
    descriptor, start, resume = runtime_composition._codex_trusted_targets(_enabled_settings())
    assert descriptor.resolve(_spec(CODEX_CLI_FIXED_ARGV)) == (
        CLI_PATH,
        *CODEX_CLI_FIXED_ARGV,
    )
    with pytest.raises(UntrustedTargetError):
        descriptor.resolve(_spec((*CODEX_CLI_FIXED_ARGV, "--extra")))
    with pytest.raises(UntrustedTargetError):
        descriptor.resolve(_spec(("exec", "--json")))
    assert (
        start.resolve(_spec(CODEX_CLI_START_ARGV, start.executable_id))[1:] == CODEX_CLI_START_ARGV
    )

    session_id = "01927b9d-182e-4d76-9147-910b950ab4ca"
    argv = (*CODEX_CLI_RESUME_PREFIX, session_id, "-")
    assert resume.resolve(_spec(argv, resume.executable_id))[1:] == argv
    for tail in (("-",), ("--last", "-"), (session_id,), (session_id, "--extra", "-")):
        with pytest.raises(UntrustedTargetError):
            resume.resolve(_spec((*CODEX_CLI_RESUME_PREFIX, *tail), resume.executable_id))


def test_app_server_requires_explicit_validation_wiring_and_duplex_target():
    from agent_platform.core_platform.agent_execution.adapters.codex.app_server_adapter import (
        APP_SERVER_ARGV,
        APP_SERVER_ID,
    )

    settings = _enabled_settings(codex_allowed_versions=("0.177.0",))
    assert not runtime_composition._codex_adapters(settings, None)[1][0].enabled
    assert runtime_composition._codex_adapters(settings, None, app_server_validation=True)[1][
        0
    ].enabled
    targets = runtime_composition._codex_trusted_targets(settings, app_server_validation=True)
    target = next(t for t in targets if t.executable_id == APP_SERVER_ID)
    spec = _spec(APP_SERVER_ARGV, APP_SERVER_ID)
    with pytest.raises(UntrustedTargetError):
        target.resolve(spec)
    duplex = spec.model_copy(update={"duplex": True})
    assert target.resolve(duplex) == (CLI_PATH, *APP_SERVER_ARGV)
    with pytest.raises(UntrustedTargetError):
        target.resolve(duplex.model_copy(update={"stdin_payload": b"invalid"}))
    with pytest.raises(UntrustedTargetError):
        target.resolve(duplex.model_copy(update={"argv": (*APP_SERVER_ARGV, "--extra")}))
    assert not any(t.duplex for t in runtime_composition._codex_trusted_targets(settings))
