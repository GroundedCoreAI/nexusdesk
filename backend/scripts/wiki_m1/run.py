"""Run offline against a disposable PostgreSQL database. Only transaction-local tables."""

import asyncio
import json
import sys
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from agent_platform.business_capabilities.knowledge.retrieval import Retrieval
from agent_platform.business_capabilities.knowledge.service import tokens
from agent_platform.business_capabilities.knowledge.wiki.compiler import Scope, Source, Wiki
from agent_platform.business_capabilities.knowledge.wiki.extractor import Offline
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

HERE = Path(__file__).resolve().parent
SCOPE = Scope("demo", "store", "lab", "wiki")
KB = UUID(int=1000)


def fixtures() -> tuple[list[Source], list[str]]:
    root = HERE.parents[1] / "examples/resources/official/knowledge"
    sources = []
    for name in ("star_after_sales", "star_orders"):
        for i in range(1, 11):
            path = root / name / "documents" / f"{name}-{i:02}.md"
            sources.append(
                Source(
                    SCOPE,
                    path.name,
                    1,
                    "whole",
                    path.read_text(encoding="utf8"),
                    frozenset({"eval"}),
                )
            )
    return sources, (HERE / "questions.txt").read_text(encoding="utf8").splitlines()


async def prepare(c: AsyncConnection, sources: list[Source]) -> None:
    # Same column contract and terms as the protected keyword query, no persistent changes.
    for ddl in (
        "CREATE TEMP TABLE knowledge_documents(id uuid,title text) ON COMMIT DROP",
        "CREATE TEMP TABLE knowledge_links(kb_id uuid, document_id uuid,published_version int,enabled bool) ON COMMIT DROP",
        "CREATE TEMP TABLE knowledge_chunks(id uuid,document_id uuid,version int,content text,source jsonb,terms tsvector,enabled bool) ON COMMIT DROP",
    ):
        await c.execute(text(ddl))
    for i, s in enumerate(sources, 1):
        args = {
            "id": UUID(int=i),
            "kb": KB,
            "title": s.document,
            "body": s.text,
            "terms": " ".join(tokens(s.text)),
        }
        for sql in (
            "INSERT INTO pg_temp.knowledge_documents VALUES (:id,:title)",
            "INSERT INTO pg_temp.knowledge_links VALUES (:kb,:id,1,true)",
            "INSERT INTO pg_temp.knowledge_chunks VALUES (:id,:id,1,:body,'{}',to_tsvector('simple',:terms),true)",
        ):
            await c.execute(text(sql), args)


async def compare(c: AsyncConnection, docs: list[Source], questions: list[str], out: Path) -> None:
    wiki = Wiki(SCOPE)
    wiki.sync(docs, enabled=True)
    draft = await wiki.build(Offline())
    wiki.approve(draft.ticket)  # synthetic review only on the fixed example corpus
    assert len(draft.pages) == len(docs) == 20 and len(questions) == 50
    names = {s.document: i for i, s in enumerate(docs, 1)}
    await prepare(c, docs)
    results = []
    for line in questions:
        ids, q = line.split(" ", 1)
        expected = [] if ids == "-" else list(map(int, ids.split(",")))
        start = perf_counter()
        hits = await Retrieval._protected_keyword_hits(
            c, KB, [UUID(int=i) for i in range(1, 21)], " | ".join(tokens(q)[:24]), 5, 12000
        )
        mid = perf_counter()
        pages = wiki.search("eval", q)
        end = perf_counter()
        results.append(
            {
                "query": q,
                "expected": expected,
                "rag": [h["document_id"].int for h in hits],
                "wiki": [names[e.ref.document] for p in pages for e in p.evidence],
                "rag_ms": round((mid - start) * 1000, 3),
                "wiki_ms": round((end - mid) * 1000, 3),
            }
        )
    summary = {}
    for mode in ("rag", "wiki"):
        times = [r[mode + "_ms"] for r in results]
        stats = {
            "p50_ms": median(times),
            "p95_ms": round(quantiles(times, n=20, method="inclusive")[18], 3),
        }
        for label, rows in [
            ("fact", results[:20]),
            ("cross", results[20:35]),
            ("procedure", results[35:45]),
            ("empty", results[45:]),
        ]:
            stats[label] = [
                sum(
                    set(r["expected"]) <= set(r[mode]) if r["expected"] else not r[mode]
                    for r in rows
                ),
                len(rows),
            ]
        summary[mode] = stats
    published = [wiki.read("eval", title) for title in wiki.directory("eval")]
    edges = {p.title: [link for e in p.evidence for link in e.fact.links] for p in published}
    summary["links"] = sum(map(len, edges.values()))
    summary["unresolved"] = draft.unresolved
    docs2 = [replace(docs[0], version=2, text=docs[0].text.replace("7天", "9天")), *docs[1:]]
    wiki.sync(docs2, enabled=True)
    delta = await wiki.build(Offline())
    assert delta.extracted == len(delta.pages) == 1
    summary["extractions"] = [draft.extracted, delta.extracted]
    manifest = {s.document: s.ref.digest for s in docs}
    summary["fingerprint"] = sha256(json.dumps([manifest, questions]).encode()).hexdigest()
    report = {"summary": summary, "documents": manifest, "rows": results}
    articles = ["# 星辰商城 · 离线知识目录\n\n" + "\n".join(f"- [{t}](#{t})" for t in edges)]
    for p in published:
        e = p.evidence[0]
        articles.append(
            p.markdown
            + "\n\n相关页面 · "
            + "、".join(f"[{t}](#{t})" for t in edges[p.title])
            + "\n\n反向链接 · "
            + "、".join(f"[{t}](#{t})" for t, links in edges.items() if p.title in links)
            + f"\n\n[1] {e.ref.document} · v{e.ref.version} · {e.ref.chunk} · {e.offset}\n"
        )
    await asyncio.to_thread(write_results, out, report, articles)
    print(json.dumps(summary))


def write_results(out: Path, report: dict, articles: list[str]) -> None:
    out.mkdir(exist_ok=True, parents=True)
    (out / "benchmark.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    (out / "wiki.md").write_text("\n---\n\n".join(articles), encoding="utf8")


async def run(out: Path) -> None:
    engine = create_async_engine(Settings().database_url.get_secret_value())
    try:
        if engine.url.database != "nexusdesk_wiki_m1" or engine.url.host not in {
            "localhost",
            "127.0.0.1",
        }:
            raise ValueError("Set AGENT_DATABASE_URL to a local nexusdesk_wiki_m1 database")
        docs, questions = await asyncio.to_thread(fixtures)
        async with engine.begin() as c:
            await compare(c, docs, questions, out)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run(Path(sys.argv[1])))
