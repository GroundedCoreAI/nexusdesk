"""Remote Codex admission is tied to an explicitly qualified deployment."""

from agent_platform.core_platform.platform_services.integrations.sandbox.codex_client import (
    CodexClient,
)

from .api.sandbox_gateway import Destinations


def listener_addresses(settings):
    return Destinations(model=settings.opensandbox_model_ip, mcp=settings.opensandbox_mcp_ip)


def destinations(settings):
    """Addresses visible from the workload. Relays must cover both services."""
    model = settings.opensandbox_model_relay_ip
    mcp = settings.opensandbox_mcp_relay_ip
    listeners = listener_addresses(settings)
    if not model and not mcp:
        return listeners
    return Destinations(model=model, mcp=mcp)


def configured_client(settings):
    try:
        return CodexClient(settings, destinations(settings).policy())
    except ValueError:
        return None


def deployment_matches(settings) -> bool:
    if not (
        settings.opensandbox_codex_enabled
        and settings.opensandbox_codex_gateways_enabled
        and "0.177.0" in settings.codex_allowed_versions
    ):
        return False
    try:
        _, _, digest = CodexClient.identity(settings, destinations(settings).policy())
    except ValueError:
        return False
    return digest == settings.opensandbox_codex_qualification


def qualified_client(settings):
    return configured_client(settings) if deployment_matches(settings) else None


async def verify_listeners(settings, client):
    import ssl

    import httpx

    target = listener_addresses(settings)
    async with httpx.AsyncClient(
        verify=ssl.create_default_context(), trust_env=False, follow_redirects=False, timeout=2
    ) as http:
        for ip in (target.model, target.mcp):
            response = await http.get(f"https://{ip}/ready")
            if (
                response.status_code != 204
                or response.headers.get("X-Sandbox-Deployment") != client.deployment
            ):
                raise ValueError("Gateway deployment mismatch")


def validation_tenants(settings) -> tuple[str, ...]:
    allowed = set(settings.codex_validation_tenants).intersection(settings.codex_trusted_tenants)
    if settings.environment != "development":
        allowed.intersection_update(
            tenant
            for tenant, business, workspace in settings.opensandbox_validation_scopes
            if tenant and business and workspace
        )
    return tuple(sorted(allowed))


def require_validation_scope(settings, binding) -> None:
    scopes = settings.opensandbox_validation_scopes
    if not scopes:
        return
    scope = binding.tenant_id, binding.business_id, binding.workspace_id
    if (
        not all(scope)
        or scope not in scopes
        or binding.tenant_id not in validation_tenants(settings)
    ):
        raise ValueError("Remote execution outside validation scope")
