"""Short-lived originals for a single authorized CLI invocation."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from agent_platform.business_capabilities.attachments import ingestion, service
from agent_platform.core_platform.authorization.bindings import restore_binding
from agent_platform.core_platform.platform_services.persistence.store import DomainError

from .attachment_tools import AttachmentTools, Empty


def budget(items: list[tuple[str, int]], available: int) -> None:
    if len(items) > 10 or sum(size for _, size in items) > min(100 * 1024**2, available):
        raise DomainError("attachments_too_large", 413)
    for name, size in items:
        if not 0 < size <= service.limits(name)[1]:
            raise DomainError("attachment_too_large", 413)


def _write(directory: int, name: str, raw: bytes) -> None:
    fd = os.open(
        name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o400, dir_fd=directory
    )
    with os.fdopen(fd, "wb") as out:
        out.write(raw)


@asynccontextmanager
async def stage_inputs(engine, settings, row: dict, workdir: Path) -> AsyncIterator[None]:
    # Never use a model or user supplied path. Keep a descriptor for cleanup even
    # if the CLI renames its input directory. Do not recursively remove CLI output.
    target = workdir / ".nexusdesk-inputs"
    target.mkdir(mode=0o700)
    directory = os.open(target, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    names = []
    try:
        binding = restore_binding(row)
        tools = AttachmentTools(None, engine, row)
        async with engine.begin() as c:
            files = await tools.invoke(c, "list_attachments", Empty())
            if [item["id"] for item in files] != row["config"]["attachment_ids"]:
                raise DomainError("attachment_denied", 403)
            items = [await service.owned(c, binding, UUID(file["id"])) for file in files]
            budget([(item["name"], item["size_bytes"]) for item in items], 100 * 1024**2)
            for i, file in enumerate(files, 1):
                item = await service.owned(c, binding, UUID(file["id"]), "*", lock=" FOR SHARE")
                ext, _ = service.limits(item["name"])
                raw = await ingestion.original(item, settings)
                name = f"input-{i:02d}.{ext}"
                names.append(name)
                task = asyncio.create_task(asyncio.to_thread(_write, directory, name, raw))
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError:
                    await task
                    raise
        os.fchmod(directory, 0o500)
        yield
    except DomainError as exc:
        raise OSError("attachment staging unavailable") from exc
    finally:
        try:
            os.fchmod(directory, 0o700)
            for name in names:
                try:
                    os.unlink(name, dir_fd=directory)
                except FileNotFoundError:
                    pass
            if target.exists() and os.path.samestat(os.fstat(directory), target.lstat()):
                target.rmdir()
        finally:
            os.close(directory)
