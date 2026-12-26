import asyncio
from dataclasses import replace

import pytest
from langchain_core.messages import AIMessage

from agent_platform.business_capabilities.knowledge.wiki.compiler import Scope, Source, Wiki
from agent_platform.business_capabilities.knowledge.wiki.extractor import (
    Fact,
    GatewayExtractor,
    Offline,
)

pytestmark = pytest.mark.asyncio
S = Scope("tenant", "business", "space", "kb")
A = Source(S, "A", 1, "1", "# Returns\n7 days", frozenset({"a", "b"}))
B = Source(S, "B", 1, "2", "# Returns\nReceipt required", frozenset({"a"}))
C = Source(S, "C", 1, "3", "# Shipping\n再查看《Returns》", A.readers)


async def ready() -> Wiki:
    w = Wiki(S)
    w.sync([A, B, C], enabled=True)
    d = await w.build(Offline())
    assert len(d.pages) == 2 and not w.directory("a")
    w.approve(d.ticket)
    return w


async def test_acl_replay_and_retraction() -> None:
    w = await ready()
    page = w.read("a", "Returns")
    assert page and len(page.evidence) == 2
    assert w.directory("b") == ["Shipping"]
    assert not w.read("b", "Returns") and not w.search("b", "Receipt")
    assert not w.read("b", "Shipping").evidence[0].fact.links
    assert w.read("a", "Shipping").evidence[0].fact.links == ("Returns",)
    w.sync([A, replace(B, readers=frozenset()), C], enabled=True)
    assert not w.read("a", "Returns", page.revision)
    w.sync([A, C], enabled=True)
    assert not w.search("a", "Receipt")
    draft = await w.build(Offline())
    assert draft.extracted == 0 and len(draft.pages) == 1
    w.approve(draft.ticket)
    assert "Receipt" not in w.read("a", "Returns").markdown
    assert not w.read("a", "Returns", page.revision)
    assert w.read("b", "Returns")


async def test_incremental_and_disable() -> None:
    w = await ready()
    original = w.read("a", "Shipping")
    d = await w.build(Offline())
    assert not d.extracted and not d.pages
    w.sync([replace(A, version=2, text="# Policy\n14 days"), B, C], enabled=True)
    d = await w.build(Offline())
    assert d.extracted == 1 and {p.title for p in d.pages} == {"Policy", "Returns"}
    w.approve(d.ticket)
    assert w.read("a", "Shipping") == original
    w.sync([C], enabled=False)
    assert not w.search("a", "Shipping")
    with pytest.raises(ValueError, match="disabled"):
        await w.build(Offline())


async def test_stale_job_and_review() -> None:
    w = await ready()
    entered = asyncio.Event()
    resume = asyncio.Event()

    class Slow(Offline):
        fingerprint = "slow"

        async def extract(self, text: str) -> tuple[Fact, ...]:
            entered.set()
            await resume.wait()
            return await super().extract(text)

    job = asyncio.create_task(w.build(Slow()))
    await asyncio.wait_for(entered.wait(), 2)
    w.sync([C], enabled=True)
    newer = await w.build(Offline())
    assert newer.unresolved == ("Returns",)
    w.approve(newer.ticket)
    resume.set()
    with pytest.raises(ValueError, match="obsolete_build"):
        await job
    assert not w.read("a", "Returns")
    d = await w.build(Offline())
    w.sync([], enabled=True)
    with pytest.raises(ValueError, match="obsolete_review"):
        w.approve(d.ticket)


async def test_conflicting_evidence() -> None:
    class Policy(Offline):
        fingerprint = "policy"

        async def extract(self, text: str) -> tuple[Fact, ...]:
            return (Fact(topic="Terms", quote=text, key="days", value=text.split()[-2]),)

    w = Wiki(S)
    w.sync([A, replace(B, text="14 days")], enabled=True)
    d = await w.build(Policy())
    assert d.pages[0].conflicts == ("days",)
    with pytest.raises(ValueError, match="review_blocked"):
        w.approve(d.ticket)
    assert not w.directory("a")


async def test_invalid_gateway_evidence_keeps_current() -> None:
    class Fake:
        async def ainvoke(self, messages):
            return AIMessage(content='{"facts":[{"topic":"X","quote":"invented"}]}')

    w = await ready()
    with pytest.raises(ValueError, match="invalid_evidence"):
        await w.build(GatewayExtractor(Fake(), "published-1"))
    assert w.read("a", "Returns")


async def test_scope_and_unpublished() -> None:
    w = Wiki(S)
    with pytest.raises(ValueError, match="scope"):
        w.sync([replace(A, scope=replace(S, kb="else"))], enabled=True)
    w.sync([replace(A, published=False), C], enabled=True)
    d = await w.build(Offline())
    assert len(d.pages) == 1 and d.pages[0].title == "Shipping"


async def test_no_silent_note_loss() -> None:
    w = await ready()
    w.annotate("Shipping", w.read("a", "Shipping").revision, "manual")
    w.sync([A, B, replace(C, version=2)], enabled=True)
    d = await w.build(Offline())
    with pytest.raises(ValueError, match="manual_review_required"):
        w.approve(d.ticket)
    assert not w.read("a", "Shipping")
    w.approve(d.ticket, replace_notes=True)
    assert w.read("a", "Shipping")


async def test_generic_words_alone_do_not_match() -> None:
    w = await ready()
    assert w.search("a", "如何办理") == []
