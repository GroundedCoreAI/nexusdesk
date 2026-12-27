"""Phase 5 settings and fingerprint exclusions (02 FR-12, 04 P5-UT-18).

The lane used to be guarded by four rollout switches -- ``codex_cli_enabled``,
``codex_app_server_enabled``, ``codex_stage_a_verified`` and
``codex_session_persistence_enabled``. They are gone: a deployment's authority
to run Codex is now stated only by facts it has to declare (pinned versions,
trusted tenants, an absolute CLI path), so "not configured" and "denied" are the
same state and cannot drift apart. These tests lock the removal and the
fingerprint contract that protected queued Runs from rollout flips.
"""

from pathlib import Path

from agent_platform.applications.platform_runtime import runtime_composition
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    Settings,
)

_BASE = {
    "_env_file": None,
    "database_url": "postgresql+asyncpg://agent:agent@127.0.0.1/none",
}

_REMOVED_SWITCHES = (
    "codex_cli_enabled",
    "codex_app_server_enabled",
    "codex_stage_a_verified",
    "codex_session_persistence_enabled",
)


def _settings(**overrides) -> Settings:
    return Settings(**{**_BASE, **overrides})


def test_the_codex_rollout_switches_no_longer_exist() -> None:
    for name in _REMOVED_SWITCHES:
        assert name not in Settings.model_fields


def test_an_unconfigured_deployment_still_states_nothing() -> None:
    settings = _settings()

    assert settings.codex_allowed_versions == ()
    assert settings.codex_trusted_tenants == ()
    assert settings.codex_cli_executable_path == ""


def test_codex_settings_never_change_the_runtime_fingerprint() -> None:
    """A re-pin must not force queued Runs to ``configuration_changed``."""
    baseline = runtime_composition._runtime_fingerprint(_settings(), [])
    repinned = runtime_composition._runtime_fingerprint(
        _settings(
            codex_allowed_versions=("0.169.0",),
            codex_trusted_tenants=("tenant-a",),
            codex_cli_executable_path=str(Path.cwd() / "codex"),
            execution_resource_memory_bytes=2_147_483_648,
        ),
        [],
    )

    assert baseline == repinned
    excluded = runtime_composition._runtime_fingerprint_exclude_fields()
    codex_fields = {name for name in Settings.model_fields if name.startswith("codex_")}
    assert codex_fields
    assert codex_fields <= excluded
