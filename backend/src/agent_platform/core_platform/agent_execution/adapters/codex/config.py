"""Fail-closed admission rules for Codex adapters.

The publishable ``CodexConfig`` and ``CodexProtocol`` types live in ``contracts``
so the registry and snapshots validate the exact same strict model without a
contracts-to-adapters dependency. They are re-exported here for adapter callers.
Only an isolated validation composition can opt into App Server.
Production settings deliberately have no switch until Stage B acceptance.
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
    validation_tenants: tuple[str, ...] | None = None
    app_server_validation: bool = False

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
        if protocol is CodexProtocol.APP_SERVER:
            if not self.app_server_validation:
                return GATE_DENIED_PROTOCOL
            if self.validation_tenants is not None and tenant_id not in self.validation_tenants:
                return GATE_DENIED_TENANT
            if version != "0.177.0":
                return GATE_DENIED_VERSION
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
        return protocol is CodexProtocol.CLI_EXEC or (
            self.app_server_validation and "0.177.0" in self.allowed_versions
        )


__all__ = [
    "GATE_DENIED_PROTOCOL",
    "GATE_DENIED_TENANT",
    "GATE_DENIED_VERSION",
    "CodexConfig",
    "CodexProtocol",
    "CodexStageGate",
]
