"""Wiki management. Authorize immutable evidence before loading any revision text."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
)

from ..acl_legacy import LEGACY_DOCUMENT, LEGACY_LIBRARY, require_legacy_documents
from ..acl_reads import AclReads
from ..workspace import Workspace
from .governance import inspect_pages
from .jobs import FIELDS, enqueue, fingerprint, reconfigure, snapshot
from .ranking import rank
from .schemas import Citation, PageInput, PublishInput, ReviewInput, WikiSettingsInput


def missing() -> DomainError:
    return DomainError("not_found", 404)


class WikiService:
    def __init__(self, workspace: Workspace, reads: AclReads, user: Principal, kid: UUID) -> None:
        self.workspace = workspace
        self.reads = reads
        self.user = user
        self.kid = kid

    async def _settings(self, c: AsyncConnection, *, write: bool = False) -> dict:
        await self.workspace.base(c, self.user.tenant, self.kid, write)
        return await one(
            c,
            """SELECT enabled,auto_update,generation FROM knowledge_wiki_settings
            WHERE kb_id=:kb FOR SHARE""",
            kb=self.kid,
        ) or {"enabled": False, "auto_update": False, "generation": 0}

    async def settings(self, body: WikiSettingsInput | None = None) -> dict:
        async with self.workspace.engine.begin() as c:
            current = await self._settings(c, write=body is not None)
            if body is None:
                return current
            if body.generation != current["generation"]:
                raise DomainError("wiki_generation_conflict", 409)
            await execute(
                c,
                """INSERT INTO knowledge_wiki_settings(kb_id,enabled,auto_update,generation)
                VALUES(:kb,:enabled,:auto,1) ON CONFLICT(kb_id) DO UPDATE
                SET enabled=excluded.enabled,auto_update=excluded.auto_update,
                generation=knowledge_wiki_settings.generation+1""",
                kb=self.kid,
                enabled=body.enabled,
                auto=body.auto_update,
            )
            await reconfigure(c, self.kid, body.generation + 1, body.enabled, body.generation == 0)
            await self._audit(c, "settings", self.kid, body.generation + 1)
            return await self._settings(c)

    async def _audit(self, c: AsyncConnection, action: str, resource: UUID, version: int) -> None:
        await audit(
            c,
            self.user.tenant,
            self.user.actor,
            "knowledge.wiki." + action,
            resource,
            library_id=str(self.kid),
            version=version,
        )

    async def _refs(
        self, pid: UUID, *, draft: bool = False, version: int | None = None
    ) -> tuple[int, list[dict]]:
        async with self.workspace.engine.begin() as c:
            if not (await self._settings(c))["enabled"]:
                raise missing()
            pointer = await one(
                c,
                """SELECT head,published FROM knowledge_wiki_pages
                WHERE kb_id=:kb AND id=:pid""",
                kb=self.kid,
                pid=pid,
            )
            if not pointer:
                raise missing()
            v = version or pointer["head" if draft else "published"]
            if not v:
                raise missing()
            refs = await many(
                c,
                """SELECT document_id,published_version,chunk_id,digest
              FROM knowledge_wiki_evidence WHERE page_id=:pid AND version=:v ORDER BY chunk_id""",
                pid=pid,
                v=v,
            )
            if not refs:
                raise missing()
            return v, refs

    @asynccontextmanager
    async def _guard(
        self, refs: list[dict], generation: int | None = None, *, search: bool = False
    ) -> AsyncIterator[AsyncConnection]:
        permits = []
        legacy = []
        for did in sorted({r["document_id"] for r in refs}):
            permit = await self.reads.require_document(self.user, did, self.kid)
            if search:
                extra = await self.reads.require_document(self.user, did, self.kid, action="SEARCH")
                if extra is not None:
                    permits.append(extra)
            if permit is None:
                legacy.append(did)
            else:
                permits.append(permit)
        async with self.reads.disclosures(tuple(permits)) as c:
            cfg = await self._settings(c)
            if not cfg["enabled"]:
                raise missing()
            if generation is not None and generation != cfg["generation"]:
                raise DomainError("wiki_generation_conflict", 409)
            if legacy:
                await require_legacy_documents(c, self.user.tenant, legacy)
            rows = await many(
                c,
                """SELECT ch.id AS chunk_id,d.id AS document_id,
                l.published_version,encode(sha256(convert_to(ch.content,'UTF8')),'hex') AS digest
                FROM knowledge_links l JOIN knowledge_documents d ON d.id=l.document_id
                JOIN knowledge_chunks ch ON ch.document_id=d.id AND ch.version=l.published_version
                WHERE l.kb_id=:kb AND d.tenant_id=:tenant AND l.enabled AND d.enabled
                AND d.processing<>'deleted' AND ch.enabled AND ch.id=ANY(CAST(:ids AS uuid[]))
                ORDER BY ch.id FOR SHARE OF l,d,ch""",
                kb=self.kid,
                tenant=self.user.tenant,
                ids=[r["chunk_id"] for r in refs],
            )
            live = {r["chunk_id"]: r for r in rows}
            for r in refs:
                actual = live.get(r["chunk_id"])
                if not actual or any(actual[k] != v for k, v in r.items()):
                    raise missing()
                r["digest"] = actual["digest"]
            yield c

    async def save(self, body: PageInput, pid: UUID | None = None) -> dict:
        refs = [s.model_dump() for s in body.sources]
        if pid is not None:
            head, previous = await self._refs(pid, draft=True)
            # Do not allow an edit to silently drop a restricted contributing document.
            if not {r["document_id"] for r in previous} <= {s.document_id for s in body.sources}:
                raise missing()
        else:
            head = 0
        async with self._guard(refs, body.generation) as c:
            if head != body.expected_version:
                raise DomainError("wiki_version_conflict", 409)
            v = head + 1
            if pid is None:
                pid = uuid4()
                await execute(
                    c,
                    "INSERT INTO knowledge_wiki_pages(id,kb_id,head) VALUES(:pid,:kb,1)",
                    pid=pid,
                    kb=self.kid,
                )
            elif not await one(
                c,
                """UPDATE knowledge_wiki_pages SET head=head+1
                    WHERE id=:pid AND kb_id=:kb AND head=:v RETURNING id""",
                pid=pid,
                kb=self.kid,
                v=head,
            ):
                raise DomainError("wiki_version_conflict", 409)
            await append_revision(
                c, pid, v, body.title, body.body, self.user.actor, refs, body.valid_until
            )
            await self._audit(c, "draft", pid, v)
            return {"id": pid, "version": v}

    async def health(self) -> dict:
        return inspect_pages(await self._visible(draft=True), datetime.now(UTC))

    async def publish(self, pid: UUID, body: PublishInput) -> dict:
        return await self.decide(pid, body)

    async def decide(self, pid: UUID, body: PublishInput | ReviewInput) -> dict:
        action = body.action if isinstance(body, ReviewInput) else "publish"
        reason = body.reason if isinstance(body, ReviewInput) else ""
        v, refs = await self._refs(pid, draft=action != "withdraw")
        async with self._guard(refs, body.generation) as c:
            page = await one(
                c,
                """SELECT p.head,p.published,r.valid_until
                FROM knowledge_wiki_pages p JOIN knowledge_wiki_revisions r
                  ON r.page_id=p.id AND r.version=:v
                WHERE p.kb_id=:kb AND p.id=:pid FOR UPDATE OF p""",
                pid=pid,
                kb=self.kid,
                v=v,
            )
            if not page or v != body.expected_version:
                raise DomainError("wiki_version_conflict", 409)
            if action == "withdraw":
                if page["published"] != v:
                    raise DomainError("wiki_version_conflict", 409)
                await execute(
                    c, "UPDATE knowledge_wiki_pages SET published=NULL WHERE id=:id", id=pid
                )
            else:
                if (
                    page["head"] != v
                    or page["published"] == v
                    or await one(
                        c,
                        "SELECT id FROM knowledge_wiki_reviews WHERE page_id=:pid AND version=:v",
                        pid=pid,
                        v=v,
                    )
                ):
                    raise DomainError("wiki_version_conflict", 409)
                if action == "publish":
                    if page["valid_until"] and page["valid_until"] < datetime.now(UTC).date():
                        raise DomainError("wiki_expired", 409)
                    await execute(
                        c, "UPDATE knowledge_wiki_pages SET published=head WHERE id=:id", id=pid
                    )
            await execute(
                c,
                """INSERT INTO knowledge_wiki_reviews(page_id,version,action,actor,reason)
                VALUES(:pid,:v,:action,:actor,:reason)""",
                pid=pid,
                v=v,
                action=action,
                actor=self.user.actor,
                reason=reason,
            )
            await self._audit(c, action, pid, v)
            return {"id": pid, "version": v}

    async def read(
        self,
        pid: UUID,
        *,
        draft: bool = False,
        version: int | None = None,
        summary: bool = False,
        search: bool = False,
    ) -> dict:
        v, refs = await self._refs(pid, draft=draft, version=version)
        async with self._guard(refs, search=search) as c:
            row = await one(
                c,
                """SELECT p.id,r.title,r.version,r.created_at,r.valid_until,
                    r.body,
                    coalesce(p.published=r.version,false) AS published
                    FROM knowledge_wiki_pages p JOIN knowledge_wiki_revisions r ON r.page_id=p.id
                    WHERE p.kb_id=:kb AND p.id=:pid AND r.version=:v
                    AND (:history OR (CASE WHEN :draft THEN p.head ELSE p.published END)=r.version)
                    FOR SHARE OF p""",
                kb=self.kid,
                pid=pid,
                v=v,
                draft=draft,
                history=version is not None,
            )
            if not row:
                raise missing()
            row["expired"] = bool(
                row["valid_until"] and row["valid_until"] < datetime.now(UTC).date()
            )
            if not draft and version is None and row["expired"]:
                raise missing()
            if draft or version is not None:
                row["reviews"] = await many(
                    c,
                    """SELECT action,actor,reason,created_at
                    FROM knowledge_wiki_reviews WHERE page_id=:pid AND version=:v ORDER BY id DESC""",
                    pid=pid,
                    v=v,
                )
                row["live_version"] = await one(
                    c,
                    "SELECT published AS version FROM knowledge_wiki_pages WHERE id=:id AND published IS NOT NULL",
                    id=pid,
                )
            if summary:
                row["links"] = list(
                    dict.fromkeys(re.findall(r"\[\[([^\]\n]{1,180})\]\]", row.pop("body")))
                )[:64]
            else:
                row["sources"] = [
                    Citation.model_validate({k: r[k] for k in Citation.model_fields}) for r in refs
                ]
                if not search:
                    row["previews"] = await many(
                        c,
                        """SELECT ch.id AS chunk_id,ch.content,
                        ch.ordinal FROM knowledge_chunks ch WHERE ch.id=ANY(CAST(:ids AS uuid[]))
                        ORDER BY ch.document_id,ch.ordinal,ch.id""",
                        ids=[r["chunk_id"] for r in refs],
                    )
            return row

    async def _visible(self, *, draft: bool = False, search: bool = False) -> list[dict]:
        # Only the legacy all-browse policy can be evaluated in one SQL statement.
        # Enrolled libraries and shared protected documents still require individual permits.
        async with self.workspace.engine.begin() as c:
            if not (await self._settings(c))["enabled"]:
                raise missing()
            if self.user.can("knowledge.browse") and await one(
                c, "SELECT id FROM knowledge_bases k WHERE k.id=:kb" + LEGACY_LIBRARY, kb=self.kid
            ):
                return await many(
                    c,
                    """SELECT p.id,r.title,r.version,r.created_at,r.valid_until,r.body,
                    coalesce(p.published=r.version,false) AS published,
                    jsonb_agg(jsonb_build_object('document_id',e.document_id,
                        'published_version',e.published_version,'chunk_id',e.chunk_id)
                        ORDER BY e.chunk_id) AS sources
                    FROM knowledge_bases k
                    JOIN knowledge_wiki_settings s ON s.kb_id=k.id AND s.enabled
                    JOIN knowledge_wiki_pages p ON p.kb_id=k.id
                    JOIN knowledge_wiki_revisions r ON r.page_id=p.id
                        AND r.version=CASE WHEN :draft THEN p.head ELSE p.published END
                    JOIN knowledge_wiki_evidence e ON e.page_id=p.id AND e.version=r.version
                    LEFT JOIN knowledge_documents d ON d.id=e.document_id AND d.tenant_id=k.tenant_id
                        AND d.business_id=k.business_id AND d.workspace_id=k.workspace_id
                        AND d.enabled AND d.processing<>'deleted'"""
                    + LEGACY_DOCUMENT
                    + """
                    LEFT JOIN knowledge_links l ON l.kb_id=k.id AND l.document_id=d.id
                        AND l.enabled AND l.published_version=e.published_version
                    LEFT JOIN knowledge_chunks ch ON ch.id=e.chunk_id AND ch.document_id=l.document_id
                        AND ch.enabled AND ch.version=l.published_version
                        AND encode(sha256(convert_to(ch.content,'UTF8')),'hex')=e.digest
                    WHERE k.id=:kb AND k.tenant_id=:tenant AND k.enabled
                    AND (:draft OR r.valid_until IS NULL OR r.valid_until>=(now() AT TIME ZONE 'UTC')::date)"""
                    + LEGACY_LIBRARY
                    + """
                    GROUP BY p.id,r.page_id,r.version
                    HAVING count(*)=count(ch.id)""",
                    kb=self.kid,
                    tenant=self.user.tenant,
                    draft=draft,
                )
            rows = await many(
                c,
                """SELECT id FROM knowledge_wiki_pages
                WHERE kb_id=:kb AND (:draft OR published IS NOT NULL) ORDER BY id""",
                kb=self.kid,
                draft=draft,
            )
        result = []
        for row in rows:
            try:
                result.append(await self.read(row["id"], draft=draft, search=search))
            except DomainError as exc:
                if exc.status != 404:
                    raise
        return result

    async def directory(self, *, draft: bool = False) -> list[dict]:
        rows = await self._visible(draft=draft)
        titles = {r["title"] for r in rows}
        result = []
        for row in rows:
            links = list(dict.fromkeys(re.findall(r"\[\[([^\]\n]{1,180})\]\]", row["body"])))
            summary = {
                key: row[key] for key in ("id", "title", "version", "created_at", "published")
            }
            summary["links"] = [title for title in links if title in titles][:64]
            result.append(summary)
        return sorted(result, key=lambda r: r["title"])

    async def test_search(self, query: str) -> list[dict]:
        hits = []
        for page in await self._visible(search=True):
            content = page["body"]
            score, offset = rank(query, page["title"], content)
            if score:
                start = max(0, offset - 60)
                hits.append(
                    {
                        "chunk_id": page["id"],
                        "title": page["title"],
                        "excerpt": content[start : start + 260],
                        "version": page["version"],
                        "score": score,
                        "sources": page["sources"],
                    }
                )
        return sorted(hits, key=lambda h: (-h["score"], str(h["chunk_id"])))[:10]

    async def history(self, pid: UUID) -> list[dict]:
        async with self.workspace.engine.begin() as c:
            if not (await self._settings(c))["enabled"]:
                raise missing()
            versions = await many(
                c,
                """SELECT r.version FROM knowledge_wiki_revisions r
                JOIN knowledge_wiki_pages p ON p.id=r.page_id
                WHERE p.kb_id=:kb AND p.id=:pid ORDER BY r.version DESC""",
                kb=self.kid,
                pid=pid,
            )
        result = []
        for row in versions:
            try:
                result.append(await self.read(pid, version=row["version"], summary=True))
            except DomainError as exc:
                if exc.status != 404:
                    raise
        if not result:
            raise missing()
        return result

    async def jobs(self) -> list[dict]:
        async with self.workspace.engine.begin() as c:
            await self._settings(c)
            return await many(
                c,
                "SELECT "
                + FIELDS
                + " FROM knowledge_wiki_jobs WHERE kb_id=:kb ORDER BY created_at DESC LIMIT 30",
                kb=self.kid,
            )

    async def schedule(self, mode: str, generation: int) -> dict:
        async with self.workspace.engine.begin() as c:
            current = await self._settings(c, write=True)
            if not current["enabled"]:
                raise missing()
            if generation != current["generation"]:
                raise DomainError("wiki_generation_conflict", 409)
            job = await enqueue(c, self.kid, generation, mode)
            await self._audit(c, "enqueue", job["id"], generation)
            return job

    async def cancel(self, jid: UUID) -> dict:
        async with self.workspace.engine.begin() as c:
            await self._settings(c, write=True)
            job = await one(
                c,
                """UPDATE knowledge_wiki_jobs SET status='cancelled',finished_at=now(),
                owner=NULL,lease_until=NULL,target=:target WHERE id=:id AND kb_id=:kb AND status IN ('queued','running')
                RETURNING """
                + FIELDS,
                target=fingerprint(await snapshot(c, self.kid)),
                id=jid,
                kb=self.kid,
            )
            if not job:
                raise DomainError("wiki_job_not_active", 409)
            await self._audit(c, "cancel", jid, job["generation"])
            return job


async def append_revision(
    c: AsyncConnection,
    pid: UUID,
    v: int,
    title: str,
    content: str,
    author: str,
    refs: list[dict],
    valid_until: date | None = None,
) -> None:
    await execute(
        c,
        """INSERT INTO knowledge_wiki_revisions(page_id,version,title,body,author,valid_until)
            VALUES(:pid,:v,:title,:body,:actor,:until)""",
        pid=pid,
        v=v,
        title=title,
        body=content,
        actor=author,
        until=valid_until,
    )
    for ref in refs:
        await execute(
            c,
            """INSERT INTO knowledge_wiki_evidence
            (page_id,version,document_id,published_version,chunk_id,digest)
            VALUES(:pid,:v,:document_id,:published_version,:chunk_id,:digest)""",
            pid=pid,
            v=v,
            **ref,
        )
