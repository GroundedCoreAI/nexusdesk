"""Single-event-loop M1 sandbox. All changes arrive as authoritative full snapshots."""

from collections import defaultdict
from dataclasses import dataclass, replace
from hashlib import sha256
from uuid import uuid4

from .extractor import Extractor, Fact
from .ranking import rank


@dataclass(frozen=True)
class Scope:
    tenant: str
    business: str
    workspace: str
    kb: str


@dataclass(frozen=True)
class Source:
    scope: Scope
    document: str
    version: int
    chunk: str
    text: str
    readers: frozenset[str]
    published: bool = True

    @property
    def ref(self) -> "Reference":
        return Reference(
            self.scope,
            self.document,
            self.version,
            self.chunk,
            sha256(self.text.encode()).hexdigest(),
        )


@dataclass(frozen=True, order=False)
class Reference:
    scope: Scope
    document: str
    version: int
    chunk: str
    digest: str


@dataclass(frozen=True)
class Evidence:
    ref: Reference
    offset: int
    fact: Fact


@dataclass(frozen=True)
class Page:
    title: str
    evidence: tuple[Evidence, ...]
    revision: str
    conflicts: tuple[str, ...]
    note: str = ""

    @property
    def markdown(self) -> str:
        return "\n\n".join(
            [
                f"# {self.title}",
                *(f"{e.fact.quote} [{i}]" for i, e in enumerate(self.evidence, 1)),
                self.note,
            ]
        ).strip()


@dataclass(frozen=True)
class Draft:
    ticket: str
    pages: tuple[Page, ...]
    removed: tuple[str, ...]
    unresolved: tuple[str, ...]
    extracted: int


def assemble(title: str, items: tuple[Evidence, ...]) -> Page:
    claims: dict[str, set[str]] = defaultdict(set)
    for e in items:
        if e.fact.key:
            claims[e.fact.key].add(e.fact.value)
    return Page(
        title, items, uuid4().hex, tuple(sorted(k for k, v in claims.items() if len(v) > 1))
    )


class Wiki:
    """One instance per scope. Review is a trusted local operation, never an agent tool."""

    def __init__(self, scope: Scope) -> None:
        self.scope = scope
        self._sources: dict[tuple[str, str], Source] = {}
        self._pages: dict[str, Page] = {}
        self._cache: dict[tuple[Reference, str], tuple[Fact, ...]] = {}
        self._epoch = 0
        self._pending: Draft | None = None
        self._enabled = False

    def _invalidate(self) -> None:
        self._epoch += 1
        self._pending = None

    def sync(self, sources: list[Source], *, enabled: bool) -> None:
        current = {}
        for s in sources:
            if s.scope != self.scope or (s.document, s.chunk) in current:
                raise ValueError("invalid_scope_or_duplicate")
            if s.published:
                current[s.document, s.chunk] = s
        versions = {(s.document, s.version) for s in current.values()}
        if len(versions) != len({s.document for s in current.values()}):
            raise ValueError("mixed_published_versions")
        self._invalidate()
        self._enabled = enabled
        self._sources = current
        allowed = {s.ref for s in current.values()}
        self._cache = {k: v for k, v in self._cache.items() if k[0] in allowed}

    def _valid(self, page: Page, reader: str | None = None) -> bool:
        for evidence in page.evidence:
            ref = evidence.ref
            source = self._sources.get((ref.document, ref.chunk))
            if not source or source.ref != ref or not source.published:
                return False
            if reader is not None and reader not in source.readers:
                return False
        return self._enabled

    async def build(self, extractor: Extractor) -> Draft:
        if not self._enabled:
            raise ValueError("disabled")
        self._invalidate()
        epoch = self._epoch
        grouped: dict[str, list[Evidence]] = defaultdict(list)
        cache = {}
        calls = 0
        for _, s in sorted(self._sources.items()):
            key = (s.ref, extractor.fingerprint)
            facts = self._cache.get(key)
            if facts is None:
                facts = await extractor.extract(s.text)
                calls += 1
            if epoch != self._epoch:
                raise ValueError("obsolete_build")
            if not facts:
                raise ValueError("empty_extraction")
            for f in facts:
                offset = s.text.find(f.quote)
                if offset < 0 or bool(f.key) != bool(f.value) or f.value not in f.quote:
                    raise ValueError("invalid_evidence")
                grouped[f.topic].append(Evidence(s.ref, offset, f))
            cache[key] = facts
        changed = tuple(
            assemble(title, tuple(items))
            for title, items in sorted(grouped.items())
            if title not in self._pages or self._pages[title].evidence != tuple(items)
        )
        unresolved = {
            link
            for items in grouped.values()
            for e in items
            for link in e.fact.links
            if link not in grouped
        }
        self._cache = cache
        self._pending = Draft(
            uuid4().hex,
            changed,
            tuple(sorted(self._pages.keys() - grouped.keys())),
            tuple(sorted(unresolved)),
            calls,
        )
        return self._pending

    def annotate(self, title: str, revision: str, note: str) -> None:
        """Trusted reviewer only. A later rebuild must explicitly resolve edited pages."""
        page = self._pages.get(title)
        if not page or not self._valid(page) or page.revision != revision:
            raise ValueError("stale_annotation")
        self._invalidate()
        self._pages[title] = replace(page, note=note, revision=uuid4().hex)

    def approve(self, ticket: str, *, replace_notes: bool = False) -> None:
        draft = self._pending
        if not draft or ticket != draft.ticket or not self._enabled:
            raise ValueError("obsolete_review")
        affected = set(draft.removed) | {p.title for p in draft.pages}
        if not replace_notes and any(p.note for t, p in self._pages.items() if t in affected):
            raise ValueError("manual_review_required")
        updated = self._pages.copy()
        for title in draft.removed:
            updated.pop(title)
        for page in draft.pages:
            if page.conflicts or not self._valid(page):
                raise ValueError("review_blocked")
            updated[page.title] = page
        self._pages = updated
        self._invalidate()

    def read(self, reader: str, title: str, revision: str | None = None) -> Page | None:
        p = self._pages.get(title)
        if not p or not self._valid(p, reader) or (revision and p.revision != revision):
            return None
        # Remove even link labels when the target is inaccessible.
        return replace(
            p,
            evidence=tuple(
                replace(
                    e,
                    fact=e.fact.model_copy(
                        update={
                            "links": tuple(
                                x
                                for x in e.fact.links
                                if x in self._pages and self._valid(self._pages[x], reader)
                            )
                        }
                    ),
                )
                for e in p.evidence
            ),
        )

    def directory(self, reader: str) -> list[str]:
        return sorted(t for t, p in self._pages.items() if self._valid(p, reader))

    def search(self, reader: str, query: str, limit: int = 5) -> list[Page]:
        ranked = []
        for title in self.directory(reader):
            page = self.read(reader, title)
            if not page:
                continue
            aliases = " ".join(e.fact.alias for e in page.evidence)
            score, _ = rank(query, title, page.markdown, aliases)
            if score:
                ranked.append((-score, title, page))
        return [p for _, _, p in sorted(ranked)[: max(0, limit)]]
