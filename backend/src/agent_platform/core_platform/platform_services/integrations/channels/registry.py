"""Built-in channel adapter registry and management metadata."""

from copy import deepcopy

from agent_platform.core_platform.platform_services.i18n import Locale
from agent_platform.core_platform.platform_services.integrations.channels.dingtalk import (
    DingTalkAdapter,
)
from agent_platform.core_platform.platform_services.integrations.channels.discord import (
    DiscordAdapter,
)
from agent_platform.core_platform.platform_services.integrations.channels.feishu import (
    FeishuAdapter,
)
from agent_platform.core_platform.platform_services.integrations.channels.slack import SlackAdapter
from agent_platform.core_platform.platform_services.integrations.channels.telegram import (
    TelegramAdapter,
)
from agent_platform.core_platform.platform_services.integrations.channels.translations import (
    messages,
)
from agent_platform.core_platform.platform_services.integrations.channels.wecom import WeComAdapter
from agent_platform.core_platform.platform_services.integrations.channels.wecom_kf import (
    WeComKfAdapter,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError

GENERIC_PROVIDER = {
    "id": "generic_webhook",
    "name": messages.text("generic_webhook"),
    "description": messages.text(
        "connect_trusted_servers_using_tokens_hmac_and_the_replies_endpoint"
    ),
    "native": False,
    "config_fields": [],
    "credential_fields": [],
}

_ADAPTERS = {
    adapter.provider: adapter
    for adapter in (
        WeComAdapter(),
        WeComKfAdapter(),
        FeishuAdapter(),
        DingTalkAdapter(),
        SlackAdapter(),
        TelegramAdapter(),
        DiscordAdapter(),
    )
}


def adapter_for(provider: str):
    try:
        return _ADAPTERS[provider]
    except KeyError:
        raise DomainError("channel_provider_unsupported", 422) from None


def chunk_size_for(provider: str) -> int | None:
    adapter = _ADAPTERS.get(provider)
    return adapter.max_message_chars if adapter else None


def bind_token_store(store) -> None:
    """Point every token-using adapter at a shared cross-process cache."""

    for adapter in _ADAPTERS.values():
        cache = getattr(adapter, "tokens", None)
        if cache is not None:
            cache.store = store


def provider_catalog(locale: Locale = "zh-CN") -> list[dict]:
    items = [deepcopy(GENERIC_PROVIDER)]
    for adapter in _ADAPTERS.values():
        items.append(
            {
                "id": adapter.provider,
                "name": adapter.name,
                "description": adapter.description,
                "native": True,
                "config_fields": adapter.config_fields(),
                "credential_fields": adapter.credential_fields(),
            }
        )
    for item in items:
        for key in ("name", "description"):
            item[key] = messages.localize(item[key], locale)
        for field in [*item["config_fields"], *item["credential_fields"]]:
            field["label"] = messages.localize(field["label"], locale)
            for option in field.get("options", []):
                option["label"] = messages.localize(option["label"], locale)
    return items
