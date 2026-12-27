"""Contract tests for the Star Mall endpoints of the standalone mock service."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from examples.mock_business import app as fastapi_app

pytestmark = pytest.mark.asyncio


def _client() -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=fastapi_app)
    return httpx.AsyncClient(transport=transport, base_url="http://mock")


async def _post(client: httpx.AsyncClient, path: str, body: dict[str, Any]) -> httpx.Response:
    return await client.post(path, json=body)


async def test_star_product_returns_fixture_by_sku() -> None:
    async with _client() as client:
        found = await client.get("/star/product", params={"sku": "SKU002"})
        missing = await client.get("/star/product", params={"sku": "SKU999"})

    assert found.status_code == 200
    data = found.json()["data"]
    assert data["name"] == "星辰 Air Pro"
    assert data["price"] == 399
    assert data["category"] == "降噪耳机"
    assert missing.status_code == 404
    assert missing.json()["data"] is None


async def test_star_order_checks_customer_ownership_without_disclosure() -> None:
    async with _client() as client:
        owned = await client.get(
            "/star/order", params={"customer_id": "C001", "order_no": "SC20261217001"}
        )
        foreign = await client.get(
            "/star/order", params={"customer_id": "C002", "order_no": "SC20261217001"}
        )
        missing = await client.get(
            "/star/order", params={"customer_id": "C001", "order_no": "SC00000000000"}
        )

    assert owned.status_code == 200
    assert owned.json()["data"]["status"] == "已发货"
    assert owned.json()["data"]["sku"] == "SKU002"
    assert foreign.status_code == 403
    assert foreign.json() == {"code": 40301, "message": "无权访问该订单", "data": None}
    # A 403 body never echoes order fields for another customer.
    assert "已发货" not in foreign.text and "SKU002" not in foreign.text
    assert missing.status_code == 404


async def test_star_logistics_returns_tracking_and_denies_foreign_orders() -> None:
    async with _client() as client:
        owned = await client.get(
            "/star/logistics", params={"customer_id": "C001", "order_no": "SC20261217001"}
        )
        foreign = await client.get(
            "/star/logistics", params={"customer_id": "C002", "order_no": "SC20261217001"}
        )
        pending = await client.get(
            "/star/logistics", params={"customer_id": "C002", "order_no": "SC20261217002"}
        )

    assert owned.status_code == 200
    assert owned.json()["data"]["tracking"] == "SF88000001"
    assert owned.json()["data"]["status"] == "已发货"
    assert owned.json()["data"]["carrier"] == "顺丰速运"
    assert foreign.status_code == 403
    assert foreign.json()["data"] is None
    assert pending.status_code == 404
    assert "SF" not in pending.text


async def test_star_after_sale_requires_confirmation_and_ownership() -> None:
    async with _client() as client:
        await client.post("/_admin/reset")
        unconfirmed = await _post(
            client,
            "/star/refund",
            {
                "customer_id": "C001",
                "order_no": "SC20261217001",
                "reason": "不想要了",
                "confirmed": False,
            },
        )
        foreign = await _post(
            client,
            "/star/refund",
            {
                "customer_id": "C002",
                "order_no": "SC20261217001",
                "reason": "不想要了",
                "confirmed": True,
            },
        )
        missing = await _post(
            client,
            "/star/refund",
            {
                "customer_id": "C001",
                "order_no": "SC00000000000",
                "reason": "不想要了",
                "confirmed": True,
            },
        )

    assert unconfirmed.status_code == 400
    assert unconfirmed.json() == {
        "code": 40001,
        "message": "请先确认申请内容后再提交",
        "data": None,
    }
    assert foreign.status_code == 403
    assert missing.status_code == 404


async def test_star_after_sale_receipt_is_simulated_and_deduplicated() -> None:
    async with _client() as client:
        await client.post("/_admin/reset")
        body = {
            "customer_id": "C003",
            "order_no": "SC20261217003",
            "reason": "屏幕闪烁",
            "confirmed": True,
        }
        first = await _post(client, "/star/repair", body)
        second = await _post(client, "/star/repair", {**body, "reason": "改为花屏"})
        recorded = await _post(
            client,
            "/star/refund",
            {
                "customer_id": "C004",
                "order_no": "SC20261217004",
                "reason": "重复退款申请",
                "confirmed": True,
            },
        )

    assert first.status_code == 200
    receipt = first.json()["data"]
    assert receipt["status"] == "待审批"
    assert receipt["simulated"] is True
    assert receipt["requires_approval"] is True
    assert receipt["kind"] == "维修"
    assert receipt["case_id"].startswith("AS")
    assert "未执行" in receipt["message"] or "尚未执行" in receipt["message"]
    # Same order + kind returns the original receipt instead of opening another one.
    assert second.status_code == 200
    assert second.json()["data"]["case_id"] == receipt["case_id"]
    # Fixture after-sales records are reused instead of duplicated.
    assert recorded.status_code == 200
    assert recorded.json()["data"]["case_id"] == "AS003"
    assert recorded.json()["data"]["status"] == "待审核"
    assert recorded.json()["data"]["simulated"] is True


async def test_star_exchange_and_reset() -> None:
    async with _client() as client:
        await client.post("/_admin/reset")
        exchange = await _post(
            client,
            "/star/exchange",
            {
                "customer_id": "C001",
                "order_no": "SC20261217001",
                "reason": "尺寸不合适",
                "confirmed": True,
            },
        )
        reset = await client.post("/_admin/reset")
        health = await client.get("/health")

    assert exchange.status_code == 200
    assert exchange.json()["data"]["kind"] == "换货"
    assert exchange.json()["data"]["status"] == "待审批"
    assert exchange.json()["data"]["simulated"] is True
    assert reset.status_code == 200
    assert health.json()["status"] == "ok"


async def test_star_routes_advertise_fixed_gateway_operation_ids() -> None:
    async with _client() as client:
        schema = (await client.get("/openapi.json")).json()

    operations = {}
    for path, handlers in schema["paths"].items():
        if path.startswith("/star/"):
            for method, operation in handlers.items():
                operations[operation["operationId"]] = (method, path)
    assert operations == {
        "star_product": ("get", "/star/product"),
        "star_order": ("get", "/star/order"),
        "star_logistics": ("get", "/star/logistics"),
        "star_refund": ("post", "/star/refund"),
        "star_exchange": ("post", "/star/exchange"),
        "star_repair": ("post", "/star/repair"),
    }
    assert all("{" not in path for _, path in operations.values())
