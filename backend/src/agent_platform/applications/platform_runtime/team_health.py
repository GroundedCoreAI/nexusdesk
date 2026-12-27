"""Read-only team diagnostics and admission checks shared by HTTP and continuations."""

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.applications.platform_runtime.service_groups import BusinessCapabilityServices
from agent_platform.applications.platform_runtime.worker_probe import (
    validation_on_connection,
    verified_on_connection,
)
from agent_platform.core_platform.agent_execution.contracts.errors import ConfigurationError
from agent_platform.core_platform.agent_execution.registry import AdapterRegistry
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope


def codex_unavailable_reason(
    settings: Settings,
    tenant: str,
    *,
    adapter_registered: bool,
    worker_verified: bool,
) -> str | None:
    """Why the Codex CLI lane cannot be offered to ``tenant`` right now.

    Four layers, most static and cheapest first, so each code the console shows
    names a different operator action. The ordering is the contract, and it is
    why this is a pure function: a heartbeat must never be able to make an
    unregistered or untrusted deployment look available.

    ``no_verified_worker`` is the layer that exists only because the console and
    the publish path run in the API process, which owns no Runtime Host (08 R-7
    / AC-12). It does not re-read the deploy switches; it asks the worker probe
    rows, where a worker writes ``cli_verified`` only after running the CLI,
    checking the exec surface and matching its own version allowlist.
    """

    if tenant not in settings.codex_trusted_tenants:
        return "tenant_not_allowed"
    if not adapter_registered:
        return "codex_adapter_unavailable"
    if not worker_verified:
        return "no_verified_worker"
    return None


def _adapter_registered(
    registry: AdapterRegistry,
    engine_id: str,
    protocol_id: str,
    adapter_version: str,
) -> bool:
    """Whether the registry will answer for this exact triple right now."""

    try:
        registry.metadata(engine_id, protocol_id, adapter_version)
    except ConfigurationError:
        return False
    return True


async def diagnose(
    services: BusinessCapabilityServices, c: AsyncConnection, scope: BusinessScope, people: dict
) -> None:
    if not people:
        return
    agents = services.agents
    settings = services.submission.settings
    configs = {}
    if scope.tenant_id in settings.codex_trusted_tenants:
        configs = {
            row["id"]: row["config"]
            for row in await many(
                c,
                """SELECT a.id,v.config FROM agents a JOIN agent_versions v ON v.agent_id=a.id
            AND v.version=a.published_version WHERE a.id=ANY(CAST(:ids AS uuid[]))
            AND a.tenant_id=:tenant AND a.business_id=:business AND a.workspace_id=:workspace""",
                ids=list(people),
                tenant=scope.tenant_id,
                business=scope.business_id,
                workspace=scope.workspace_id,
            )
        }
    reasons: dict[str, str | None] = {}
    for aid, person in people.items():
        if not person["executor_eligible"]:
            continue
        try:
            if scope.tenant_id not in settings.codex_trusted_tenants:
                raise DomainError("tenant_not_allowed", 409)
            config = agents.parse_config(configs.get(aid) or {})
            if not config.codex:
                raise DomainError("codex_adapter_unavailable", 409)
            protocol = config.codex.protocol.value
            if protocol not in reasons:
                registered = _adapter_registered(agents.adapter_registry, "codex", protocol, "v1")
                verified = registered and (
                    await validation_on_connection(c, settings, scope.tenant_id)
                    if protocol == "app_server"
                    else await verified_on_connection(c, scope.tenant_id)
                )
                reasons[protocol] = codex_unavailable_reason(
                    settings,
                    scope.tenant_id,
                    adapter_registered=registered,
                    worker_verified=verified,
                )
            reason = reasons[protocol]
            if reason:
                raise DomainError(reason, 409)
            if config.codex.version not in settings.codex_allowed_versions or (
                protocol == "app_server" and config.codex.version != "0.177.0"
            ):
                raise DomainError("codex_version_unavailable", 409)
            agents.validate_execution(config)
            await agents.validate_codex_credential(
                scope.tenant_id, config, c, workspace_id=scope.workspace_id
            )
            await agents.validate_model(scope.tenant_id, config, c)
        except DomainError as exc:
            person.update(executor_eligible=False, executor_block_reason=exc.code)
