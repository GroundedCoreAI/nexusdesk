"""Offline, isolated RAG vs Wiki HTTP evaluation. Run from backend; never calls synthesis."""

import asyncio
import json
import os
import sys
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter

from run import fixtures
from sqlalchemy.engine import make_url


def check(response):
    response.raise_for_status()
    return response.json()


async def run() -> dict:
    url = make_url(os.environ["TEST_DATABASE_URL"])
    if url.database != "nexusdesk_wiki_m1" or url.host not in {"localhost", "127.0.0.1"}:
        raise ValueError("Requires the isolated local M1 database")
    sys.path.insert(0, str(Path("tests").resolve()))
    from test_platform_postgres import _platform_session

    from agent_platform.business_capabilities.knowledge.wiki.worker import WikiWorker

    docs, questions = await asyncio.to_thread(fixtures)
    async with _platform_session() as (client, runtime, settings):
        root = "/api/v1/knowledge-workspace"
        kb = check(await client.post("/api/v1/knowledge-bases", json={"name": "M5 fixed corpus"}))[
            "id"
        ]
        library = f"{root}/libraries/{kb}"
        wiki = library + "/wiki"
        docids = {}
        for i, s in enumerate(docs, 1):
            doc = check(
                await client.post(
                    f"/api/v1/knowledge-bases/{kb}/documents",
                    json={"title": s.document, "content": s.text},
                )
            )
            docids[doc["id"]] = i
        check(await client.post(library + "/publish"))
        workspace = runtime.groups.business.knowledge_workspace
        while await workspace.run_next(settings.tenant_id):
            pass
        check(await client.put(wiki, json={"generation": 0, "enabled": True}))
        await WikiWorker(workspace.engine).run_next(settings.tenant_id)
        drafts = check(await client.get(wiki + "/drafts"))
        assert len(drafts) == 20
        for d in drafts:
            check(
                await client.post(
                    wiki + "/pages/" + d["id"] + "/publish",
                    json={"generation": 1, "expected_version": 1},
                )
            )
        results = []
        for line in questions:
            ids, q = line.split(" ", 1)
            row = {"query": q, "expected": [] if ids == "-" else list(map(int, ids.split(",")))}
            for mode, path, payload in (
                ("rag", root + "/search", {"kb_ids": [kb], "mode": "keyword"}),
                ("wiki", wiki + "/search", {}),
            ):
                start = perf_counter()
                hits = check(await client.post(path, json={"query": q, **payload}))["items"][:5]
                row[mode + "_ms"] = round((perf_counter() - start) * 1000, 2)
                row[mode] = list(
                    dict.fromkeys(
                        docids[r["document_id"]]
                        for h in hits
                        for r in (h["sources"] if mode == "wiki" else [h])
                    )
                )
            results.append(row)
    summary = {}
    for mode in ("rag", "wiki"):
        times = [r[mode + "_ms"] for r in results]
        stats = {
            "p50_ms": median(times),
            "p95_ms": round(quantiles(times, n=20, method="inclusive")[18], 2),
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
    return {
        "summary": summary,
        "documents": {s.document: s.ref.digest for s in docs},
        "rows": results,
    }


if __name__ == "__main__":
    report = asyncio.run(run())
    Path(sys.argv[1]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(report["summary"])
