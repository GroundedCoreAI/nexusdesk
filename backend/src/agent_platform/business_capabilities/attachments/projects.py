"""Project snapshots contain only pinned private source references."""

import hashlib
import json
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
    required,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

from . import ingestion, service

EXCLUDED = {
    "node_modules",
    "dist",
    "build",
    "target",
    "vendor",
    "__pycache__",
    "venv",
    "coverage",
    "cache",
    "secrets",
    "credentials",
}
SOURCE = {
    "py",
    "js",
    "jsx",
    "tsx",
    "ts",
    "mjs",
    "cjs",
    "css",
    "html",
    "md",
    "rs",
    "go",
    "java",
    "cpp",
    "h",
    "c",
}


def allowed(path: str) -> bool:
    p = PurePosixPath(path)
    return (
        0 < len(path) <= 400
        and p.stem.casefold()
        not in EXCLUDED | {"secret", "password", "token", "auth", "id_rsa", "id_ed25519"}
        and str(p) == path
        and not p.is_absolute()
        and all(
            part.isascii()
            and not part.startswith(".")
            and part.casefold() not in EXCLUDED
            and all(ch.isalnum() or ch in "._-" for ch in part)
            for part in p.parts
        )
        and (
            p.suffix[1:] in SOURCE
            or p.name in {"package.json", "pyproject.toml", "requirements.txt"}
        )
    )


def digest(manifest: dict) -> str:
    return hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


async def snapshot(c: AsyncConnection, binding: RunBinding, sid: UUID) -> dict:
    return required(
        await one(
            c,
            """SELECT s.* FROM codex_project_snapshots s
        JOIN codex_sandbox_runs r USING(correlation_id)
        WHERE s.id=:sid AND r.status='succeeded' AND r.actor=:principal
        AND r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace""",
            sid=sid,
            **service.owner(binding),
        ),
        "snapshot_not_found",
    )


async def save(
    c: AsyncConnection, binding: RunBinding, cid: UUID, files: dict[str, dict], parent: UUID | None
) -> dict:
    if not files or len(files) > 10 or not all(allowed(path) for path in files):
        raise DomainError("invalid_project_manifest", 422)
    version = 1
    if parent:
        prior = await snapshot(c, binding, parent)
        version = prior["version"] + 1
        files = {**prior["manifest"]["files"], **files}
        if len(files) > 10:
            raise DomainError("invalid_project_manifest", 422)
    manifest = {
        "schema": 1,
        "files": files,
        "version": version,
        "parent": str(parent) if parent else None,
    }
    sid = uuid4()
    checksum = digest(manifest)
    existing = await one(
        c, "SELECT * FROM codex_project_snapshots WHERE correlation_id=:cid", cid=cid
    )
    if existing:
        if existing["digest"] != checksum:
            raise DomainError("snapshot_conflict", 409)
        return {"id": str(existing["id"]), "version": version, "sha256": checksum}
    await execute(
        c,
        """INSERT INTO codex_project_snapshots
        (id,correlation_id,parent_id,version,manifest,digest)
        VALUES (:sid,:cid,:parent,:version,CAST(:manifest AS jsonb),:digest)""",
        sid=sid,
        cid=cid,
        parent=parent,
        version=version,
        manifest=json.dumps(manifest),
        digest=checksum,
    )
    return {"id": str(sid), "version": version, "sha256": checksum}


async def restore(
    c: AsyncConnection,
    settings: Settings,
    binding: RunBinding,
    sid: UUID,
    version: int,
    checksum: str,
) -> dict[str, bytes]:
    row = await snapshot(c, binding, sid)
    manifest = row["manifest"]
    if (
        manifest.get("schema") != 1
        or row["version"] != version
        or manifest["version"] != version
        or digest(manifest) != checksum
        or row["digest"] != checksum
        or not 0 < len(manifest["files"]) <= 10
    ):
        raise DomainError("snapshot_mismatch", 409)
    result = {}
    for path, ref in manifest["files"].items():
        item = await service.owned(c, binding, UUID(ref["id"]), "*", lock=" FOR SHARE")
        if (
            not allowed(path)
            or item["status"] != "ready"
            or item["digest"] != ref["sha256"]
            or item["outline"].get("artifact") != ref
        ):
            raise DomainError("snapshot_mismatch", 409)
        result[path] = await ingestion.original(item, settings)
    return result
