"""The connector view of the tool gateway.

Two console pages answer questions about the same connectors: the connector
center lists them, the Agent capability picker binds them. They used to project
the tables independently — the center started from ``tool_collections`` and
re-synthesized its two platform rows in React, while the picker started from
``registered_tools`` and re-synthesized the same two rows in Python. A connector
with no APIs yet therefore existed on one page and vanished from the other, and
the platform ids were defined twice.

This module owns that projection once. ``connector_rows`` is the list both pages
render (platform rows first, then every collection, empty ones included);
``build_catalog`` adds the per-tool detail the picker needs. Labels stay out: a
connector carries a ``kind`` and a tool a ``blocked_reason``/``warnings`` code,
so the console owns the wording and a new locale never needs a backend change.
"""

from __future__ import annotations

import hashlib
import json

from agent_platform.core_platform.platform_services.persistence.store import many
from agent_platform.core_platform.tool_gateway.registry import BUILTINS

BUILTIN_CONNECTOR = "platform-builtin"
CONFIGURED_CONNECTOR = "server-config"
UNASSIGNED_CONNECTOR = "unassigned"

_CREDENTIALS = "SELECT id FROM tool_credentials WHERE tenant_id=:t"

_COLLECTIONS = """
    SELECT id AS collection_id, name, description, enabled, archived, spec, revision
    FROM tool_collections WHERE tenant_id=:t ORDER BY name
"""

_COLLECTION_TOOLS = """
    SELECT t.*, g.name AS connector_name, g.description AS connector_description,
           g.enabled AS connector_enabled, g.archived AS connector_archived,
           g.spec AS connector_spec
    FROM registered_tools t
    LEFT JOIN tool_collections g ON g.id = t.collection_id
    WHERE t.tenant_id = :t AND NOT t.archived
    ORDER BY COALESCE(g.name, ''), t.name
"""


def fingerprint(group, row):
    """Hash of the connection state a published version froze.

    Lives here because it is part of a connector's identity: the console shows
    "有未发布修改" when it no longer matches, and the picker reports the same
    state instead of pretending an edited connector is still published.
    """

    spec = group["spec"] or {}
    if not row["workspace_managed"] or not spec.get("url"):
        return None
    value = {"url": spec["url"], "headers": spec.get("headers", {})}
    if row["auth_mode"] == "inherit":
        value.update(
            {k: spec.get(k) for k in ("credential_id", "stored_headers", "headers_from_env")}
        )
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def publication(group, tools) -> str:
    """``published``/``changed``/``unpublished`` for one connector's APIs."""

    if not any(row["published_version"] for row in tools):
        return "unpublished"
    for row in tools:
        if (
            not row["published_version"]
            or row["revision"] != row["published_revision"]
            or fingerprint(group, row) != row["collection_fingerprint"]
        ):
            return "changed"
    return "published"


def _tool_row(row, credentials: set[str]) -> dict:
    """Project one registered tool and explain what would stop it being bound."""

    spec = row["spec"] or {}
    connector_spec = row["connector_spec"] or {}
    if not row["enabled"]:
        blocked = "tool_disabled"
    elif row["connector_archived"]:
        blocked = "connector_archived"
    elif row["connector_enabled"] is False:
        blocked = "connector_disabled"
    elif row["published_version"] is None:
        # Nothing to freeze into an agent version, so binding it could only fail
        # later, at publish time, with a message that names the tool but not why.
        blocked = "not_published"
    else:
        blocked = None
    warnings = []
    if row["auth_mode"] != "none":
        bound = str(spec.get("credential_id") or "") in credentials
        bound = bound or str(connector_spec.get("credential_id") or "") in credentials
        if not bound:
            warnings.append("credential_missing")
    return {
        "id": row["name"],
        "name": row["name"],
        "display_name": row["display_name"] or row["name"],
        "description": spec.get("description") or "",
        "version": row["published_version"],
        "enabled": blocked is None,
        "blocked_reason": blocked,
        "warnings": warnings,
    }


