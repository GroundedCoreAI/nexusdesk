"""Event memory retrieval: one interface, pgvector and TSVECTOR implementations.

The store is probed once at startup (``build_memory_store``): vector mode
requires the pgvector-created ``memory_items.embedding`` column *and* a
deployment-level embedding profile that resolves to an ``embed`` operation
with dimension 1536 (the migration column width). Any gap degrades to the
TSVECTOR keyword implementation with a warning — that degradation is the
P3-DP-05 "rejection" form: there is no binding-time validation entry point
for a deployment-level setting.

Both implementations share the same filtering (tenant + customer + active +
type='event'), the same ranking contract (``relevance * decay``) and the same
module-level :func:`decay_factor`, so the two modes order identically given
equal relevance. Decay only reorders — it never filters rows out (P3-UT-05).
"""

import logging
import math
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Protocol, TypedDict
from uuid import UUID

from agent_platform.core_platform.platform_services.model_gateway.contracts import EmbedRequest
from agent_platform.core_platform.platform_services.persistence.store import many, one
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resource_scope_clause,
)

logger = logging.getLogger(__name__)

# Migration 0036 creates memory_items.embedding as vector(1536); a configured
# embedding profile must match that width exactly.
EMBEDDING_DIMENSION = 1536

# Phase 7 telemetry seam: search() stamps the per-call retrieval mode here
# ("vector" / "text" / "keyword_fallback") and the memory_search tool emitter
# reads it in the same task right after search() returns. A contextvar (not
# an instance attribute) keeps a store shared across concurrent runs
# race-safe: each asyncio task sees only its own call's stamp. Every search()
# entry re-stamps, so a stale value from an earlier call in the same task
# never bleeds into a later one.
current_search_mode: ContextVar[str | None] = ContextVar("memory_search_mode", default=None)


class MemoryStoreConfigurationError(RuntimeError):
    """The schema promises vector search but the deployment cannot serve it.

    Raised at startup instead of degrading to keyword mode: a store that
    silently answers worse results than its schema advertises is a fault no
    operator would ever see in a dashboard.
    """


class MemoryHit(TypedDict):
    id: UUID
    content: str
    key: str
    updated_at: datetime
    score: float


class MemoryStore(Protocol):
    def available(self) -> str: ...  # 'vector' | 'text'

    async def embed_and_save(self, item_id: UUID, text: str) -> bool:
        """Embed one item; returns True when the embedding was written.

        False marks a per-item failure (the row keeps ``embedding_failed``
        for the worker's retry pass). The worker's maintenance audit counts
        actual retry outcomes from this return value.
        """
        ...

    async def search(
        self, tenant_id: str, customer_id: UUID, query: str, limit: int
    ) -> list[MemoryHit]: ...

    async def delete_customer(self, customer_id: UUID) -> None:
        """Drop one customer's out-of-band index data (R16, interface first).

        Both current implementations are no-ops: pgvector embeddings live on
        the item row and disappear with it, keyword mode has no side data. A
        future Milvus store deletes the customer's collection rows here.
        """
        ...


