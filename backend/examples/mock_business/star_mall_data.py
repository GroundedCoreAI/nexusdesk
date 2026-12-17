"""Synthetic fixtures for the Star Mall support case.

The JSON files live next to this module in ``star_mall/`` so the resource
package and the standalone mock service share one source of truth. Nothing
here represents a real customer, order or payment.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "star_mall"


def _load(name: str) -> list[dict[str, Any]]:
    return json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))


PRODUCT_LIST: list[dict[str, Any]] = _load("products")
CUSTOMER_LIST: list[dict[str, Any]] = _load("customers")
ORDER_LIST: list[dict[str, Any]] = _load("orders")
LOGISTICS_LIST: list[dict[str, Any]] = _load("logistics")
AFTER_SALES: list[dict[str, Any]] = _load("after_sales")

PRODUCTS: dict[str, dict[str, Any]] = {item["sku"]: item for item in PRODUCT_LIST}
CUSTOMERS: dict[str, dict[str, Any]] = {
    item["customer_id"]: item for item in CUSTOMER_LIST
}
ORDERS: dict[str, dict[str, Any]] = {item["order_no"]: item for item in ORDER_LIST}
LOGISTICS: dict[str, dict[str, Any]] = {
    item["order_no"]: item for item in LOGISTICS_LIST
}
