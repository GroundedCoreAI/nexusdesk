"""The connector catalog: grouping, blocking reasons and credential warnings.

The picker this endpoint feeds used to consume ``/tools`` directly and drop every
row that was not enabled, so a disabled connector made its capabilities vanish
without explanation. These tests pin the two properties that fix it: a connector
axis the console can render, and a reason attached to every row it must refuse.

They also pin why the two console pages now agree: the connector center reads
``tool-workspace/collections``, the picker reads ``agents/tool-catalog``, and both
must list the same connectors — including one that has no API yet.
"""

from typing import ClassVar

import pytest
from test_platform_postgres import platform as _platform

from agent_platform.core_platform.platform_services.secrets.vault import CredentialVault
from agent_platform.core_platform.tool_gateway.catalog import (
    BUILTIN_CONNECTOR,
    CONFIGURED_CONNECTOR,
    _collection_connector,
    _tool_row,
    platform_connectors,
)

platform = _platform
ROOT = "/api/v1"

TOOL_WORKSPACE = ROOT + "/tool-workspace"


def tool_row(**kw):
    """One row shaped like the catalog's joined query."""

    row = {
        "name": "order_lookup",
        "display_name": "查询订单",
        "enabled": True,
        "archived": False,
        "published_version": 3,
        "auth_mode": "inherit",
        "spec": {"description": "查询订单详情", "credential_id": "c1"},
        "collection_id": "11111111-1111-1111-1111-111111111111",
        "connector_name": "订单物流",
        "connector_description": "查询订单",
        "connector_enabled": True,
        "connector_archived": False,
        "connector_spec": {},
        "workspace_managed": False,
        "revision": 3,
        "published_revision": 3,
        "collection_fingerprint": None,
    }
    row.update(kw)
    return row


def group_row(**kw):
    """One row shaped like ``tool_collections``."""

    row = {
        "collection_id": "11111111-1111-1111-1111-111111111111",
        "name": "订单物流",
        "description": "查询订单",
        "enabled": True,
        "archived": False,
        "spec": {"url": "http://localhost/v1", "credential_id": "c9"},
        "revision": 1,
    }
    row.update(kw)
    return row


def test_blocked_reason_precedence():
    assert _tool_row(tool_row(), {"c1"})["blocked_reason"] is None
    # A disabled tool explains itself before its connector does.
    assert _tool_row(tool_row(enabled=False), {"c1"})["blocked_reason"] == "tool_disabled"
    assert _tool_row(tool_row(connector_archived=True), {"c1"})["blocked_reason"] == (
        "connector_archived"
    )
    assert _tool_row(tool_row(connector_enabled=False), {"c1"})["blocked_reason"] == (
        "connector_disabled"
    )
    # Without a published version there is nothing to freeze into a version.
    assert _tool_row(tool_row(published_version=None), {"c1"})["blocked_reason"] == (
        "not_published"
    )


def test_blocked_rows_stay_in_the_catalog():
    entry = _tool_row(tool_row(connector_enabled=False), {"c1"})
    assert entry["enabled"] is False
    # The console still needs the name and description to explain the gap.
    assert entry["display_name"] == "查询订单"
    assert entry["description"] == "查询订单详情"


def test_credential_warning_follows_tool_and_collection_credentials():
    assert _tool_row(tool_row(), {"c1"})["warnings"] == []
    assert _tool_row(tool_row(), set())["warnings"] == ["credential_missing"]
    # A collection-level credential covers every API that inherits it.
    inherited = tool_row(
        spec={"description": "", "credential_id": None}, connector_spec={"credential_id": "c9"}
    )
    assert _tool_row(inherited, {"c9"})["warnings"] == []
    # ``auth_mode=none`` needs nothing, so an empty vault is not a warning.
    assert _tool_row(tool_row(auth_mode="none"), set())["warnings"] == []


def test_collection_connector_counts_only_bindable_tools():
    rows = [
        tool_row(),
        tool_row(name="order_cancel", display_name="取消订单", enabled=False),
    ]
    connector = _collection_connector(group_row(), rows, {"c1", "c9"})
    assert connector["tool_count"] == 2
    assert connector["available_count"] == 1
    assert connector["credential_bound"] is True
    assert connector["status"] == "published"
    disabled = _collection_connector(group_row(enabled=False), [tool_row()], {"c1"})
    assert disabled["status"] == "disabled"
    archived = _collection_connector(group_row(archived=True), [tool_row()], {"c1"})
    assert archived["status"] == "archived"


