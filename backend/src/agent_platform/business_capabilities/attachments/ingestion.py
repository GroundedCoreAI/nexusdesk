"""A parsing row is a durable job. SKIP LOCKED returns it to the queue on worker loss."""

import asyncio
import hashlib
import json
import logging
import re

from sqlalchemy import text

from agent_platform.business_capabilities.knowledge.parsers import parse_file
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.storage.objects import S3Archive

from .service import IMAGES, OFFICE, limits

log = logging.getLogger(__name__)


def parse(name, raw, ocr):
    ext, _ = limits(name)
    if ext in IMAGES:
        if not ocr:
            raise DomainError("ocr_required", 422)
        raw = ocr.encode()
    pages = parse_file(name if ext in OFFICE | {"md", "csv"} else "text.txt", raw, 1_000_000)
    if len(pages) > 10000 or any("\0" in p["text"] for p in pages):
        raise DomainError("invalid_attachment_content", 422)
    chunks = []
    outline = []
    grids = []
    for page in pages:
        content = page["text"]
        for el in page["elements"]:
            if el.get("type") == "table":
                grids.append({"sheet": el.get("sheet", ""), "rows": [el["header"], *el["rows"]]})
        for offset in range(0, len(content), 2400):
            part = content[offset : offset + 2400]
            n = len(chunks) + 1
            if len(outline) < 25:
                for match in re.finditer(r"(?m)^(?:#{1,6} |第.{1,10}[章节]).{1,80}", part):
                    outline.append({"title": match.group()[:80], "chunk": n})
                    if len(outline) == 25:
                        break
            chunks.append(
                {"n": n, "content": part, "loc": json.dumps({**page["source"], "offset": offset})}
            )
    return (
        chunks,
        {
            "headings": outline,
            "pages": len(pages) if ext in {"pdf", "pptx"} else None,
            "tables": [
                {"index": i, "sheet": g["sheet"], "rows": len(g["rows"])}
                for i, g in enumerate(grids, 1)
            ][:100],
        },
        grids,
    )


async def original(item, settings):
    data = item["original"]
    if data is None:
        data = await S3Archive(settings).get(
            item["object_key"], expected_bucket=item["bucket"], max_bytes=item["size_bytes"]
        )
    if hashlib.sha256(data).hexdigest() != item["digest"]:
        raise DomainError("attachment_integrity_error", 409)
    return data


async def process(c, settings):
    row = await one(
        c,
        """SELECT *,expires_at<=now() AS expired FROM workspace_attachments
        WHERE tenant_id=:tenant AND (status IN ('parsing','deleted') OR expires_at<=now()) AND (retry_after IS NULL OR retry_after<=now())
        ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED""",
        tenant=settings.tenant_id,
    )
    if not row:
        return False
    aid = row["id"]
    if row["status"] == "deleted" or row["expired"]:
        try:
            if row["object_key"]:
                archive = S3Archive(settings)
                if row["bucket"] != settings.knowledge_s3_bucket:
                    raise DomainError("attachment_bucket_changed", 409)
                await archive.delete(row["object_key"], strict=True)
        except Exception as exc:  # noqa: BLE001 - a failed remote delete must not starve uploads
            log.warning("Attachment cleanup deferred for %s (%s)", aid, type(exc).__name__)
            await execute(
                c,
                "UPDATE workspace_attachments SET retry_after=now()+interval '5 minutes' WHERE id=:aid",
                aid=aid,
            )
            return True
        await execute(c, "DELETE FROM workspace_attachments WHERE id=:aid", aid=aid)
        return True
    try:
        data = await original(row, settings)
        chunks, outline, grids = await asyncio.to_thread(parse, row["name"], data, row["ocr_text"])
        stored = {}
        if any(
            (
                settings.knowledge_s3_bucket,
                settings.knowledge_s3_endpoint,
                settings.knowledge_s3_access_key,
                settings.knowledge_s3_secret_key,
            )
        ):
            stored = await S3Archive(settings).put("workspace-attachments/" + str(aid), data)
    except Exception as exc:  # noqa: BLE001 - isolate third-party parser errors per document
        code = exc.code if isinstance(exc, DomainError) else "attachment_processing_failed"
        log.warning("Attachment %s failed (%s)", aid, type(exc).__name__)
        await execute(
            c,
            "UPDATE workspace_attachments SET status='failed',error=:code WHERE id=:aid",
            aid=aid,
            code=code,
        )
        return True
    await c.execute(
        text("""INSERT INTO workspace_attachment_chunks(attachment_id,n,content,location)
        VALUES (:aid,:n,:content,CAST(:loc AS jsonb))"""),
        [dict(aid=aid, **chunk) for chunk in chunks],
    )
    await execute(
        c,
        """UPDATE workspace_attachments SET status='ready',error=NULL,parts=:parts,
        chars=:chars,outline=CAST(:outline AS jsonb),grids=CAST(:grids AS jsonb),ocr_text=NULL,
        bucket=:bucket,object_key=:key,original=CASE WHEN :archived THEN NULL ELSE original END WHERE id=:aid""",
        aid=aid,
        parts=len(chunks),
        chars=sum(len(p["content"]) for p in chunks),
        outline=json.dumps(outline),
        grids=json.dumps(grids),
        bucket=stored.get("bucket"),
        key=stored.get("key"),
        archived=bool(stored),
    )
    return True


async def serve(engine, settings):
    while True:
        try:
            async with engine.begin() as c:
                worked = await process(c, settings)
            if not worked:
                await asyncio.sleep(1)
        except Exception as exc:  # noqa: BLE001 - keep the durable queue alive across provider outages
            log.warning("Attachment queue unavailable (%s)", type(exc).__name__)
            await asyncio.sleep(5)
