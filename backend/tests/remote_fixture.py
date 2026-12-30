"""Generate an isolated remote-deployment configuration without a real credential."""

import secrets

from agent_platform.applications.platform_runtime.sandbox_deployment import configured_client
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


def qualified(**kwargs):
    if kwargs.get("environment") == "production":
        kwargs.setdefault("api_token", secrets.token_hex(32))
    settings = Settings(
        **kwargs,
        opensandbox_codex_enabled=True,
        opensandbox_codex_gateways_enabled=True,
        opensandbox_app_server_enabled=True,
        opensandbox_endpoint="https://gateway.invalid",
        opensandbox_api_key=secrets.token_hex(32),
        opensandbox_model_ip="10.0.0.1",
        opensandbox_mcp_ip="10.0.0.2",
        opensandbox_codex_image="example.invalid/codex@sha256:" + "e" * 64,
    )
    return settings.model_copy(
        update={"opensandbox_codex_qualification": configured_client(settings).deployment}
    )
