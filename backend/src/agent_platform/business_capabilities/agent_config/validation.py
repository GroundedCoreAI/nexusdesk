"""Config parsing and publish-time validation for the agent service.

Everything here answers one question — "may this config be saved or published?"
— and touches no agent row. It is a mixin because the service already holds the
adapter registry and the model catalog the checks need; splitting the state as
well would force every caller to assemble those dependencies twice.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from uuid import UUID

from pydantic import ValidationError

from agent_platform.core_platform.agent_execution.contracts.capabilities import EngineCapabilities
from agent_platform.core_platform.agent_execution.contracts.config import ReactConfig
from agent_platform.core_platform.agent_execution.contracts.errors import (
    ConfigurationError,
    ExecutionErrorCode,
)
from agent_platform.core_platform.agent_execution.registry import (
    AdapterDescriptor,
    AdapterRegistry,
    EngineDescriptor,
    EngineRegistry,
    ProtocolDescriptor,
    ProtocolRegistry,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

from .config_models import MODEL_PROFILE_ENGINES, AgentConfig


def metadata_only_factory() -> None:
    raise AssertionError("metadata-only AgentService registry must not resolve adapters")


def standalone_execution_registry() -> AdapterRegistry:
    """Provide strict React validation for isolated service tests and scripts.

    The React ``AdapterDescriptor`` below mirrors the production metadata in
    ``applications/platform_runtime/runtime_composition._build_execution_orchestrator``;
    ``test_react_descriptor_metadata_matches_between_standalone_and_production_registries``
    locks the two to stay field-identical.
    """

    engines = EngineRegistry()
    engines.register(EngineDescriptor(engine_id="react"))
    protocols = ProtocolRegistry()
    protocols.register(ProtocolDescriptor(protocol_id="native"))
    registry = AdapterRegistry(engines, protocols)
    registry.register(
        AdapterDescriptor(
            engine_id="react",
            protocol_id="native",
            adapter_version="v1",
            config_schema=ReactConfig,
            declared=EngineCapabilities(
                streaming=True,
                cancellation=True,
                tool_calling=True,
                native_events=True,
            ),
            probe_id="react-probe",
            policy_provider_id="react-policy",
            instruction_provider_id="react-native",
        ),
        metadata_only_factory,
    )
    return registry


class ValidationMixin:
    """Requires ``adapter_registry`` and ``model_catalog`` on the host service."""

    adapter_registry: AdapterRegistry
    model_catalog: object

    @staticmethod
    def parse_config(value: Mapping[str, object]) -> AgentConfig:
        try:
            return AgentConfig.model_validate(value)
        except ValidationError:
            raise DomainError("execution_configuration_invalid", 409) from None

    def validate_execution(self, config: AgentConfig) -> None:
        try:
            self.adapter_registry.validate_config(config.execution_config())
        except ValidationError:
            raise DomainError("execution_configuration_invalid", 409) from None
        except ConfigurationError as exc:
            if exc.error.code == ExecutionErrorCode.INVALID_REQUEST:
                raise DomainError("execution_configuration_invalid", 409) from None
            raise DomainError("execution_engine_unavailable", 409) from None

    async def validate_codex_credential(
        self, tenant, config, c, *, workspace_id: str | None = None
    ) -> None:
        """Issue #165 L1: refuse to publish a broken Codex credential chain.

        Historically a stale, revoked, rotated-out or wrong-scope ``credential_ref``
        published cleanly and only failed at run time, where the Broker denial
        degraded to the opaque ``execution_error``. Resolve the effective reference
        (Gateway connection in the Q3 lane, the published Codex block in the
        legacy lane), then require an existing, active, codex-scoped record with
        at least one allowed workspace, and the Agent's own workspace when it is
        known. Only lifecycle metadata is selected — never ``encrypted_secret``.
        The stored reference is canonicalized from
        the DB row so a client cannot persist a look-alike value.
        """
        if config.engine.engine_id != "codex" or config.codex is None:
            return
        reference: object | None = config.codex.credential_ref
        if config.codex.model_profile_id is not None and self.model_catalog is not None:
            try:
                snapshot = await self.model_catalog.resolve(
                    tenant, config.codex.model_profile_id, config.codex.model_profile_version, c
                )
                routes = snapshot["routes"]
                connection = routes[0]["connection"] if routes else {}
                reference = connection.get("execution_credential_ref")
            except (DomainError, KeyError, TypeError, AttributeError, IndexError):
                raise DomainError("codex_credential_invalid", 409) from None
        if reference is None or not str(reference):
            raise DomainError("codex_credential_invalid", 409)
        try:
            ref_uuid = UUID(str(reference))
        except (ValueError, TypeError, AttributeError):
            raise DomainError("codex_credential_invalid", 409) from None
        row = await one(
            c,
            "SELECT credential_ref, status, allowed_engines, allowed_workspaces "
            "FROM execution_credentials WHERE credential_ref=:ref AND tenant_id=:t "
            "ORDER BY version DESC LIMIT 1",
            ref=ref_uuid,
            t=tenant,
        )
        if row is None:
            raise DomainError("codex_credential_invalid", 409)
        try:
            status = row["status"]
            engines = row["allowed_engines"]
            workspaces = row["allowed_workspaces"]
            if isinstance(engines, str):
                engines = json.loads(engines)
            if isinstance(workspaces, str):
                workspaces = json.loads(workspaces)
            engine_ids = [str(item) for item in engines]
            workspace_ids = list(workspaces)
            canonical_ref = str(UUID(str(row["credential_ref"])))
        except (KeyError, TypeError, ValueError, AttributeError):
            raise DomainError("codex_credential_invalid", 409) from None
        if status != "active" or "codex" not in engine_ids or not workspace_ids:
            raise DomainError("codex_credential_invalid", 409)
        if workspace_id and str(workspace_id) not in workspace_ids:
            raise DomainError("codex_credential_invalid", 409)
        # ``CodexConfig`` is frozen; replace the block through the mutable
        # business AgentConfig rather than bypassing pydantic immutability.
        config.codex = config.codex.model_copy(update={"credential_ref": canonical_ref})

    async def validate_model(self, tenant, config, c):
        # Q3: a Codex Agent may OPT IN to a ModelGateway chat profile. The pair
        # is optional so the legacy deployment-global lane stays publishable;
        # when bound, every route must be a tool-calling chat model (the Codex CLI
        # drives its turn with tools). React's MODEL_PROFILE_ENGINES requirement
        # below is deliberately unchanged.
        # Standalone/metadata-only services have no catalog. Skip the optional
        # Q3 profile branch instead of dereferencing None; the legacy lane below
        # still returns without requiring a profile.
        if (
            config.engine.engine_id == "codex"
            and config.codex is not None
            and config.codex.model_profile_id is not None
            and self.model_catalog is not None
        ):
            try:
                snapshot = await self.model_catalog.resolve(
                    tenant, config.codex.model_profile_id, config.codex.model_profile_version, c
                )
                routes = snapshot["routes"]
                valid = (
                    snapshot["spec"]["operation"] == "chat"
                    and bool(routes)
                    and all(route["model"]["tool_calling"] for route in routes)
                    # The pinned Codex CLI accepts only the Responses wire
                    # protocol; a connection still carrying ``chat`` (removed
                    # in Codex 0.169) would abort at run time.
                    and all(
                        (route.get("connection") or {}).get("codex_wire_api") in (None, "responses")
                        for route in routes
                    )
                )
            except (DomainError, KeyError, TypeError, AttributeError):
                # A missing/disabled profile version or a malformed snapshot is a
                # publish-time configuration error, not an internal exception.
                valid = False
            if not valid:
                raise DomainError("codex_model_profile_invalid", 409)
            return
        if config.engine.engine_id not in MODEL_PROFILE_ENGINES:
            # Nothing to resolve and nothing to compare: the engine's own
            # configuration selects the model, so no Gateway profile is part of
            # this Agent's contract. Any stray profile is already normalized
            # away, and inventing a requirement here would silently block
            # publish/rollback/snapshot for the whole engine.
            return
        if not config.model_profile_id:
            raise DomainError("agent_model_required", 409)
        if config.model_profile_id:
            snapshot = await self.model_catalog.resolve(
                tenant, config.model_profile_id, config.model_profile_version, c
            )
            if snapshot["spec"]["operation"] != "chat" or (
                (config.tool_names or config.resource_mode == "global")
                and any(not r["model"]["tool_calling"] for r in snapshot["routes"])
            ):
                raise DomainError("agent_model_capability_mismatch")


__all__ = [
    "ValidationMixin",
    "metadata_only_factory",
    "standalone_execution_registry",
]
