"""Why the Codex CLI lane is offered or not, layer by layer.

The console never decides this itself: it greys the engine out on whatever
``/agents/config-schema`` returns. The ordering of these four layers is the
contract, because each code names a different operator action and a later layer
must never be able to mask an earlier one -- a live worker cannot make an
unauthorized tenant look authorized.
"""

import pytest

from agent_platform.applications.platform_runtime.api.routes import (
    codex_unavailable_reason,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

_BASE = {
    "_env_file": None,
    "database_url": "postgresql+asyncpg://agent:agent@127.0.0.1/none",
    "execution_phase3_enabled": True,
    "execution_orchestrator_enabled": True,
    "codex_trusted_tenants": ("tenant-a",),
}


def _settings(**overrides) -> Settings:
    return Settings(**{**_BASE, **overrides})


@pytest.mark.parametrize(
    ("overrides", "adapter_registered", "worker_verified", "expected"),
    [
        # Everything agrees: the engine is offered, and only then does the
        # endpoint publish the allowlist to the form.
        ({}, True, True, None),
        # Phase 3 editing entries are off: nothing else is worth reporting.
        (
            {"execution_phase3_enabled": False},
            True,
            True,
            "execution_service_unavailable",
        ),
        # The orchestrator is the only process that could act on a Run.
        (
            {"execution_orchestrator_enabled": False},
            True,
            True,
            "execution_service_unavailable",
        ),
        # A verified worker on an untrusted tenant must not rescue the answer.
        ({"codex_trusted_tenants": ("tenant-b",)}, True, True, "tenant_not_allowed"),
        # The deployment gate said yes but this process cannot register it.
        ({}, False, True, "codex_adapter_unavailable"),
        # Registered, authorized, but no worker is currently able to run it.
        ({}, True, False, "no_verified_worker"),
    ],
)
def test_layers_are_reported_in_action_order(
    overrides: dict,
    adapter_registered: bool,
    worker_verified: bool,
    expected: str | None,
) -> None:
    reason = codex_unavailable_reason(
        _settings(**overrides),
        "tenant-a",
        adapter_registered=adapter_registered,
        worker_verified=worker_verified,
    )
    assert reason == expected


def test_a_heartbeat_cannot_stand_in_for_an_unregistered_adapter() -> None:
    """The last layer is additive, never a replacement for the static ones.

    This is the shape of the production bug the ordering prevents: the API has no
    Host, so every static layer used to say "no". Now that the last layer is an
    observation, an observation alone must still not be sufficient.
    """
    reason = codex_unavailable_reason(
        _settings(),
        "tenant-a",
        adapter_registered=False,
        worker_verified=True,
    )
    assert reason == "codex_adapter_unavailable"
