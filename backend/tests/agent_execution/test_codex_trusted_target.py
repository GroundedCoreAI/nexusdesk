"""P4/G4: the Codex CLI trusted target stays fail-closed unless fully enabled."""

from agent_platform.applications.platform_runtime import runtime_composition
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


def _enabled_settings(**overrides):
    values = {
        "execution_runtime_host_id": "runtime-01",
        "codex_allowed_versions": ("0.169.0",),
        "codex_trusted_tenants": ("local",),
        "execution_resource_memory_bytes": 2_147_483_648,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_default_registers_no_trusted_target():
    assert runtime_composition._codex_trusted_targets(Settings(_env_file=None)) == ()
    subsystem = runtime_composition._build_execution_runtime_subsystem(
        Settings(_env_file=None), object()
    )
    assert subsystem is None


def test_partial_gate_registers_no_trusted_target():
    for overrides in (
        {"codex_allowed_versions": ()},
        {"codex_trusted_tenants": ()},
        {"execution_runtime_host_id": ""},
    ):
        settings = _enabled_settings(**overrides)
        assert runtime_composition._codex_trusted_targets(settings) == ()


def test_legacy_path_does_not_register_any_executable(monkeypatch):
    monkeypatch.setenv("AGENT_CODEX_CLI_EXECUTABLE_PATH", "/usr/bin/codex")
    subsystem = runtime_composition._build_execution_runtime_subsystem(
        _enabled_settings(), object()
    )
    assert not subsystem.host._runner._registry.executable_ids


def test_validation_cannot_register_a_local_target():
    assert not runtime_composition._codex_trusted_targets(
        _enabled_settings(), app_server_validation=True
    )
