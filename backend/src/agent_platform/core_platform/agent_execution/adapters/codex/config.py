"""Fail-closed admission rules for Codex adapters.

The publishable ``CodexConfig`` and ``CodexProtocol`` types live in ``contracts``
so the registry and snapshots validate the exact same strict model without a
contracts-to-adapters dependency. They are re-exported here for adapter callers.
This module deliberately keeps Stage B hard-disabled at the gate level.

There is no enable switch here on purpose. A deployment's authority to run Codex
is expressed only through facts it has to state -- which versions are pinned and
which tenants are trusted -- so "unconfigured" and "denied" are the same thing
and cannot drift apart the way a switch and an allowlist can.
"""

from pydantic import BaseModel, ConfigDict

from agent_platform.core_platform.agent_execution.contracts.config import (
    CodexConfig,
    CodexProtocol,
)

# Stable gate denials, consumed by the adapter to pick an existing
# ``ExecutionErrorCode``. They are not public error codes: the adapter maps them
# onto the frozen catalog so the Run vocabulary does not grow (Phase 5 C2).
GATE_DENIED_VERSION = "version_not_allowed"
GATE_DENIED_TENANT = "tenant_not_trusted"
GATE_DENIED_PROTOCOL = "protocol_disabled"


def _protocol(value: CodexProtocol | str) -> CodexProtocol:
    try:
        return value if isinstance(value, CodexProtocol) else CodexProtocol(value)
    except (TypeError, ValueError):
        raise ValueError("unknown Codex protocol") from None


class CodexStageGate(BaseModel):
    """Deployment gate shared by CLI and app-server protocols.

    ``permits`` answers one execution; ``deployment_enabled`` answers whether the
    registration may be constructed at all. Both default to refusal: an
    unconfigured deployment trusts no version and no tenant, so there is no code
    path that reads "empty allowlist" as "allow everything".
    """

    model_config = ConfigDict(frozen=True)

    allowed_versions: tuple[str, ...] = ()
    trusted_tenants: tuple[str, ...] = ()

    def denial(
        self,
        protocol: CodexProtocol | str,
        *,
        version: str,
        tenant_id: str,
    ) -> str | None:
        """Return the stable denial reason, or ``None`` when the run may start."""
        protocol = _protocol(protocol)
        if not version or version not in self.allowed_versions:
            return GATE_DENIED_VERSION
        if not tenant_id or tenant_id not in self.trusted_tenants:
            return GATE_DENIED_TENANT
        # Stage B has no implementation; the protocol is refused on its own
        # merits rather than behind an operator switch that could unlock it.
        if protocol is not CodexProtocol.CLI_EXEC:
            return GATE_DENIED_PROTOCOL
        return None

    def permits(self, protocol: CodexProtocol | str, *, version: str, tenant_id: str) -> bool:
        return self.denial(protocol, version=version, tenant_id=tenant_id) is None

    def deployment_enabled(self, protocol: CodexProtocol | str) -> bool:
        """Whether the registration for ``protocol`` may be marked enabled.

        Version and tenant allowlists must both be non-empty because a
        registration that can never permit an execution is not a deployment.
        """
        protocol = _protocol(protocol)
        if not self.allowed_versions or not self.trusted_tenants:
            return False
        return protocol is CodexProtocol.CLI_EXEC


__all__ = [
    "GATE_DENIED_PROTOCOL",
    "GATE_DENIED_TENANT",
    "GATE_DENIED_VERSION",
    "CodexConfig",
    "CodexProtocol",
    "CodexStageGate",
]
