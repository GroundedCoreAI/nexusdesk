"""Phase 3 localization and guardrail regression tests."""

import json
import runpy
from pathlib import Path

import pytest
from langchain_core.messages import HumanMessage, ToolMessage
from sqlalchemy import text
from test_platform_postgres import conversation
from test_platform_postgres import platform as _platform

from agent_platform.applications.seed_messages import seed_language, seeds
from agent_platform.business_capabilities.customer_service.tools import (
    CUSTOMER_SERVICE_TOOL_DEFINITIONS,
)
from agent_platform.business_capabilities.open_platform.enterprise_routes import callback_html
from agent_platform.business_capabilities.service_messages import localized_tool, service_text
from agent_platform.core_platform.platform_services.model_gateway.service import DemoModel
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

platform = _platform
gate = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/check_backend_i18n.py"))


def test_seed_variants():
    for code, expected in [
        ("en-US", "Ticket Lookup"),
        ("zh-HK", "工單查詢"),
        ("zh-CN", "工单查询"),
    ]:
        language = seed_language(Settings(_env_file=None, seed_locale=code))
        assert seeds.text("lookup", language) == expected
        assert "QS-14" in seeds.text("policy", language)
    assert len(seeds.variants("chat_model")) == 3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("phrase", "prefix"),
    [("查询演示", "[演示模式]"), ("查詢演示", "[演示模式]"), ("Run demo query", "[Demo mode]")],
)
async def test_demo_roundtrip(phrase, prefix):
    model = DemoModel(
        [{"function": {"name": "knowledge_search"}}, {"function": {"name": "demo_order_lookup"}}]
    )
    user = HumanMessage(content=phrase)
    result = await model.ainvoke([user])
    assert result.tool_calls[0]["name"] == "demo_order_lookup"
    assert result.tool_calls[0]["args"] == {"order_id": "DEMO-001"}
    final = await model.ainvoke([user, ToolMessage(content="原始数据", tool_call_id="demo_query")])
    assert final.content.startswith(prefix) and final.content.endswith("原始数据")
    assert not (await DemoModel().ainvoke([user])).tool_calls


def test_operator_and_customer_boundaries():
    result = callback_html({"value": "</script>"}, "https://example.org", locale="en")
    assert b"Enterprise sign-in" in result.body and b"\\u003c/script" in result.body
    assert "nonce-" in result.headers["content-security-policy"]
    tool = CUSTOMER_SERVICE_TOOL_DEFINITIONS["propose_ticket"]
    translated = localized_tool(tool, {"input": "hello"})
    assert translated.description != tool.description
    assert translated.model_dump(exclude={"description"}) == tool.model_dump(
        exclude={"description"}
    )
    assert (
        service_text.text("summary", "en").format(summary="A", recent="B").splitlines()[-1] == "B"
    )


def test_source_gate(tmp_path):
    path = tmp_path / "sample.py"
    path.write_text('"""中文文档"""\n# 注释\nname = "别名"\n', encoding="utf8")
    allowed = {"sample.py": {"reason": "legacy alias", "literals": ["别名"]}}
    assert gate["check_sources"](tmp_path, allowed) == []
    path.write_text('客户 = "别名"\nmore = "别名"\n', encoding="utf8")
    errors = gate["check_sources"](tmp_path, allowed)
    assert len(errors) == 2 and any("identifier" in error for error in errors)


