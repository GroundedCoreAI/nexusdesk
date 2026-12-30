import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from starlette.requests import Request
from test_platform_postgres import platform as _platform

from agent_platform.applications.customer_service.menu_registry import menu_registry
from agent_platform.business_capabilities.memory.extraction import build_extraction_prompt
from agent_platform.business_capabilities.memory.service import (
    render_event_injection,
    render_flag_injection,
    render_memory_injection,
)
from agent_platform.business_capabilities.memory.summary import build_prompt, render_injection
from agent_platform.business_capabilities.memory.translations import prompt_language
from agent_platform.core_platform.platform_services.integrations.channels.registry import (
    provider_catalog,
)
from agent_platform.core_platform.platform_services.monitoring import routes
from agent_platform.core_platform.platform_services.monitoring.translations import messages
from agent_platform.core_platform.tool_gateway.openapi import preview

platform = _platform


@pytest.mark.asyncio
async def test_monitoring(monkeypatch):
    evidence = {"original": "数据库查询变慢"}
    item = {
        "title": "PostgreSQL 连接",
        "summary": "数据库查询变慢",
        "action": {"label": "查看系统状态", "route": "/status"},
        "evidence": evidence,
        "status": "warn",
    }
    data = {"groups": [{"title": "中间件与基础设施", "items": [item]}], "counts": {"P1": 1}}
    feed = {
        "items": [{"title": "PostgreSQL 连接", "impact": "历史自定义信息", "action_label": None}]
    }
    service = SimpleNamespace(
        checklist=AsyncMock(return_value=data), notifications=AsyncMock(return_value=feed)
    )
    monkeypatch.setattr(routes, "monitoring", lambda _: service)
    request = Request(
        {"type": "http", "headers": [(b"accept-language", b"en")], "query_string": b""}
    )
    user = SimpleNamespace(tenant="tenant")
    result = await routes.checklist(request, user)
    check = result["groups"][0]["items"][0]
    assert result["counts"] == {"P1": 1} and check["status"] == "warn"
    assert check["summary_key"] == "database_queries_are_slow"
    assert check["summary"] == "Database queries are slow"
    assert check["evidence"]["original"] == "数据库查询变慢"
    assert check["action"] == {"label": "View system status", "route": "/status"}
    alert = (await routes.list_notifications(request, user))["items"][0]
    assert alert["impact"] == "历史自定义信息" and alert["title"] == "PostgreSQL connection"
    assert messages.localize("知识任务队列存在积压", "en") == "Knowledge job queue has a backlog"
    assert messages.localize("内存使用率偏高", "zh-TW") == "記憶體使用率偏高"


def test_metadata():
    runtime = SimpleNamespace(ui_extensions=SimpleNamespace(list=list))
    original = menu_registry(runtime)
    localized = menu_registry(runtime, locale="en")
    assert (
        original[0].label_key == "企业总工作台" and localized[0].label_key == "Enterprise dashboard"
    )
    assert [(r.resource_id, r.permissions, r.enabled) for r in localized] == [
        (r.resource_id, r.permissions, r.enabled) for r in original
    ]
    defaults = provider_catalog()
    channels = provider_catalog("en")
    assert channels[0]["name"] == "Generic webhook" and provider_catalog() == defaults
    ding = next(p for p in channels if p["id"] == "dingtalk")
    assert ding["config_fields"][0]["options"][0] == {
        "value": "robot",
        "label": "Group bot webhook",
    }
    assert any(field["secret"] for field in ding["credential_fields"])
    doc = {"openapi": "3.0.0", "info": {"title": "导入工具集"}, "paths": {"/orders": {"put": {}}}}
    output = preview(json.dumps(doc), locale="en")
    assert output["name"] == "导入工具集"
    assert output["skipped"][0]["reason"] == "Only GET and POST are supported"


@pytest.mark.parametrize("locale", ["en", "zh-TW", "hi"])
def test_memory(locale):
    for render, key in [
        (render_memory_injection, "name"),
        (render_flag_injection, "blacklist"),
        (render_event_injection, "open_ticket:123"),
    ]:
        entries = [{"id": "original", "key": key, "content": "用户原文", "type": "profile"}]
        original, ids = render(entries)
        translated, actual = render(entries, locale=locale)
        assert ids == actual and "用户原文" in translated and translated != original
        if key == "blacklist":
            assert len(translated.splitlines()) == 3
            if locale == "en":
                assert "human agent for confirmation" in translated


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_http_locales(platform):
    client, _, _ = platform
    for locale, expected in [
        ("en", "Generic webhook"),
        ("zh-TW", "通用 Webhook"),
        ("zh-CN", "通用 Webhook"),
    ]:
        response = await client.get(
            "/api/v1/channels/providers", headers={"Accept-Language": locale}
        )
        assert response.status_code == 200, response.text
        assert response.json()[0]["name"] == expected
    response = await client.get("/api/v1/modules?locale=en", headers={"Accept-Language": "zh-CN"})
    assert response.status_code == 200, response.text
    assert response.json()[0]["name"] == "Channel integration"
    response = await client.post(
        "/api/v1/tool-workspace/import/preview?locale=en",
        json={"content": json.dumps({"openapi": "3.0.0", "paths": {"/x": {"delete": {}}}})},
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Imported tools"


@pytest.mark.parametrize("locale", ["en", "zh-TW", "zh-CN", "hi"])
def test_memory_prompt_contracts(locale):
    history = [{"role": "user", "content": "Hello there"}, {"role": "system", "content": "hidden"}]
    assert prompt_language("auto", history) == "en"
    assert prompt_language(locale, history) == locale
    prompt = build_prompt("Existing summary", history, 487, locale=locale)
    assert "487" in prompt[0]["content"] and "Existing summary" in prompt[1]["content"]
    extract = build_extraction_prompt(history, [{"type": "profile", "key": "phone"}], locale=locale)
    for token in [
        "custom_",
        "confidence",
        "profile",
        "preference",
        "add|update|noop",
        "phone",
        "0.9",
    ]:
        assert token in extract[0]["content"]
    assert "profile.phone" in extract[1]["content"]
    for chat in [prompt, extract]:
        assert "Hello there" in chat[1]["content"] and "hidden" not in chat[1]["content"]
    assert render_injection("A previous request").startswith("[Conversation summary]")


def test_builtin_translation_resources():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "src/agent_platform"
    for folder in (
        "applications/customer_service",
        "business_capabilities/memory",
        "core_platform/tool_gateway",
        "core_platform/platform_services/monitoring",
        "core_platform/platform_services/integrations/channels",
    ):
        catalog = json.loads((root / folder / "messages.json").read_text(encoding="utf8"))
        assert len({v["zh-CN"] for v in catalog.values()}) == len(catalog)
        for entry in catalog.values():
            assert all(entry[code].strip() for code in ("en", "zh-CN", "zh-TW"))