def decay_factor(last_referenced_at: datetime, half_life_days: int, now: datetime) -> float:
    """Exponential ranking decay, exp(-ln2 * age / half_life) (P3-UT-04).

    Based on ``last_referenced_at`` rather than ``created_at`` so frequently
    referenced old events keep their rank. The factor is exactly 0.5 at one
    half-life and asymptotically approaches 0 but never reaches it: decay
    reorders, it never hides (P3-UT-05). Naive datetimes are read as UTC.
    """
    if last_referenced_at.tzinfo is None:
        last_referenced_at = last_referenced_at.replace(tzinfo=UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    age = max(0.0, (now - last_referenced_at).total_seconds())
    return math.exp(-math.log(2) * age / (half_life_days * 86400))


def rank_hits(rows, half_life_days, limit) -> list[MemoryHit]:
    """Apply the shared decay to raw relevance rows and keep the top ``limit``.

    ``rows`` carry ``id``/``content``/``key``/``updated_at``/
    ``last_referenced_at``/``relevance``. Ranking lives in Python so both
    stores literally share :func:`decay_factor`; the candidate set is one
    customer's active events, which the TTL scan keeps small. The ``id`` rides
    along for Phase 4 reference reinforcement (R11) — it is internal only and
    never reaches the model-facing tool output.
    """
    now = datetime.now(UTC)
    hits = [
        MemoryHit(
            # .get keeps legacy unit-test rows (built without an id) working;
            # both real SELECTs always provide it.
            id=row.get("id"),
            content=row["content"],
            key=row["key"],
            updated_at=row["updated_at"],
            score=float(row["relevance"])
            * decay_factor(row["last_referenced_at"], half_life_days, now),
        )
        for row in rows
    ]
    hits.sort(key=lambda hit: hit["score"], reverse=True)
    return hits[:limit]


def escape_like(query: str) -> str:
    """Escape ILIKE wildcards so a user query stays literal."""
    return query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# Shared filter: one tenant, one customer, active event items only. This is
# the P0 tenant/customer isolation boundary for every search path.
_TEXT_MATCH = """SELECT id,key,content,updated_at,last_referenced_at,
    ts_rank(content_tsv, plainto_tsquery('simple', :q)) AS relevance
    FROM memory_items
    WHERE tenant_id=:t AND customer_id=:c AND status='active' AND type='event'
    AND (content_tsv @@ plainto_tsquery('simple', :q)
        OR content ILIKE '%'||:pattern||'%' ESCAPE '\\')"""


class BaseStore:
    """Shared clamping and keyword fallback for both implementations."""

    def __init__(self, engine, settings):
        self.engine, self.settings = engine, settings

    async def delete_customer(self, customer_id: UUID) -> None:
        """No-op on both current stores (R16): pgvector embeddings live on the
        item row and disappear with it; keyword mode keeps no side data."""

    def _limit(self, limit) -> int:
        return max(1, min(int(limit), self.settings.memory_search_limit_max))

    async def _text_rows(self, c, tenant_id, customer_id, query):
        # The ILIKE arm backstops Chinese recall: 'simple' does not segment,
        # so a pure tsvector match would miss almost everything (R9).
        return await many(
            c,
            _TEXT_MATCH + resource_scope_clause()[0],
            t=tenant_id,
            c=customer_id,
            q=query,
            pattern=escape_like(query),
            **resource_scope_clause()[1],
        )

    async def _text_search(self, tenant_id, customer_id, query, limit) -> list[MemoryHit]:
        async with self.engine.connect() as c:
            rows = await self._text_rows(c, tenant_id, customer_id, query)
        return rank_hits(rows, self.settings.memory_search_half_life_days, limit)


class TsVectorStore(BaseStore):
    """Keyword fallback: tsvector match with an ILIKE arm for Chinese recall."""

    def available(self) -> str:
        return "text"

    async def embed_and_save(self, item_id: UUID, text: str) -> bool:
        """Keyword mode keeps no embeddings; nothing to write, never failed."""
        return True

    async def search(self, tenant_id, customer_id, query, limit) -> list[MemoryHit]:
        current_search_mode.set("text")
        return await self._text_search(tenant_id, customer_id, query, self._limit(limit))


class PgVectorStore(BaseStore):
    """pgvector cosine search over event embeddings produced via the gateway."""

    def __init__(self, engine, gateway, settings):
        super().__init__(engine, settings)
        self.gateway = gateway

    def available(self) -> str:
        return "vector"

    async def _embed(self, item_id, text):
        result = await self.gateway.invoke(
            self.settings.tenant_id,
            self.settings.memory_embedding_profile_id,
            self.settings.memory_embedding_profile_version,
            EmbedRequest(inputs=[{"id": str(item_id), "text": text}]),
            actor="memory",
        )
        return result["payload"]["vectors"][0]["vector"]

    async def embed_and_save(self, item_id: UUID, text: str) -> bool:
        """Embed one item's content; failures mark the row, never raise.

        A failed embedding leaves the row fully functional for keyword search
        and the worker's daily retry pass clears ``embedding_failed`` once a
        later attempt succeeds. Returns True when the vector was written,
        False when the item was marked for retry.
        """
        try:
            vector = await self._embed(item_id, text)
        except Exception:  # noqa: BLE001 - per-item degradation, never task failure
            logger.warning("Embedding failed for memory item %s; marked for retry", item_id)
            scope_sql, scope_params = resource_scope_clause()
            async with self.engine.begin() as c:
                await one(
                    c,
                    """UPDATE memory_items SET embedding_failed=true
                    WHERE id=:id AND tenant_id=:t"""
                    + scope_sql
                    + " RETURNING id",
                    id=item_id,
                    t=self.settings.tenant_id,
                    **scope_params,
                )
            return False
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            await one(
                c,
                """UPDATE memory_items SET embedding=CAST(:v AS vector),embedding_failed=false
                WHERE id=:id AND tenant_id=:t"""
                + scope_sql
                + " RETURNING id",
                id=item_id,
                t=self.settings.tenant_id,
                v="[" + ",".join(repr(float(x)) for x in vector) + "]",
                **scope_params,
            )
        return True

    async def search(self, tenant_id, customer_id, query, limit) -> list[MemoryHit]:
        current_search_mode.set("vector")
        limit = self._limit(limit)
        try:
            vector = await self._embed("query", query)
        except Exception:  # noqa: BLE001 - degrade to keyword search, stay useful
            logger.warning(
                "Query embedding failed; memory_search falling back to keyword mode",
            )
            current_search_mode.set("keyword_fallback")
            return await self._text_search(tenant_id, customer_id, query, limit)
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.connect() as c:
            rows = await many(
                c,
                """SELECT id,key,content,updated_at,last_referenced_at,
                1 - (embedding <=> CAST(:v AS vector)) AS relevance
                FROM memory_items
                WHERE tenant_id=:t AND customer_id=:c AND status='active' AND type='event'
                AND embedding IS NOT NULL"""
                + scope_sql,
                t=tenant_id,
                c=customer_id,
                v="[" + ",".join(repr(float(x)) for x in vector) + "]",
                **scope_params,
            )
        return rank_hits(rows, self.settings.memory_search_half_life_days, limit)


async def _has_vector_column(engine) -> bool:
    """Whether migration 0036's pgvector probe block created the column."""
    async with engine.connect() as c:
        return bool(
            await one(
                c,
                """SELECT 1 FROM information_schema.columns
                WHERE table_name='memory_items' AND column_name='embedding'""",
            )
        )


async def _has_vector_extension(engine) -> bool:
    """Whether the vector extension itself is installed in this database."""
    async with engine.connect() as c:
        return bool(await one(c, "SELECT 1 FROM pg_extension WHERE extname='vector'"))


async def _embedding_ready(gateway, settings):
    """Check the deployment-level embedding profile (auto mode probe)."""
    profile_id = settings.memory_embedding_profile_id
    version = settings.memory_embedding_profile_version
    if not profile_id or not version:
        # Unreachable through build_memory_store, which serves keyword mode
        # before it gets here; kept so a direct caller gets a reason instead of
        # a TypeError.
        return False, "no memory_embedding_profile configured"
    try:
        snapshot = await gateway.catalog.resolve(settings.tenant_id, profile_id, version)
    except Exception as exc:  # noqa: BLE001 - any resolution failure degrades
        return False, f"embedding profile does not resolve ({getattr(exc, 'code', exc)})"
    if snapshot["spec"]["operation"] != "embed":
        return False, "configured profile is not an embed operation"
    bad = [
        route["model"]["embedding_dimension"]
        for route in snapshot["routes"]
        if route["model"]["embedding_dimension"] != EMBEDDING_DIMENSION
    ]
    if bad:
        return False, f"embedding dimension {bad[0]} != {EMBEDDING_DIMENSION}"
    return True, ""


async def build_memory_store(engine, gateway, settings) -> MemoryStore:
    """Pick the implementation from the schema and the bound profile.

    ``memory_items.embedding`` is a schema fact: every migration to head lands
    the column, so its presence says the schema is current, not that this
    deployment serves vectors. What turns vector search on is an embedding
    profile bound in settings: no profile means the deployment never asked for
    vectors and keyword mode is the honest answer.

    A profile that is bound but unusable (does not resolve, is not an ``embed``
    operation, or routes a wrong dimension) is a configuration fault, so it
    raises and fails startup instead of quietly answering keyword results while
    every operator believes vectors are in use. The keyword lane also serves
    schemas that never had the column, plus the half-migrated case below, which
    logs at error level because it silently loses recall.

    One exception, and it is an outage rather than a choice: if the schema
    cannot be read at all (database not reachable yet), the probe serves the
    keyword store and logs at error level with the traceback. The lifespan
    deliberately tolerates a database that is not up yet elsewhere, and inventing
    a vector store without a probe would be worse; the next start re-probes, so
    the outage is never mistaken for a supported mode.
    """
    try:
        has_column = await _has_vector_column(engine)
    except Exception:
        logger.exception(
            "Memory schema probe failed; serving keyword mode until the database "
            "is reachable (this is an outage, not a configuration choice)"
        )
        return TsVectorStore(engine, settings)
    if not has_column:
        try:
            half_migrated = await _has_vector_extension(engine)
        except Exception:
            logger.exception(
                "Memory vector extension probe failed; serving keyword mode until "
                "the database is reachable"
            )
            return TsVectorStore(engine, settings)
        if half_migrated:
            # R16: the manual enable steps were only half done - the extension
            # is installed but the column/index DDL never ran. Vector mode would
            # fail on every query, so keyword mode is the only mode this schema
            # can serve; the error line points at the missing DDL.
            logger.error(
                "vector extension is installed but memory_items.embedding is "
                "missing (manual enable steps incomplete); serving keyword mode - "
                "run the idempotent DDL documented in deploy/README.md"
            )
        return TsVectorStore(engine, settings)
    if not settings.memory_embedding_profile_id or not settings.memory_embedding_profile_version:
        # Column present, no profile bound: the deployment upgraded its schema
        # but never turned vectors on. Keyword mode loses nothing it ever had.
        logger.info(
            "memory_items.embedding exists but no embedding profile is bound; "
            "serving keyword mode"
        )
        return TsVectorStore(engine, settings)
    ready, reason = await _embedding_ready(gateway, settings)
    if not ready:
        raise MemoryStoreConfigurationError(
            f"memory vector search is configured but unusable: {reason}. "
            "Fix the embedding profile (dimension 1536) or unbind it to run "
            "keyword mode."
        )
    return PgVectorStore(engine, gateway, settings)
