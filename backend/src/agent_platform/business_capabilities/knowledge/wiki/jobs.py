"""PostgreSQL queue. The caller owns the library scope and settings lock."""

import json
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
)

from .extractor import Offline

FIELDS = """id,mode,status,generation,created_at,finished_at,attempts,total,processed,
drafted,protected,error_code"""


async def enqueue(c: AsyncConnection, kb: UUID, generation: int, mode: str) -> dict:
    job = await one(
        c,
        """INSERT INTO knowledge_wiki_jobs(id,kb_id,generation,mode,status)
      VALUES(:id,:kb,:generation,:mode,'queued') ON CONFLICT DO NOTHING RETURNING """
        + FIELDS,
        id=uuid4(),
        kb=kb,
        generation=generation,
        mode=mode,
    )
    if not job:
        raise DomainError("wiki_job_active", 409)
    return job


async def reconfigure(
    c: AsyncConnection, kb: UUID, generation: int, enabled: bool, first: bool
) -> None:
    await execute(
        c,
        """UPDATE knowledge_wiki_jobs SET status='cancelled',finished_at=now(),
        owner=NULL,lease_until=NULL WHERE kb_id=:kb AND status IN ('queued','running')""",
        kb=kb,
    )
    if enabled:
        await enqueue(c, kb, generation, "full" if first else "incremental")


def fingerprint(rows: list[dict]) -> str:
    return sha256(
        json.dumps(["wiki-v1", Offline.fingerprint, rows], default=str, sort_keys=True).encode()
    ).hexdigest()


async def snapshot(c: AsyncConnection, kb: UUID, *, lock: bool = False) -> list[dict]:
    return await many(
        c,
        """SELECT d.id AS document_id,l.published_version,ch.id AS chunk_id,
      encode(sha256(convert_to(ch.content,'UTF8')),'hex') AS digest
      FROM knowledge_bases k JOIN knowledge_links l ON l.kb_id=k.id
      JOIN knowledge_documents d ON d.id=l.document_id AND d.tenant_id=k.tenant_id
        AND d.business_id=k.business_id AND d.workspace_id=k.workspace_id
      JOIN knowledge_chunks ch ON ch.document_id=d.id AND ch.version=l.published_version
      WHERE k.id=:kb AND k.enabled AND l.enabled AND d.enabled AND d.processing<>'deleted'
        AND ch.enabled AND ch.content ~ '[^[:space:]]'
      ORDER BY d.id,ch.ordinal,ch.id"""
        + (" FOR SHARE OF l,d,ch" if lock else ""),
        kb=kb,
    )
