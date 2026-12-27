"""Resolve published pins inside the worker's scope, before starting Codex."""

import asyncio
import hashlib
import json
import logging
import os
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.platform_services.persistence.store import DomainError, many
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.platform_services.storage.objects import S3Archive
from agent_platform.extension_contracts import BusinessScope

from .agent_bindings import ELIGIBLE, VERSION_JOIN
from .importing import (
    MAX_ARCHIVE_BYTES,
    MAX_UNCOMPRESSED_BYTES,
    PackageRejected,
    inspect_package_files,
)
from .service import _package_key

logger = logging.getLogger(__name__)


def _install(home: Path, packages: dict[str, dict[str, bytes]]) -> None:
    """Exclusive directory per run. Never traverse an existing child or follow links."""
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    root = os.open(home, flags)
    try:
        os.mkdir("skills", 0o700, dir_fd=root)
        skills = os.open("skills", flags, dir_fd=root)
    finally:
        os.close(root)
    try:
        created = set()
        for key, files in packages.items():
            for name, content in files.items():
                parts = [key, *name.split("/")]
                if any(part in ("", ".", "..") or "/" in part or "\\" in part for part in parts):
                    raise ValueError("unsafe skill path")
                parent = os.dup(skills)
                try:
                    for i, component in enumerate(parts[:-1], 1):
                        prefix = tuple(parts[:i])
                        if prefix not in created:
                            os.mkdir(component, 0o700, dir_fd=parent)
                            created.add(prefix)
                        child = os.open(component, flags, dir_fd=parent)
                        os.close(parent)
                        parent = child
                    fd = os.open(
                        parts[-1],
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=parent,
                    )
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(content)
                finally:
                    os.close(parent)
    finally:
        os.close(skills)


def _verify(
    data: bytes, digest: str, remaining: int, file_limit: int
) -> tuple[str, dict[str, bytes]]:
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("archive mismatch")
    info, files = inspect_package_files(data)
    if len(files) != info.file_count or sum(map(len, files.values())) > remaining:
        raise ValueError("skill quota")
    if any(len(data) > file_limit or path.endswith("/SKILL.md") for path, data in files.items()):
        raise ValueError("invalid skill file")
    if not all(
        isinstance(info.frontmatter.get(k), str) and info.frontmatter[k].strip()
        for k in ("name", "description")
    ):
        raise ValueError("native skill metadata missing")
    return info.skill_name.casefold(), files


class CodexPackages:
    def __init__(self, engine: AsyncEngine, settings: Settings):
        self.engine = engine
        self.settings = settings
        self.archive = S3Archive(settings, profile="skill")

    def bind(self, scope: BusinessScope, snapshot: Mapping) -> Callable[[Path], Awaitable[None]]:
        from ..agent_config.config_models import SkillRef

        refs = [SkillRef.model_validate(r) for r in snapshot["config"]["skill_refs"]]
        if not 1 <= len(refs) <= 10 or len({r.id for r in refs}) != len(refs):
            raise ValueError("invalid skill pins")
        pins = json.dumps([r.model_dump(mode="json") for r in refs])
        aid = UUID(str(snapshot["id"]))
        version = int(snapshot["version"])

        async def prepare(home: Path) -> None:
            try:
                async with self.engine.connect() as conn:
                    rows = await many(
                        conn,
                        """SELECT s.id,s.skill_key,v.version,v.package_id,p.digest,p.s3_key,p.s3_bucket,p.size_bytes
                        FROM agents a JOIN agent_versions av ON av.agent_id=a.id AND av.version=:version
                        JOIN skills s ON s.tenant_id=a.tenant_id AND s.business_id=a.business_id
                        AND s.workspace_id=a.workspace_id """
                        + VERSION_JOIN
                        + """
                        JOIN jsonb_to_recordset(CAST(:pins AS jsonb)) pin(id uuid,version int)
                        ON pin.id=s.id AND pin.version=v.version
                        LEFT JOIN skill_packages p ON p.id=v.package_id AND p.skill_id=s.id
                        AND p.tenant_id=s.tenant_id AND p.business_id=s.business_id AND p.workspace_id=s.workspace_id
                        WHERE a.id=:aid AND a.tenant_id=:tenant AND a.business_id=:business
                        AND a.workspace_id=:workspace AND (
                            (coalesce(av.config->>'resource_mode','manual')='manual'
                             AND av.config->'skill_refs'=CAST(:pins AS jsonb))
                            OR (av.config->>'resource_mode'='global' AND v.version=s.published_version
                                AND av.config #>> '{engine,engine_id}'='codex'
                                AND av.config #>> '{engine,protocol_id}'='cli_exec')
                        )
                        AND """
                        + ELIGIBLE,
                        aid=aid,
                        version=version,
                        pins=pins,
                        tenant=scope.tenant_id,
                        business=scope.business_id,
                        workspace=scope.workspace_id,
                    )
                if len(rows) != len(refs):
                    raise ValueError("unavailable skill")
                await self._stage(home, scope, rows)
                for row in rows:
                    if row["package_id"] is not None:
                        logger.info(
                            "Codex skill staged agent=%s version=%s skill=%s revision=%s",
                            aid,
                            version,
                            row["id"],
                            row["version"],
                        )
            except (ValueError, DomainError, PackageRejected, SQLAlchemyError, OSError) as exc:
                raise OSError("skill preparation failed") from exc

        return prepare

    async def _stage(self, home: Path, scope: BusinessScope, rows: list[dict]) -> None:
        remaining = min(MAX_UNCOMPRESSED_BYTES, self.settings.execution_workdir_max_bytes)
        packages = {}
        names = set()
        for row in rows:
            if row["package_id"] is None:
                continue
            digest = row["digest"]
            key = row["skill_key"]
            if not digest or row["s3_key"] != _package_key(scope.tenant_id, scope, key, digest):
                raise ValueError("invalid object")
            size = row["size_bytes"]
            if not 0 < size <= min(MAX_ARCHIVE_BYTES, self.settings.skill_package_bytes):
                raise ValueError("invalid archive size")
            data = await self.archive.get(
                row["s3_key"], max_bytes=size, expected_bucket=row["s3_bucket"]
            )
            if len(data) != size:
                raise ValueError("archive size mismatch")
            name, files = await asyncio.to_thread(
                _verify, data, digest, remaining, self.settings.execution_workdir_max_file_bytes
            )
            if name in names or key in packages:
                raise ValueError("duplicate skill")
            names.add(name)
            remaining -= sum(map(len, files.values()))
            packages[key] = files
        if packages:
            await asyncio.to_thread(_install, home, packages)
