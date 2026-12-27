"""Workspace-scoped avatar storage for AI employees and teams.

Avatars are small images keyed by workspace scope, polymorphic entity id and
origin (``official`` from the resource bundle or ``upload`` from an operator).
List and detail responses expose an authenticated URL from :func:`urls_for`
instead of embedding image bytes.  Official imports refresh the official row by
digest; a user upload lives in its own row and therefore always wins, while
deleting it restores the official image without another import.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    many,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
)
from agent_platform.extension_contracts import BusinessScope

ENTITY_TYPES = ("agent", "team")
SOURCES = ("official", "upload")
MAX_BYTES = 64 * 1024
UPLOAD_MAX_BYTES = 256 * 1024
MIME_BY_SUFFIX = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}
UPLOAD_MIME_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpeg",
    "image/jpg": "jpeg",
    "image/webp": "webp",
    "image/svg+xml": "svg",
}
_UNSAFE_SVG = re.compile(r"<script\b|<foreignobject\b|javascript:|\son[a-z]+\s*=")
_DECLARATION = re.compile(r"<!doctype\b|<!entity\b")
_PREFERRED_ORDER = "CASE source WHEN 'upload' THEN 0 ELSE 1 END"


def scope_params(scope: BusinessScope) -> dict[str, str]:
    resolved = persisted_scope(scope.tenant_id, scope)
    return {
        "tenant": resolved.tenant_id,
        "business": resolved.business_id,
        "workspace": resolved.workspace_id,
    }


def mime_for(path: Path) -> str | None:
    return MIME_BY_SUFFIX.get(path.suffix.lower())


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def public_url(entity_type: str, entity_id: UUID | str, value: str) -> str:
    return f"/api/v1/avatars/{entity_type}/{entity_id}?v={value}"


def _normalize_upload_mime(mime: str) -> str:
    value = mime.split(";", 1)[0].strip().lower()
    if value == "image/jpg":
        value = "image/jpeg"
    return value


def sniff_mime(data: bytes) -> str | None:
    """Best-effort image sniffing for callers that omit a specific MIME type."""

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if b"<svg" in data[:2048].lstrip().lower():
        return "image/svg+xml"
    return None


def effective_upload_mime(header: str, data: bytes) -> str:
    normalized = _normalize_upload_mime(header)
    if normalized in UPLOAD_MIME_TYPES:
        return normalized
    return sniff_mime(data) or normalized or "application/octet-stream"


def _check_upload_bytes(data: bytes, mime: str) -> str:
    """Validate an uploaded image and return its normalized MIME type."""

    normalized = _normalize_upload_mime(mime)
    kind = UPLOAD_MIME_TYPES.get(normalized)
    if kind is None:
        raise DomainError("avatar_unsupported_type", 415)
    if not data:
        raise DomainError("avatar_invalid", 400)
    if len(data) > UPLOAD_MAX_BYTES:
        raise DomainError("avatar_too_large", 413)
    if kind == "png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise DomainError("avatar_invalid", 400)
    if kind == "jpeg" and not data.startswith(b"\xff\xd8\xff"):
        raise DomainError("avatar_invalid", 400)
    if kind == "webp" and not (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        raise DomainError("avatar_invalid", 400)
    if kind == "svg":
        try:
            text = data.decode("utf-8").lower()
        except UnicodeDecodeError as exc:
            raise DomainError("avatar_invalid", 400) from exc
        if "<svg" not in text[:2048]:
            raise DomainError("avatar_invalid", 400)
        if _DECLARATION.search(text) or _UNSAFE_SVG.search(text):
            raise DomainError("avatar_invalid", 400)
    return normalized


async def _upsert(
    c: AsyncConnection,
    scope: BusinessScope,
    entity_type: str,
    entity_id: UUID | str,
    data: bytes,
    mime: str,
    source: str,
) -> bool:
    row = await one(
        c,
        """INSERT INTO entity_avatars(
            tenant_id,business_id,workspace_id,entity_type,entity_id,source,mime,bytes,digest
        ) VALUES(:tenant,:business,:workspace,:entity_type,:entity_id,:source,:mime,:raw,:digest)
        ON CONFLICT (tenant_id,business_id,workspace_id,entity_type,entity_id,source) DO UPDATE
        SET mime=EXCLUDED.mime,bytes=EXCLUDED.bytes,digest=EXCLUDED.digest,updated_at=now()
        WHERE entity_avatars.digest<>EXCLUDED.digest
        RETURNING digest""",
        **scope_params(scope),
        entity_type=entity_type,
        entity_id=UUID(str(entity_id)),
        source=source,
        mime=mime,
        raw=data,
        digest=digest(data),
    )
    return row is not None


async def store(
    c: AsyncConnection,
    scope: BusinessScope,
    entity_type: str,
    entity_id: UUID | str,
    data: bytes,
    mime: str,
    *,
    source: str = "official",
) -> bool:
    """Upsert one avatar for ``source``, returning whether the row changed.

    ``official`` rows are limited to 64 KB and kept by digest so repeated
    imports are no-ops.  ``upload`` rows accept up to 256 KB and are validated
    as real PNG/JPEG/WebP/SVG bytes; they live beside the official row.
    """

    if entity_type not in ENTITY_TYPES:
        raise ValueError(f"unknown avatar entity type: {entity_type}")
    if source not in SOURCES:
        raise ValueError(f"unknown avatar source: {source}")
    if source == "upload":
        mime = _check_upload_bytes(data, mime)
    else:
        if not data or len(data) > MAX_BYTES:
            raise ValueError("avatar must be 1 byte to 64 KB")
        if not mime.startswith("image/"):
            raise ValueError("avatar must be an image")
    return await _upsert(c, scope, entity_type, entity_id, data, mime, source)


async def load(
    c: AsyncConnection, scope: BusinessScope, entity_type: str, entity_id: UUID | str
) -> dict | None:
    """Return the effective avatar: a user upload wins over the official one."""

    return await one(
        c,
        f"""SELECT mime,bytes,digest,source,updated_at FROM entity_avatars
        WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
          AND entity_type=:entity_type AND entity_id=:entity_id
        ORDER BY {_PREFERRED_ORDER} LIMIT 1""",
        **scope_params(scope),
        entity_type=entity_type,
        entity_id=UUID(str(entity_id)),
    )


async def preferred(
    c: AsyncConnection, scope: BusinessScope, entity_type: str, entity_ids
) -> dict[str, dict]:
    values = sorted(
        {str(UUID(str(value))) for value in entity_ids if value is not None and _is_uuid(value)}
    )
    if not values:
        return {}
    rows = await many(
        c,
        f"""SELECT DISTINCT ON (entity_id) entity_id,digest,source FROM entity_avatars
        WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
          AND entity_type=:entity_type AND entity_id=ANY(CAST(:ids AS uuid[]))
        ORDER BY entity_id,{_PREFERRED_ORDER}""",
        **scope_params(scope),
        entity_type=entity_type,
        ids=values,
    )
    return {str(row["entity_id"]): row for row in rows}


async def urls_for(
    c: AsyncConnection, scope: BusinessScope, entity_type: str, entity_ids
) -> dict[str, str]:
    rows = await preferred(c, scope, entity_type, entity_ids)
    return {
        entity_id: public_url(entity_type, entity_id, row["digest"])
        for entity_id, row in rows.items()
    }


async def reset_upload(
    c: AsyncConnection, scope: BusinessScope, entity_type: str, entity_id: UUID | str
) -> bool:
    """Drop a user upload so the official avatar (if any) shows again."""

    if entity_type not in ENTITY_TYPES:
        raise ValueError(f"unknown avatar entity type: {entity_type}")
    row = await one(
        c,
        """DELETE FROM entity_avatars
        WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
          AND entity_type=:entity_type AND entity_id=:entity_id AND source='upload'
        RETURNING digest""",
        **scope_params(scope),
        entity_type=entity_type,
        entity_id=UUID(str(entity_id)),
    )
    return row is not None


async def attach(
    c: AsyncConnection,
    scope: BusinessScope,
    entity_type: str,
    rows: list[dict],
    *,
    key: str = "id",
    field: str = "avatar_url",
) -> None:
    images = await preferred(c, scope, entity_type, [row.get(key) for row in rows])
    for row in rows:
        value = row.get(key)
        entry = images.get(str(value)) if value is not None else None
        row[field] = public_url(entity_type, value, entry["digest"]) if entry is not None else None
        row["avatar_source"] = entry["source"] if entry is not None else None


def _is_uuid(value) -> bool:
    try:
        UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return False
    return True
