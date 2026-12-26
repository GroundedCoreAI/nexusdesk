"""Local retrieval benchmark. Only the fixed, non-ACL demo library may be copied."""

import asyncio
import csv
import hashlib
import json
import os
import sys
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.business_capabilities.knowledge.acl_legacy import (
    LEGACY_DOCUMENT,
    LEGACY_LIBRARY,
)
from agent_platform.business_capabilities.knowledge.wiki.worker import WikiWorker

MODES = ("rag", "wiki", "fusion")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def local(key, db):
    url = make_url(os.environ[key])
    if url.database != db or url.host not in {"127.0.0.1", "localhost"} or url.query:
        raise ValueError("Local demo and isolated test databases only")
    return url


async def snapshot(engine, kb):
    async with engine.begin() as c:
        await c.execute(text("SET TRANSACTION READ ONLY"))
        rows = (
            (
                await c.execute(
                    text(
                        """
        SELECT d.title,v.content,v.chunking,v.version,
          array_agg(ch.content ORDER BY ch.ordinal) AS chunks, array_agg(ch.terms::text ORDER BY ch.ordinal) AS terms
        FROM knowledge_bases k JOIN knowledge_links l ON l.kb_id=k.id
        JOIN knowledge_documents d ON d.id=l.document_id AND d.tenant_id=k.tenant_id
          AND d.workspace_id=k.workspace_id AND d.business_id=k.business_id
        JOIN knowledge_versions v ON v.document_id=d.id AND v.version=l.published_version
        JOIN knowledge_chunks ch ON ch.document_id=d.id AND ch.version=v.version
        WHERE k.id=:kb AND k.enabled AND l.enabled AND d.enabled AND ch.enabled
          AND d.processing<>'deleted' """
                        + LEGACY_LIBRARY
                        + LEGACY_DOCUMENT
                        + """
        GROUP BY d.id,v.document_id,v.version ORDER BY d.title"""
                    ),
                    {"kb": kb},
                )
            )
            .mappings()
            .all()
        )
    if (
        len(rows) != 10
        or len({r["title"] for r in rows}) != 10
        or any(
            "星辰数码商城虚构演示手册" not in r["content"] or r["chunking"]["strategy"] != "hybrid"
            for r in rows
        )
    ):
        raise ValueError("Unexpected demo corpus")
    return rows


def cases(path, docs):
    corpus = {d["title"]: d["content"] for d in docs}
    result = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), 1):
            q, answer, names, phrases = (
                row[k].strip() for k in ("问题", "期望答案", "期望来源", "证据短语")
            )
            titles = names.split("|") if names else []
            evidence = phrases.split("|") if phrases else []
            if (
                not q
                or not answer
                or len(q) > 500
                or (answer == "无依据") != (not titles)
                or len(titles) != len(evidence)
                or any(
                    not p or p not in corpus.get(t, "")
                    for t, p in zip(titles, evidence, strict=True)
                )
            ):
                raise ValueError(f"Invalid case or missing source phrase at row {i + 1}")
            result.append({"query": q, "answer": answer, "titles": titles, "phrases": evidence})
    if not result or len({r["query"] for r in result}) != len(result):
        raise ValueError("Empty or duplicate questions")
    return result


def fusion(*channels):
    # One representative excerpt per document, chosen by best rank, RAG first on ties.
    scores = {}
    best = {}
    for hits in channels:
        seen = set()
        for rank, h in enumerate(hits, 1):
            name = h["title"]
            if name in seen:
                continue
            seen.add(name)
            scores[name] = scores.get(name, 0) + 1 / (60 + rank)
            if name not in best or rank < best[name][0]:
                best[name] = (rank, h)
    return [best[n][1] for n in sorted(scores, key=lambda n: (-scores[n], n))[:5]]


def grade(case, hits):
    titles = case["titles"]
    if not titles:
        return {"empty": not hits}
    pairs = list(zip(titles, case["phrases"], strict=True))

    def supports(h):
        return any(h["title"] == t and p in h["excerpt"] for t, p in pairs)

    return {
        "first": bool(hits and supports(hits[0])),
        "source": set(titles) <= {h["title"] for h in hits},
        "evidence": all(any(h["title"] == t and p in h["excerpt"] for h in hits) for t, p in pairs),
        "relevant": sum(map(supports, hits)),
        "returned": len(hits),
    }


def stats(rows, mode):
    times = [r[mode]["ms"] for r in rows]
    pos = [r[mode]["grade"] for r in rows if r["titles"]]
    neg = [r[mode]["grade"] for r in rows if not r["titles"]]
    cross = [r[mode]["grade"] for r in rows if len(set(r["titles"])) > 1]
    return dict(
        n=len(pos),
        cross_n=len(cross),
        negative_n=len(neg),
        **{
            k: sum(g[k] for g in pos)
            for k in ("first", "source", "evidence", "relevant", "returned")
        },
        cross=sum(g["evidence"] for g in cross),
        empty=sum(g["empty"] for g in neg),
        p50=round(median(times), 2),
        p95=round(quantiles(times, n=20, method="inclusive")[18], 2) if len(times) > 1 else None,
        calls=2 if mode == "fusion" else 1,
        mean_chars=round(sum(len(h["excerpt"]) for r in rows for h in r[mode]["hits"]) / len(rows)),
    )