def _collection_connector(group: dict, rows: list[dict], credentials: set[str]) -> dict:
    tools = [_tool_row(row, credentials) for row in rows]
    return {
        "id": UNASSIGNED_CONNECTOR
        if group["collection_id"] is None
        else str(group["collection_id"]),
        "kind": "collection",
        "name": group["name"],
        "description": group["description"] or "",
        "protocol": "http",
        "status": "archived"
        if group["archived"]
        else "disabled"
        if group["enabled"] is False
        else publication(group, rows),
        "credential_bound": str((group["spec"] or {}).get("credential_id") or "") in credentials,
        "tool_count": len(tools),
        "available_count": sum(1 for tool in tools if tool["enabled"]),
        "tools": tools,
    }


def _schema_description(schema) -> str:
    """Read the description out of a model-facing function schema.

    A builtin contribution exposes the OpenAI function shape
    (``{"type": "function", "function": {...}}``), so a flat ``.get`` on the
    document returns nothing and the picker would list seven nameless rows.
    """

    if not schema:
        return ""
    return (schema.get("function") or {}).get("description") or schema.get("description") or ""


def _synthetic_connector(kind: str, connector_id: str, tools: list[dict], protocol: str) -> dict:
    return {
        "id": connector_id,
        "kind": kind,
        "name": None,
        "description": "",
        "protocol": protocol,
        # Platform-owned capabilities need no tenant credential: one is served by
        # a handler in this process, the other by the deployment's own file.
        "credential_bound": True,
        "status": "enabled",
        "tool_count": len(tools),
        "available_count": sum(1 for tool in tools if tool["enabled"]),
        "tools": tools,
    }


def platform_connectors(registry) -> list[dict]:
    """The two connectors the platform itself owns.

    They have no row in ``tool_collections``, so every page that lists connectors
    has to add them; doing it here makes the ids, kinds and capability lists one
    definition instead of one per caller.
    """

    schemas = getattr(registry, "builtin_schemas", None) or {}
    connectors = [
        _synthetic_connector(
            "builtin",
            BUILTIN_CONNECTOR,
            [
                {
                    "id": name,
                    "name": name,
                    "display_name": name,
                    "description": _schema_description(schemas.get(name)),
                    "version": None,
                    "enabled": True,
                    "blocked_reason": None,
                    "warnings": [],
                }
                for name in sorted(BUILTINS)
            ],
            "handler",
        )
    ]
    if registry.file_specs:
        connectors.append(
            _synthetic_connector(
                "configured",
                CONFIGURED_CONNECTOR,
                [
                    {
                        "id": spec.name,
                        "name": spec.name,
                        "display_name": spec.name,
                        "description": spec.description or "",
                        "version": None,
                        "enabled": True,
                        "blocked_reason": None,
                        "warnings": [],
                    }
                    for spec in sorted(registry.file_specs.values(), key=lambda s: s.name)
                ],
                "http",
            )
        )
    return connectors


async def connector_rows(registry, tenant) -> list[dict]:
    """Every connector of the tenant, in the order both pages render them."""

    async with registry.engine.connect() as c:
        credentials = {str(row["id"]) for row in await many(c, _CREDENTIALS, t=tenant)}
        groups = await many(c, _COLLECTIONS, t=tenant)
        rows = await many(c, _COLLECTION_TOOLS, t=tenant)

    grouped: dict[str, list[dict]] = {}
    for row in rows:
        key = str(row["collection_id"]) if row["collection_id"] else UNASSIGNED_CONNECTOR
        grouped.setdefault(key, []).append(row)

    connectors = platform_connectors(registry)
    for group in groups:
        connectors.append(
            _collection_connector(group, grouped.pop(str(group["collection_id"]), []), credentials)
        )
    # Tools that name no collection have no row to hang from, and tools whose
    # collection was removed from the list above still need somewhere to appear.
    for key, orphaned in grouped.items():
        head = orphaned[0]
        connectors.append(
            _collection_connector(
                {
                    "collection_id": None if key == UNASSIGNED_CONNECTOR else key,
                    "name": head["connector_name"],
                    "description": head["connector_description"],
                    "enabled": head["connector_enabled"],
                    "archived": head["connector_archived"],
                    "spec": head["connector_spec"],
                },
                orphaned,
                credentials,
            )
        )
    return connectors


async def build_catalog(registry, tenant, limit=30) -> dict:
    """Return every connector the tenant could bind, with reasons for the rest."""

    return {"limit": limit, "connectors": await connector_rows(registry, tenant)}
