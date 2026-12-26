"""Employee retrieval over published pages. Model arguments never choose a strategy."""

from agent_platform.core_platform.platform_services.persistence.store import DomainError, many

from ..retrieval import LibrarySettings, SearchInput
from .schemas import Citation
from .service import WikiService


def merge(ranked, limit, budget):
    # Rank each channel independently; raw lexical, vector and page scores are not comparable.
    candidates = {}
    for channel in ranked:
        for pos, hit in enumerate(channel, 1):
            key = (hit.get("page_id"), hit["chunk_id"])
            if key not in candidates:
                candidates[key] = {**hit, "rank_score": 0.0}
            item = candidates[key]
            item["rank_score"] += 1 / (60 + pos)
            item["knowledge_base_ids"] = list(
                dict.fromkeys(item["knowledge_base_ids"] + hit["knowledge_base_ids"])
            )
    selected = []
    for item in sorted(candidates.values(), key=lambda x: -x["rank_score"]):
        if len(item["excerpt"]) > budget:
            continue
        selected.append(item)
        budget -= len(item["excerpt"])
        if len(selected) >= limit:
            break
    return selected


async def page_hits(run, kid, query):
    service = WikiService(run.workspace, run.reads, run.principal, kid)
    if not (await service.settings())["enabled"]:
        return []
    hits = await service.search(query)
    results = []
    for hit in hits:
        refs = [Citation.model_validate(ref) for ref in hit["sources"]]
        results.append(
            {
                "page_id": hit["chunk_id"],
                "page_version": hit["version"],
                "document_id": refs[0].document_id,
                "chunk_id": refs[0].chunk_id,
                "version": refs[0].published_version,
                "title": hit["title"],
                "excerpt": hit["excerpt"],
                "knowledge_base_ids": [str(kid)],
                "evidence": refs,
            }
        )
    return results


async def employee_hits(run, query):
    if not run.strategies:
        return (
            await run.retrieval.search_for_principal(
                run.principal, SearchInput(query=query, kb_ids=list(run.libraries)), run.reads
            )
        )["items"], []
    async with run.reads.engine.connect() as c:
        rows = await many(
            c,
            """SELECT id,published_settings FROM knowledge_bases
           WHERE tenant_id=:t AND workspace_id=:w AND business_id=:b AND enabled AND id=ANY(CAST(:ids AS uuid[]))""",
            t=run.principal.tenant,
            w=run.principal.workspace_id,
            b=run.principal.business_id,
            ids=list(run.libraries),
        )
    if len(rows) != len(run.libraries):
        raise DomainError("ACL_DENY", 403)
    profiles = [LibrarySettings.model_validate(r["published_settings"]) for r in rows]
    ranked = []
    routes = []
    for kid in run.libraries:
        mode = run.strategies.get(str(kid), "rag")
        if mode not in {"rag", "wiki", "hybrid", "wiki_fallback"}:
            raise DomainError("ACL_DENY", 403)
        pages = await page_hits(run, kid, query) if mode != "rag" else []
        if pages:
            ranked.append(pages)
        use_rag = mode in {"hybrid", "rag"} or (mode == "wiki_fallback" and not pages)
        routes.append({"kb_id": str(kid), "strategy": mode, "wiki": mode != "rag", "rag": use_rag})
        if use_rag:
            result = await run.retrieval.search_for_principal(
                run.principal, SearchInput(query=query, kb_ids=[kid]), run.reads
            )
            ranked.append(result["items"])
    return merge(
        ranked, min(p.top_k for p in profiles), min(p.context_chars for p in profiles)
    ), routes


async def verify_pages(connection, sources):
    """A withdrawn or edited publication must not survive in conversation history."""
    groups = {}
    for s in sources:
        if s.page_id:
            groups.setdefault((s.kb_id, s.page_id, s.page_version), set()).add(
                (s.document_id, s.chunk_id, s.version)
            )
    for (kid, pid, version), expected in groups.items():
        rows = await many(
            connection,
            """SELECT e.document_id,e.chunk_id,e.published_version,
            encode(sha256(convert_to(ch.content,'UTF8')),'hex')=e.digest AS valid FROM knowledge_wiki_pages p
          JOIN knowledge_wiki_settings s ON s.kb_id=p.kb_id AND s.enabled
          JOIN knowledge_wiki_revisions r ON r.page_id=p.id AND r.version=p.published
          JOIN knowledge_wiki_evidence e ON e.page_id=p.id AND e.version=p.published
          JOIN knowledge_chunks ch ON ch.id=e.chunk_id AND ch.document_id=e.document_id AND ch.version=e.published_version
          WHERE p.id=:pid AND p.kb_id=:kid AND p.published=:v
          AND (r.valid_until IS NULL OR r.valid_until>=(clock_timestamp() AT TIME ZONE 'UTC')::date)

          FOR SHARE OF p,s,r,e,ch""",
            pid=pid,
            kid=kid,
            v=version,
        )
        if (
            not all(r["valid"] for r in rows)
            or {(r["document_id"], r["chunk_id"], r["published_version"]) for r in rows} != expected
        ):
            raise DomainError("ACL_REPLAY_UNVERIFIED", 403)
