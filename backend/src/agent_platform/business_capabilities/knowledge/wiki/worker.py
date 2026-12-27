"""Offline draft builder. No gateway calls, no publication and no cross-document synthesis."""

import logging
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.platform_services.persistence.store import execute, many, one

from .compiler import Evidence, Reference, Scope, assemble
from .extractor import Offline
from .jobs import enqueue, fingerprint, snapshot
from .service import append_revision

logger = logging.getLogger(__name__)


@dataclass
class Part:
    refs: list[dict]
    index: int
    title: str = ""
    body: str = ""

    @property
    def key(self) -> tuple[UUID, int]:
        return self.refs[0]["document_id"], self.index


def parts(rows: list[dict]) -> list[Part]:
    result: list[Part] = []
    for ref in rows:
        if not result or result[-1].key[0] != ref["document_id"]:
            result.append(Part([], 1))
        elif len(result[-1].refs) >= 20:
            result.append(Part([], result[-1].index + 1))
        result[-1].refs.append(ref)
    return result


class WikiWorker:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine
        self.extractor = Offline()

    async def _claim(self, tenant: str) -> dict | None:
        async with self.engine.begin() as c:
            job = await one(
                c,
                """SELECT j.id,j.kb_id,j.generation,j.mode,j.attempts,
                k.business_id,k.workspace_id,k.tenant_id
                FROM knowledge_wiki_jobs j JOIN knowledge_bases k ON k.id=j.kb_id
                JOIN knowledge_wiki_settings s ON s.kb_id=k.id
                WHERE k.tenant_id=:t AND k.enabled AND s.enabled AND s.generation=j.generation
                  AND (j.status='queued' OR (j.status='running' AND j.lease_until<now()))
                ORDER BY j.created_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED""",
                t=tenant,
            )
            if not job:
                due = await one(
                    c,
                    """SELECT s.kb_id,s.snapshot,s.generation
                    FROM knowledge_wiki_settings s JOIN knowledge_bases k ON k.id=s.kb_id
                    WHERE k.tenant_id=:t AND k.enabled AND s.enabled AND s.auto_update
                    AND s.next_scan<=now() AND NOT EXISTS(SELECT 1 FROM knowledge_wiki_jobs j
                        WHERE j.kb_id=k.id AND j.status IN ('queued','running'))
                    ORDER BY s.next_scan LIMIT 1 FOR UPDATE OF s SKIP LOCKED""",
                    t=tenant,
                )
                if due:
                    kb = due["kb_id"]
                    await execute(
                        c,
                        "UPDATE knowledge_wiki_settings SET next_scan=now()+interval '30 seconds' WHERE kb_id=:kb",
                        kb=kb,
                    )
                    target = fingerprint(await snapshot(c, kb))
                    if target != due["snapshot"]:
                        # A failed fingerprint waits for a source change or explicit retry.
                        previous = await one(
                            c,
                            """SELECT status,target FROM knowledge_wiki_jobs
                          WHERE kb_id=:kb ORDER BY created_at DESC LIMIT 1""",
                            kb=kb,
                        )
                        if (
                            previous
                            and previous["status"] in ("failed", "cancelled")
                            and previous["target"] == target
                        ):
                            return None
                        await enqueue(c, kb, due["generation"], "incremental")
                        return {"scheduled": True}
                return None
            if job["attempts"] >= 3:
                await execute(
                    c,
                    """UPDATE knowledge_wiki_jobs SET status='failed',error_code='lease_expired',
                    finished_at=now(),owner=NULL,lease_until=NULL WHERE id=:id""",
                    id=job["id"],
                )
                return {"scheduled": True}
            job["owner"] = uuid4()
            await execute(
                c,
                """UPDATE knowledge_wiki_jobs SET status='running',attempts=attempts+1,
                owner=:owner,lease_until=now()+interval '120 seconds',total=0,processed=0,error_code=NULL
                WHERE id=:id""",
                owner=job["owner"],
                id=job["id"],
            )
            return job

    async def _compile(self, scope: Scope, part: Part) -> None:
        async with self.engine.connect() as c:
            texts = await many(
                c,
                "SELECT id,content FROM knowledge_chunks WHERE id=ANY(CAST(:ids AS uuid[]))",
                ids=[r["chunk_id"] for r in part.refs],
            )
        content = {row["id"]: row["content"] for row in texts}
        evidence = []
        for r in part.refs:
            raw = content[r["chunk_id"]]
            if sha256(raw.encode()).hexdigest() != r["digest"]:
                raise ValueError("source_changed")
            fact = (await self.extractor.extract(raw))[0]
            if fact.quote not in raw:
                raise ValueError("invalid_wiki_quote")
            ref = Reference(
                scope,
                str(r["document_id"]),
                r["published_version"],
                str(r["chunk_id"]),
                r["digest"],
            )
            evidence.append(Evidence(ref, raw.index(fact.quote), fact))
        part.title = evidence[0].fact.topic + (f" · {part.index}" if part.index > 1 else "")
        part.body = assemble(part.title, tuple(evidence)).markdown

    async def _build(self, job: dict) -> None:
        kb = job["kb_id"]
        scope = Scope(job["tenant_id"], job["business_id"], job["workspace_id"], str(kb))
        async with self.engine.connect() as c:
            rows = await snapshot(c, kb)
            existing = await many(
                c,
                """SELECT id,head,generated_version,fingerprint,source_document,part
                FROM knowledge_wiki_pages WHERE kb_id=:kb AND source_document IS NOT NULL""",
                kb=kb,
            )
        indexed = {(p["source_document"], p["part"]): p for p in existing}
        async with self.engine.begin() as c:
            if not await one(
                c,
                """UPDATE knowledge_wiki_jobs SET target=:fp
                WHERE id=:id AND owner=:owner AND status='running' AND lease_until>now() RETURNING id""",
                id=job["id"],
                owner=job["owner"],
                fp=fingerprint(rows),
            ):
                return
        planned = parts(rows)
        changed = []
        protected = 0
        for i, part in enumerate(planned, 1):
            old = indexed.get(part.key)
            if old and old["head"] != old["generated_version"]:
                protected += 1
            elif not old or job["mode"] == "full" or old["fingerprint"] != fingerprint(part.refs):
                await self._compile(scope, part)
                changed.append(part)
            async with self.engine.begin() as c:
                if not await one(
                    c,
                    """UPDATE knowledge_wiki_jobs SET total=:total,processed=:i,
                    lease_until=now()+interval '120 seconds' WHERE id=:id AND owner=:owner
                    AND status='running' AND lease_until>now() RETURNING id""",
                    id=job["id"],
                    owner=job["owner"],
                    total=len(planned),
                    i=i,
                ):
                    return
        async with self.engine.begin() as c:
            valid = await one(
                c,
                """SELECT s.kb_id FROM knowledge_bases k
                JOIN knowledge_wiki_settings s ON s.kb_id=k.id JOIN knowledge_wiki_jobs j ON j.kb_id=k.id
                WHERE k.id=:kb AND k.enabled AND k.tenant_id=:tenant AND s.enabled
                AND s.generation=j.generation AND j.id=:id AND j.status='running' AND j.owner=:owner
                AND j.lease_until>now() FOR UPDATE OF k,s,j""",
                kb=kb,
                tenant=scope.tenant,
                id=job["id"],
                owner=job["owner"],
            )
            if not valid:
                return
            if rows != await snapshot(c, kb, lock=True):
                raise ValueError("source_changed")
            drafted = 0
            for part in changed:
                old = indexed.get(part.key)
                pid = old["id"] if old else uuid4()
                version = old["head"] + 1 if old else 1
                if old:
                    if not await one(
                        c,
                        """UPDATE knowledge_wiki_pages SET head=:v,generated_version=:v,
                        fingerprint=:fp WHERE id=:pid AND head=generated_version AND head=:old RETURNING id""",
                        pid=pid,
                        v=version,
                        old=old["head"],
                        fp=fingerprint(part.refs),
                    ):
                        protected += 1
                        continue
                else:
                    await execute(
                        c,
                        """INSERT INTO knowledge_wiki_pages
                        (id,kb_id,head,source_document,part,generated_version,fingerprint)
                        VALUES(:id,:kb,1,:doc,:part,1,:fp)""",
                        id=pid,
                        kb=kb,
                        doc=part.key[0],
                        part=part.index,
                        fp=fingerprint(part.refs),
                    )
                await append_revision(
                    c, pid, version, part.title, part.body, "wiki-offline", part.refs
                )
                drafted += 1
            await execute(
                c,
                """UPDATE knowledge_wiki_settings SET snapshot=:fp,
                next_scan=now()+interval '30 seconds' WHERE kb_id=:kb""",
                kb=kb,
                fp=fingerprint(rows),
            )
            await execute(
                c,
                """UPDATE knowledge_wiki_jobs SET status='completed',finished_at=now(),
                drafted=:drafted,protected=:protected,owner=NULL,lease_until=NULL WHERE id=:id""",
                id=job["id"],
                drafted=drafted,
                protected=protected,
            )

    async def run_next(self, tenant: str) -> bool:
        job = await self._claim(tenant)
        if not job:
            return False
        if job.get("scheduled"):
            return True
        try:
            await self._build(job)
        except (ValueError, KeyError, SQLAlchemyError, TimeoutError) as exc:
            logger.warning("Wiki build %s failed (%s)", job["id"], type(exc).__name__)
            async with self.engine.begin() as c:
                await execute(
                    c,
                    """UPDATE knowledge_wiki_jobs SET
                    status=CASE WHEN attempts<3 THEN 'queued' ELSE 'failed' END,
                    finished_at=CASE WHEN attempts>=3 THEN now() END,
                    owner=NULL,lease_until=NULL,error_code='wiki_build_failed'
                    WHERE id=:id AND owner=:owner AND status='running'""",
                    id=job["id"],
                    owner=job["owner"],
                )
        return True