def check(resp):
    resp.raise_for_status()
    return resp.json()


async def run(path):
    local("TEST_DATABASE_URL", "nexusdesk_wiki_m1")
    if local("AGENT_DATABASE_URL", "nexusdesk_wiki_m1") != make_url(
        os.environ["TEST_DATABASE_URL"]
    ):
        raise ValueError("Test URL mismatch")
    engine = create_async_engine(local("WIKI_DEMO_URL", "agent_platform"))
    try:
        docs = await snapshot(engine, os.environ["WIKI_DEMO_KB_ID"])
    finally:
        await engine.dispose()
    rows = cases(path, docs)
    sys.path.insert(0, str(Path("tests").resolve()))
    from test_platform_postgres import _platform_session

    async with _platform_session() as (client, runtime, settings):
        api = "/api/v1/knowledge-bases"
        root = "/api/v1/knowledge-workspace"
        kb = check(await client.post(api, json={"name": "M7 isolated demo"}))["id"]
        library = root + "/libraries/" + kb
        wiki = library + "/wiki"
        names = {}
        for d in docs:
            doc = check(
                await client.post(
                    f"{api}/{kb}/documents",
                    json={k: d[k] for k in ("title", "content", "chunking")},
                )
            )
            names[doc["id"]] = d["title"]
        # Preserve the published boundaries and keyword index, even if the importer changed.
        async with runtime.groups.business.knowledge_workspace.engine.begin() as c:
            if c.engine.url.database != "nexusdesk_wiki_m1":
                raise ValueError("Unexpected target")
            for did, d in zip(names, docs, strict=True):
                await c.execute(
                    text("""DELETE FROM knowledge_chunks WHERE document_id=:did
                    AND version=1 AND EXISTS(SELECT 1 FROM knowledge_documents WHERE id=:did AND kb_id=:kb AND tenant_id=:tenant)"""),
                    {"did": did, "kb": kb, "tenant": settings.tenant_id},
                )
                await c.execute(
                    text("""INSERT INTO knowledge_chunks(id,document_id,version,ordinal,content,terms)
                    VALUES(gen_random_uuid(),:did,1,:n,:body,CAST(:terms AS tsvector))"""),
                    [
                        {"did": did, "n": n, "body": body, "terms": d["terms"][n]}
                        for n, body in enumerate(d["chunks"])
                    ],
                )
        check(await client.post(library + "/publish"))
        workspace = runtime.groups.business.knowledge_workspace
        while await workspace.run_next(settings.tenant_id):
            pass
        clone = await snapshot(workspace.engine, kb)
        if [(r["title"], r["chunks"], r["terms"]) for r in docs] != [
            (r["title"], r["chunks"], r["terms"]) for r in clone
        ]:
            raise ValueError("Published chunks differ")
        check(await client.put(wiki, json={"generation": 0, "enabled": True}))
        await WikiWorker(workspace.engine).run_next(settings.tenant_id)
        drafts = check(await client.get(wiki + "/drafts"))
        if len(drafts) != 10:
            raise ValueError(f"Unexpected page count {len(drafts)}")
        for d in drafts:
            check(
                await client.post(
                    wiki + "/pages/" + d["id"] + "/publish",
                    json={"generation": 1, "expected_version": 1},
                )
            )

        async def search(mode, q):
            if mode == "fusion":
                return fusion(*await asyncio.gather(search("rag", q), search("wiki", q)))
            iswiki = mode == "wiki"
            payload = {} if iswiki else {"kb_ids": [kb], "mode": "keyword", "rerank": False}
            hits = check(
                await client.post(
                    (wiki if iswiki else root) + "/search", json={"query": q, **payload}
                )
            )["items"][:5]
            result = []
            for h in hits:
                sources = {names[s["document_id"]] for s in (h["sources"] if iswiki else [h])}
                if len(sources) != 1:
                    raise ValueError("Requires single-document demo pages")
                result.append({"title": sources.pop(), "excerpt": h["excerpt"], "channel": mode})
            return result

        for mode in MODES:
            await search(mode, "预热")
        for i, row in enumerate(rows):
            offset = i % 3
            for mode in MODES[offset:] + MODES[:offset]:
                start = perf_counter()
                hits = await search(mode, row["query"])
                row[mode] = {
                    "ms": round(1000 * (perf_counter() - start), 2),
                    "hits": hits,
                    "grade": grade(row, hits),
                }
    return {
        "summary": {m: stats(rows, m) for m in MODES},
        "questions_sha256": digest(path.read_text(encoding="utf-8-sig")),
        "corpus": {
            d["title"]: {"version": d["version"], "chunks": [digest(c) for c in d["chunks"]]}
            for d in docs
        },
        "rows": rows,
    }


if __name__ == "__main__":
    report = asyncio.run(run(Path(sys.argv[1])))
    Path(sys.argv[2]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(report["summary"])
