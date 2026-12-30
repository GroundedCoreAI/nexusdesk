"""Private publication by the trusted command adapter, never by a sandbox HTTP caller."""

import asyncio
import hashlib
import mimetypes
from dataclasses import dataclass
from uuid import UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.authorization.sandbox import publication_allowed
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import Claim
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
    required,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.platform_services.storage.objects import S3Archive

from . import ingestion, service


@dataclass(frozen=True)
class Output:
    name: str
    size: int
    digest: str
    parent: UUID | None = None


async def authorize(c: AsyncConnection, binding: RunBinding, claim: Claim, handle: str) -> dict:
    row = await one(
        c,
        """SELECT r.* FROM codex_sandbox_runs r
        JOIN codex_gateway_grants g USING(correlation_id)
        WHERE r.correlation_id=:cid AND r.owner=:owner AND r.epoch=:epoch AND r.handle=:handle
        AND r.status='running' AND r.run_id=:rid AND r.actor=:principal
        AND r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
        AND r.lease_until>clock_timestamp() AND r.deadline>clock_timestamp()""",
        cid=claim.correlation_id,
        owner=claim.owner,
        epoch=claim.epoch,
        handle=handle,
        rid=binding.run_id,
        **service.owner(binding),
    )
    if not row or not await publication_allowed(c, row):
        raise DomainError("artifact_denied", 403)
    return row


@dataclass
class Prepared:
    output: Output
    aid: UUID
    parsed: tuple
    stored: dict

    async def publish(self, c: AsyncConnection, binding: RunBinding, cid: UUID) -> dict:
        out = self.output
        prior = await one(c, "SELECT * FROM codex_artifacts WHERE id=:id", id=self.aid)
        if prior:
            if prior["digest"] != out.digest or prior["parent_id"] != out.parent:
                raise DomainError("artifact_conflict", 409)
            item = await service.owned(c, binding, self.aid)
            return item["outline"]["artifact"]
        version = 1
        if out.parent:
            parent = await service.owned(c, binding, out.parent, lock=" FOR UPDATE")
            meta = (parent["outline"] or {}).get("artifact")
            if (
                not meta
                or parent["name"] != out.name
                or await one(
                    c, "SELECT 1 FROM codex_artifacts WHERE parent_id=:pid", pid=out.parent
                )
            ):
                raise DomainError("artifact_parent_conflict", 409)
            version = meta["version"] + 1
        required(
            await one(
                c,
                """SELECT id FROM workspace_attachments
            WHERE id=:aid AND status='deleted' AND retry_after>clock_timestamp()
            AND digest=:digest AND expires_at>clock_timestamp() AND name=:name
            AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
            AND principal_id=:principal FOR UPDATE""",
                aid=self.aid,
                digest=out.digest,
                name=out.name,
                **service.owner(binding),
            ),
            "artifact_unavailable",
        )
        mime = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if out.name.lower().endswith(".xlsx")
            else mimetypes.guess_type(out.name)[0] or "application/octet-stream"
        )
        await execute(
            c,
            """INSERT INTO codex_artifacts
            (id,correlation_id,logical_name,version,parent_id,mime,digest,size_bytes)
            VALUES (:id,:cid,:name,:version,:parent,:mime,:digest,:size)""",
            id=self.aid,
            cid=cid,
            name=out.name,
            version=version,
            parent=out.parent,
            mime=mime,
            digest=out.digest,
            size=out.size,
        )
        chunks, outline, grids = self.parsed
        ref = {"id": str(self.aid), "version": version, "sha256": out.digest, "mime": mime}
        await ingestion.save_ready(
            c, self.aid, chunks, {**outline, "artifact": ref}, grids, self.stored
        )
        return ref


async def prepare(
    engine: AsyncEngine,
    settings: Settings,
    binding: RunBinding,
    claim: Claim,
    handle: str,
    out: Output,
    data: bytes,
) -> Prepared:
    if not settings.opensandbox_artifacts_enabled:
        raise DomainError("artifacts_disabled", 403)
    ext, limit = service.limits(out.name)
    if (
        not 0 < len(data) <= limit
        or len(data) != out.size
        or hashlib.sha256(data).hexdigest() != out.digest
    ):
        raise DomainError("attachment_integrity_error", 409)
    if ext in service.IMAGES:
        raise DomainError("artifact_ocr_required", 422)
    try:
        parsed = await asyncio.to_thread(ingestion.parse, out.name, data, None)
    except DomainError:
        raise
    except Exception:  # noqa: BLE001 - isolate third-party format parsers
        raise DomainError("invalid_attachment_content", 422) from None
    aid = uuid5(claim.correlation_id, out.name)
    stored = {}
    if ingestion.uses_archive(settings):
        archive = S3Archive(settings)
        if not archive.configured():
            raise DomainError("s3_not_configured", 503)
        stored = {"key": ingestion.object_key({"id": aid}), "bucket": settings.knowledge_s3_bucket}
    # The cleanup worker owns even a crashed PUT. A reservation is never readable.
    async with engine.begin() as c:
        row = await authorize(c, binding, claim, handle)
        await execute(
            c,
            """INSERT INTO workspace_attachments
            (id,tenant_id,business_id,workspace_id,principal_id,name,status,size_bytes,
             digest,original,bucket,object_key,expires_at,retry_after)
            VALUES (:aid,:tenant,:business,:workspace,:principal,:name,'deleted',:size,
             :digest,:raw,:bucket,:key,now()+make_interval(days=>:days),
             CAST(:deadline AS timestamptz) + interval '10 minutes') ON CONFLICT(id) DO NOTHING""",
            aid=aid,
            **service.owner(binding),
            name=out.name,
            size=out.size,
            digest=out.digest,
            raw=None if stored else data,
            bucket=stored.get("bucket"),
            key=stored.get("key"),
            days=settings.attachment_retention_days,
            deadline=row["deadline"],
        )
        item = required(
            await one(
                c,
                """SELECT * FROM workspace_attachments WHERE id=:aid
            AND digest=:digest AND status='deleted' AND retry_after>clock_timestamp()""",
                aid=aid,
                digest=out.digest,
            ),
            "artifact_conflict",
        )
        if (item["bucket"], item["object_key"]) != (stored.get("bucket"), stored.get("key")):
            raise DomainError("artifact_store_changed", 409)
    if stored:
        await archive.put(stored["key"], data)
    await ingestion.original(item, settings)
    return Prepared(out, aid, parsed, stored)