def test_collection_without_apis_still_exists():
    # The picker used to start from registered_tools, so a connector created but
    # not filled in yet had no row to hang from and disappeared from the drawer —
    # while the connector center still listed it as 未发布.
    connector = _collection_connector(group_row(), [], set())
    assert connector["id"] == "11111111-1111-1111-1111-111111111111"
    assert connector["name"] == "订单物流"
    assert connector["tool_count"] == 0
    assert connector["status"] == "unpublished"


def test_platform_connectors_are_defined_once():
    class Spec:
        name = "demo_order_lookup"
        description = "查询订单"

    class Registry:
        file_specs: ClassVar[dict] = {"demo_order_lookup": Spec()}
        builtin_schemas: ClassVar[dict] = {}

    connectors = platform_connectors(Registry())
    assert [c["id"] for c in connectors] == [BUILTIN_CONNECTOR, CONFIGURED_CONNECTOR]
    assert [c["kind"] for c in connectors] == ["builtin", "configured"]
    assert connectors[0]["tool_count"] == 7
    assert connectors[1]["tools"][0]["description"] == "查询订单"


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_catalog_groups_connectors_and_keeps_disabled_rows(platform, tmp_path):
    client, services, _ = platform
    services.groups.tools.tools.vault = CredentialVault(tmp_path / "master.key")
    response = await client.post(
        TOOL_WORKSPACE + "/collections",
        json={
            "name": "订单物流",
            "description": "查询订单",
            "base_url": "http://localhost/v1",
            "auth_kind": "bearer",
            "header_secrets": {"Authorization": "Bearer fake-collection-key"},
        },
    )
    assert response.status_code == 201, response.text
    group = response.json()

    # Before any API is added the connector must already be listed by both pages.
    body = (await client.get(ROOT + "/agents/tool-catalog")).json()
    empty = next(c for c in body["connectors"] if c["id"] == group["id"])
    assert empty["tool_count"] == 0
    assert empty["status"] == "unpublished"
    listing = (await client.get(TOOL_WORKSPACE + "/collections")).json()
    assert sum(1 for row in listing["items"] if row["id"] == group["id"]) == 1
    # The center renders the platform connectors from the response instead of
    # rebuilding them in React, so both pages read one definition.
    assert listing["platform"][0]["id"] == BUILTIN_CONNECTOR
    assert all(row["kind"] in {"builtin", "configured"} for row in listing["platform"])

    response = await client.post(
        TOOL_WORKSPACE + f"/collections/{group['id']}/apis",
        json={
            "display_name": "查询订单",
            "relative_path": "/orders",
            "auth_mode": "inherit",
            "definition": {
                "name": "order_lookup",
                "description": "查询订单详情",
                "url": "http://localhost/v1/orders",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
        },
    )
    assert response.status_code == 201, response.text
    tool = response.json()

    response = await client.get(ROOT + "/agents/tool-catalog")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["limit"] == 30
    builtin = next(c for c in body["connectors"] if c["id"] == BUILTIN_CONNECTOR)
    assert builtin["kind"] == "builtin"
    assert builtin["tool_count"] == builtin["available_count"] > 0
    assert all(t["description"] for t in builtin["tools"]), "builtins must explain themselves"

    connector = next(c for c in body["connectors"] if c["id"] == group["id"])
    assert connector["name"] == "订单物流"
    assert connector["credential_bound"] is True
    assert [t["name"] for t in connector["tools"]] == ["order_lookup"]
    assert connector["tools"][0]["warnings"] == []

    # Disabling the tool must not remove it: the picker has to show why.
    response = await client.patch(
        TOOL_WORKSPACE + f"/collections/{group['id']}/apis/{tool['id']}",
        json={"enabled": False, "revision": tool["revision"]},
    )
    assert response.status_code == 200, response.text
    body = (await client.get(ROOT + "/agents/tool-catalog")).json()
    connector = next(c for c in body["connectors"] if c["id"] == group["id"])
    assert connector["available_count"] == 0
    assert connector["tools"][0]["blocked_reason"] == "tool_disabled"