def test_resource_gate(tmp_path):
    path = tmp_path / "messages.json"
    for data in [
        '{"x":1,"x":2}',
        json.dumps({"item": {"en": "name"}}),
        json.dumps({"item": {"en": "{name}", "zh-CN": "{id}", "zh-TW": "{name}"}}),
    ]:
        path.write_text(data, encoding="utf8")
        with pytest.raises(ValueError):
            gate["check_catalog"](path)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_english_handoff(platform):
    client, services, _ = platform
    conv = await conversation(client)
    url = f"/api/v1/conversations/{conv['id']}"
    await client.post(url + "/messages", json={"content": "Hello there"})
    result = await client.post(
        url + "/handoffs", json={"reason": "manual"}, headers={"Accept-Language": "zh-CN"}
    )
    assert result.status_code in (200, 201), result.text
    path = f"/api/v1/handoffs/{result.json()['id']}/transition"
    for payload in [{"operation": "claim", "assignee": "support"}, {"operation": "resume"}]:
        result = await client.post(path, json=payload)
        assert result.status_code == 200, result.text
    async with services.groups.runtime.engine.connect() as conn:
        rows = (
            (
                await conn.execute(
                    text(
                        "SELECT content FROM conversation_messages WHERE conversation_id=:cid AND role='system' ORDER BY seq"
                    ),
                    {"cid": conv["id"]},
                )
            )
            .scalars()
            .all()
        )
    assert service_text.text("paused", "en") in rows and service_text.text("resumed", "en") in rows


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_seed_identity_is_not_display_name(platform):
    from agent_platform.applications.resource_loader.importer import (
        ACTOR_PREFIX,
        ensure_demo_profiles,
    )
    from agent_platform.core_platform.platform_services.model_gateway.contracts import Connection

    _, services, settings = platform
    catalog = services.groups.runtime.gateway.catalog
    actor = f"{ACTOR_PREFIX}:bootstrap"
    tenant = settings.tenant_id
    refs = await ensure_demo_profiles(catalog, tenant, actor, locale="en")
    assert refs == await ensure_demo_profiles(catalog, tenant, actor, locale="zh-TW")
    names = [r["name"] for r in await catalog.list(tenant, "profiles")]
    assert names.count(seeds.text("chat_profile", "en")) == 1
    other = tenant + "-conflict"
    await catalog.save(
        other,
        "operator",
        "connections",
        Connection(name=seeds.text("connection", "zh-CN"), protocol="demo", base_url=""),
    )
    with pytest.raises(RuntimeError, match="Reserved demo name"):
        await ensure_demo_profiles(catalog, other, actor, locale="en")
    assert await catalog.list(other, "models") == []


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_english_ticket_event_after_confirmation(platform):
    from uuid import UUID

    from test_memory_events_postgres import items_by_key, make_customer, run_event_tasks
    from test_platform_postgres import create_agent, execute_next

    from agent_platform.business_capabilities.customer_service.service import TicketProposal

    client, services, settings = platform
    engine = services.groups.runtime.engine
    tenant = settings.tenant_id
    customer = await make_customer(engine, tenant)
    agent, _ = await create_agent(client, ["propose_ticket"])
    conv = await conversation(client, agent["id"])
    cid = UUID(conv["id"])
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE runtime_conversations SET customer_id=:customer WHERE id=:cid AND tenant_id=:tenant"
            ),
            {"customer": str(customer), "cid": cid, "tenant": tenant},
        )
    await client.post(
        f"/api/v1/conversations/{cid}/messages", json={"content": "My computer needs repair"}
    )
    final = await execute_next(services, settings)
    assert final["status"] == "completed"
    proposal = await services.groups.business.customer.propose(
        tenant, cid, final["id"], TicketProposal(title="Repair", description="Original description")
    )
    assert proposal["message"] == service_text.text("draft", "en")
    assert (await client.get("/api/v1/tickets")).json() == []
    response = await client.post(
        f"/api/v1/actions/{proposal['action_id']}/decision", json={"approve": True}
    )
    assert response.status_code == 200, response.text
    number = response.json()["ticket_no"]
    assert await run_event_tasks(
        engine, services, settings.model_copy(update={"seed_locale": "en"})
    ) == ["done"]
    items = await items_by_key(engine, tenant, customer)
    assert (
        items[f"ticket:{number}:created"]["content"]
        == f"Ticket {number} created: Original description"
    )
    assert items[f"open_ticket:{number}"]["content"] == "Original description"
