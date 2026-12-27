"""``AGENT_MODEL_GATEWAY_ALLOWED_HOSTS`` is append-only.

A deployment declares only the extra hosts it adds; the built-in list covering
every bundled channel is always in effect. This pins the contract because the
previous replace semantics silently disabled nine of the ten seeded channels as
soon as any environment file set the variable to a short list.
"""

from __future__ import annotations

import pytest

from agent_platform.core_platform.platform_services.model_gateway.catalog import (
    Catalog,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import (
    BUILTIN_MODEL_GATEWAY_HOSTS,
    Settings,
)

# One host per migration-seeded channel: 0017_default_channels (7) plus
# 0018_global_channels (3). Kept here so a drifting built-in list fails in a
# plain unit test instead of only in the postgres migration suite.
SEEDED_CHANNEL_HOSTS = (
    "api.deepseek.com",
    "ark.cn-beijing.volces.com",
    "dashscope.aliyuncs.com",
    "api.moonshot.cn",
    "open.bigmodel.cn",
    "api.hunyuan.cloud.tencent.com",
    "api.xiaomimimo.com",
    "api.anthropic.com",
    "api.openai.com",
    "generativelanguage.googleapis.com",
)


def _settings(hosts: list[str] | None = None) -> Settings:
    """Build settings without reading the working directory's ``.env``."""

    if hosts is None:
        return Settings(_env_file=None)
    return Settings(_env_file=None, model_gateway_allowed_hosts=hosts)


def test_builtin_list_covers_every_seeded_channel() -> None:
    assert set(SEEDED_CHANNEL_HOSTS) <= set(BUILTIN_MODEL_GATEWAY_HOSTS)


def test_unset_variable_keeps_the_builtin_list() -> None:
    assert _settings().model_gateway_allowed_hosts == list(BUILTIN_MODEL_GATEWAY_HOSTS)


def test_field_default_is_the_builtin_list() -> None:
    default = Settings.model_fields["model_gateway_allowed_hosts"].default
    assert list(default) == list(BUILTIN_MODEL_GATEWAY_HOSTS)


def test_catalog_admits_a_seeded_channel_with_no_configuration() -> None:
    catalog = Catalog(None, _settings())
    for host in SEEDED_CHANNEL_HOSTS:
        catalog.validate_address(
            {"protocol": "openai_compatible", "base_url": f"https://{host}/v1"}
        )


def test_deployment_entries_are_appended_not_replacing() -> None:
    got = _settings(["api.example.com"]).model_gateway_allowed_hosts

    assert got[: len(BUILTIN_MODEL_GATEWAY_HOSTS)] == list(BUILTIN_MODEL_GATEWAY_HOSTS)
    assert got[-1] == "api.example.com"
    assert len(got) == len(BUILTIN_MODEL_GATEWAY_HOSTS) + 1


def test_explicit_empty_list_still_reaches_bundled_channels() -> None:
    assert _settings([]).model_gateway_allowed_hosts == list(BUILTIN_MODEL_GATEWAY_HOSTS)


def test_builtin_entry_is_not_duplicated_when_repeated() -> None:
    got = _settings(["api.openai.com"]).model_gateway_allowed_hosts

    assert got.count("api.openai.com") == 1
    assert len(got) == len(BUILTIN_MODEL_GATEWAY_HOSTS)


@pytest.mark.parametrize(
    "raw",
    ["  API.Example.COM  ", "api.example.com", "api.example.com ", "API.EXAMPLE.COM"],
)
def test_entries_are_normalized_and_deduplicated(raw: str) -> None:
    got = _settings([raw, raw]).model_gateway_allowed_hosts

    assert [h for h in got if h not in BUILTIN_MODEL_GATEWAY_HOSTS] == ["api.example.com"]


def test_wildcard_survives_the_merge() -> None:
    got = _settings(["*"]).model_gateway_allowed_hosts

    assert "*" in got
    assert set(BUILTIN_MODEL_GATEWAY_HOSTS) <= set(got)


def test_environment_variable_takes_the_append_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_MODEL_GATEWAY_ALLOWED_HOSTS", '["api.example.com"]')

    got = _settings().model_gateway_allowed_hosts

    assert "api.example.com" in got
    assert set(BUILTIN_MODEL_GATEWAY_HOSTS) <= set(got)
