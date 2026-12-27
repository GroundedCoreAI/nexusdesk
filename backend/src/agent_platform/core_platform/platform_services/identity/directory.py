"""Trusted directory snapshot ingestion and live tenant-local membership proof."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.extension_contracts import BusinessScope

DirectoryKind = Literal["ORGANIZATION", "DEPARTMENT"]


def _opaque_id(value: str) -> str:
    if "\x00" in value or not 1 <= len(value.encode("utf-8")) <= 128:
        raise ValueError("Expected a nonempty UTF-8 identifier of at most 128 bytes")
    return value


OpaqueId = Annotated[str, AfterValidator(_opaque_id)]


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


Timestamp = Annotated[AwareDatetime, AfterValidator(_utc)]


class DirectoryBinding(BaseModel):
    """Server-owned tenant/source binding used by an import adapter or consumer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tenant: OpaqueId
    namespace: OpaqueId
    stream: OpaqueId


class ScopedDirectoryBinding(DirectoryBinding):
    """Directory binding limited to an explicitly reviewed business and workspace."""

    business_id: OpaqueId
    workspace_id: OpaqueId
    max_age_seconds: int = Field(gt=0)

    @property
    def scope(self) -> BusinessScope:
        return BusinessScope(
            tenant_id=self.tenant, business_id=self.business_id, workspace_id=self.workspace_id
        )

    def binding(self) -> DirectoryBinding:
        return DirectoryBinding(tenant=self.tenant, namespace=self.namespace, stream=self.stream)


class DirectoryNode(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    external_id: OpaqueId
    kind: DirectoryKind
    parent: OpaqueId | None = None


class DirectoryMembership(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    external_id: OpaqueId
    user_id: UUID
    valid_until: Timestamp | None = None


class ReportingEdge(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    user_id: UUID
    manager_id: UUID


class DirectorySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cursor: int = Field(strict=True, ge=0, le=2**63 - 1)
    event_id: OpaqueId
    observed_at: Timestamp
    nodes: tuple[DirectoryNode, ...] = ()
    memberships: tuple[DirectoryMembership, ...] = ()
    reporting: tuple[ReportingEdge, ...] = ()

    @model_validator(mode="after")
    def validate_edges(self) -> Self:
        parents = {node.external_id: node.parent for node in self.nodes}
        membership_keys = {(member.user_id, member.external_id) for member in self.memberships}
        report_users = {edge.user_id for edge in self.reporting}
        if (
            len(parents) != len(self.nodes)
            or len(membership_keys) != len(self.memberships)
            or len(report_users) != len(self.reporting)
        ):
            raise ValueError("MEMBERSHIP_EVENT_CONFLICT")
        if (
            any(parent is not None and parent not in parents for parent in parents.values())
            or any(member.external_id not in parents for member in self.memberships)
            or any(edge.user_id == edge.manager_id for edge in self.reporting)
        ):
            raise ValueError("MEMBERSHIP_SCOPE_MISMATCH")
        visited: set[str] = set()
        for node in parents:
            path: set[str] = set()
            current: str | None = node
            while current is not None and current not in visited:
                if current in path:
                    raise ValueError("HIERARCHY_CYCLE")
                path.add(current)
                current = parents[current]
            visited.update(path)
        return self

    def digest(self) -> bytes:
        canonical = self.model_copy(
            update={
                "nodes": tuple(sorted(self.nodes, key=lambda node: node.external_id)),
                "memberships": tuple(
                    sorted(
                        self.memberships, key=lambda member: (member.user_id, member.external_id)
                    )
                ),
                "reporting": tuple(sorted(self.reporting, key=lambda edge: edge.user_id)),
            }
        )
        return sha256(canonical.model_dump_json().encode()).digest()


@dataclass(frozen=True, slots=True)
class SyncResult:
    reason: str
    cursor: int | None
    revision: int | None


@dataclass(frozen=True, slots=True)
class MembershipProof:
    reason: str
    revision: int | None
    subjects: frozenset[tuple[DirectoryKind, UUID]] = frozenset()


class DirectoryRepository:
    def __init__(
        self,
        engine: AsyncEngine,
        *,
        max_age: timedelta,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if max_age <= timedelta(0):
            raise ValueError("Directory freshness bound must be positive")
        self.engine = engine
        self.max_age = max_age
        self.clock = clock

    async def sync(
        self,
        binding: DirectoryBinding,
        payload: DirectorySnapshot | Mapping[str, object],
        *,
        authoritative_resync: bool = False,
    ) -> SyncResult:
        scope = binding.model_dump()
        try:
            snapshot = DirectorySnapshot.model_validate(payload)
        except ValidationError as exc:
            reason = "MEMBERSHIP_SCOPE_MISMATCH"
            for error in exc.errors(include_input=False):
                message = str(error.get("ctx", {}).get("error", ""))
                if message in {"HIERARCHY_CYCLE", "MEMBERSHIP_EVENT_CONFLICT"}:
                    reason = message
                    break
            async with self.engine.begin() as connection:
                return await self._record(connection, scope, reason, None)
        async with self.engine.begin() as connection:
            await connection.execute(
                text("""
                    INSERT INTO directory_sources (tenant_id, namespace, stream)
                    VALUES (:tenant, :namespace, :stream) ON CONFLICT DO NOTHING
                """),
                scope,
            )
            source = (
                (
                    await connection.execute(
                        text("""
                        SELECT * FROM directory_sources
                        WHERE tenant_id = :tenant AND namespace = :namespace FOR UPDATE
                    """),
                        scope,
                    )
                )
                .mappings()
                .one()
            )
            cursor = source["cursor"]
            if source["stream"] != binding.stream:
                return await self._record(connection, scope, "MEMBERSHIP_SCOPE_MISMATCH", cursor)
            if cursor is not None and snapshot.cursor < cursor:
                return SyncResult("REORDERED", cursor, await self._revision(connection, scope))
            digest = snapshot.digest()
            if cursor is not None and snapshot.cursor == cursor:
                if bytes(source["digest"]) == digest:
                    reason = "MEMBERSHIP_STALE" if source["quarantined"] else "DUPLICATE"
                    return SyncResult(reason, cursor, await self._revision(connection, scope))
                if not source["quarantined"]:
                    await connection.execute(
                        text("""
                            UPDATE directory_sources SET quarantined = true
                            WHERE tenant_id = :tenant AND namespace = :namespace
                        """),
                        scope,
                    )
                    await self._advance(connection, scope)
                return await self._record(connection, scope, "MEMBERSHIP_EVENT_CONFLICT", cursor)
            if (
                (source["quarantined"] and not authoritative_resync)
                or snapshot.observed_at > self.clock()
                or (cursor is not None and snapshot.observed_at < source["observed_at"])
            ):
                return await self._record(connection, scope, "MEMBERSHIP_STALE", cursor)
            if not await self._users_in_scope(connection, scope, snapshot):
                return await self._record(connection, scope, "MEMBERSHIP_SCOPE_MISMATCH", cursor)

            result = await connection.execute(
                text("""
                    SELECT external_id, id, kind FROM directory_nodes
                    WHERE tenant_id = :tenant AND namespace = :namespace
                """),
                scope,
            )
            existing = {node.external_id: (node.id, node.kind) for node in result}
            if any(
                node.external_id in existing and existing[node.external_id][1] != node.kind
                for node in snapshot.nodes
            ):
                return await self._record(connection, scope, "MEMBERSHIP_EVENT_CONFLICT", cursor)
            await self._replace_projection(
                connection, scope, snapshot, {key: row[0] for key, row in existing.items()}
            )
            await connection.execute(
                text("""
                    UPDATE directory_sources SET cursor = :cursor, digest = :digest,
                        observed_at = :observed_at, quarantined = false
                    WHERE tenant_id = :tenant AND namespace = :namespace
                """),
                scope
                | {
                    "cursor": snapshot.cursor,
                    "digest": digest,
                    "observed_at": snapshot.observed_at,
                },
            )
            await self._advance(connection, scope)
            return await self._record(connection, scope, "APPLIED", snapshot.cursor)

    @staticmethod
    async def _users_in_scope(
        connection: AsyncConnection, scope: dict[str, str], snapshot: DirectorySnapshot
    ) -> bool:
        users = {item.user_id for item in snapshot.memberships}
        users.update(
            user for edge in snapshot.reporting for user in (edge.user_id, edge.manager_id)
        )
        result = await connection.execute(
            text("""
                SELECT id FROM enterprise_users
                WHERE tenant_id = :tenant AND id = ANY(CAST(:ids AS uuid[]))
                FOR KEY SHARE
            """),
            scope | {"ids": list(users)},
        )
        return set(result.scalars()) == users

    @staticmethod
    async def _replace_projection(
        connection: AsyncConnection,
        scope: dict[str, str],
        snapshot: DirectorySnapshot,
        known: dict[str, UUID],
    ) -> None:
        node_ids = {
            node.external_id: known.get(node.external_id) or uuid4() for node in snapshot.nodes
        }
        await connection.execute(
            text("""
                UPDATE directory_nodes SET active = false
                WHERE tenant_id = :tenant AND namespace = :namespace
                    AND active AND NOT (id = ANY(CAST(:node_ids AS uuid[])))
            """),
            scope | {"node_ids": list(node_ids.values())},
        )
        if snapshot.nodes:
            await connection.execute(
                text("""
                    INSERT INTO directory_nodes
                        (tenant_id, namespace, id, external_id, kind, parent_id)
                    VALUES (:tenant, :namespace, :id, :external_id, :kind, :parent_id)
                    ON CONFLICT (tenant_id, namespace, id) DO UPDATE
                    SET parent_id = EXCLUDED.parent_id, active = true
                """),
                [
                    scope
                    | {
                        "id": node_ids[node.external_id],
                        "external_id": node.external_id,
                        "kind": node.kind,
                        "parent_id": node_ids.get(node.parent),
                    }
                    for node in snapshot.nodes
                ],
            )
        await connection.execute(
            text("""
                UPDATE directory_memberships SET removed_cursor = :cursor
                WHERE tenant_id = :tenant AND namespace = :namespace AND removed_cursor IS NULL
            """),
            scope | {"cursor": snapshot.cursor},
        )
        if snapshot.memberships:
            await connection.execute(
                text("""
                    INSERT INTO directory_memberships
                        (tenant_id, namespace, node_id, user_id, valid_until)
                    VALUES (:tenant, :namespace, :node, :user, :valid_until)
                    ON CONFLICT (tenant_id, namespace, user_id, node_id) DO UPDATE
                    SET valid_until = EXCLUDED.valid_until, removed_cursor = NULL
                """),
                [
                    scope
                    | {
                        "node": node_ids[member.external_id],
                        "user": member.user_id,
                        "valid_until": member.valid_until,
                    }
                    for member in snapshot.memberships
                ],
            )
        await connection.execute(
            text(
                "DELETE FROM directory_reporting WHERE tenant_id = :tenant AND namespace = :namespace"
            ),
            scope,
        )
        if snapshot.reporting:
            await connection.execute(
                text("""
                    INSERT INTO directory_reporting (tenant_id, namespace, user_id, manager_id)
                    VALUES (:tenant, :namespace, :user_id, :manager_id)
                """),
                [scope | edge.model_dump() for edge in snapshot.reporting],
            )

    async def membership(self, binding: DirectoryBinding, user_id: UUID) -> MembershipProof:
        """Resolve explicit live claims in one database snapshot."""
        async with self.engine.connect() as connection:
            return await self.membership_in(connection, binding, user_id)

    async def membership_in(
        self, connection: AsyncConnection, binding: DirectoryBinding, user_id: UUID
    ) -> MembershipProof:
        rows = (
            (
                await connection.execute(
                    text("""
                    SELECT s.cursor, s.observed_at, s.quarantined, r.revision,
                        u.id AS user_id, n.id AS node_id, n.kind, m.valid_until
                    FROM (SELECT CAST(:tenant AS text) AS tenant_id) AS scope
                    LEFT JOIN tenant_authorization_revisions r USING (tenant_id)
                    LEFT JOIN directory_sources s ON s.tenant_id = scope.tenant_id
                        AND s.namespace = :namespace AND s.stream = :stream
                    LEFT JOIN enterprise_users u ON u.tenant_id = scope.tenant_id
                        AND u.id = :user_id AND u.enabled
                    LEFT JOIN directory_memberships m ON m.tenant_id = s.tenant_id
                        AND m.namespace = s.namespace AND m.user_id = u.id
                        AND m.removed_cursor IS NULL
                        AND (m.valid_until IS NULL OR m.valid_until > :now)
                    LEFT JOIN directory_nodes n ON n.tenant_id = m.tenant_id
                        AND n.namespace = m.namespace AND n.id = m.node_id AND n.active
                """),
                    binding.model_dump() | {"user_id": user_id, "now": self.clock()},
                )
            )
            .mappings()
            .all()
        )
        source = rows[0]
        now = self.clock()
        if (
            source["cursor"] is None
            or source["quarantined"]
            or source["observed_at"] > now
            or now - source["observed_at"] > self.max_age
        ):
            return MembershipProof("MEMBERSHIP_STALE", source["revision"])
        if source["user_id"] is None:
            return MembershipProof("MEMBERSHIP_SCOPE_MISMATCH", source["revision"])
        subjects = frozenset(
            (row["kind"], row["node_id"])
            for row in rows
            if row["node_id"] and (row["valid_until"] is None or row["valid_until"] > now)
        )
        return MembershipProof("READY", source["revision"], subjects)

    @staticmethod
    async def _revision(connection: AsyncConnection, scope: dict[str, str]) -> int | None:
        return (
            await connection.execute(
                text(
                    "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id = :tenant"
                ),
                scope,
            )
        ).scalar_one_or_none()

    @staticmethod
    async def _advance(connection: AsyncConnection, scope: dict[str, str]) -> None:
        await connection.execute(
            text("""
                INSERT INTO tenant_authorization_revisions (tenant_id, revision)
                VALUES (:tenant, 1)
                ON CONFLICT (tenant_id) DO UPDATE
                SET revision = tenant_authorization_revisions.revision + 1
            """),
            scope,
        )

    async def _record(
        self, connection: AsyncConnection, scope: dict[str, str], reason: str, cursor: int | None
    ) -> SyncResult:
        revision = await self._revision(connection, scope)
        # Phase 4 consumes exact source attribution through an optional schema
        # trigger. A transaction-local value also works on pre-governance schemas.
        await connection.execute(
            text("SELECT set_config('nexusdesk.directory_audit_stream', :stream, true)"),
            {"stream": scope["stream"]},
        )
        await connection.execute(
            text("""
                INSERT INTO directory_sync_audit (tenant_id, namespace, cursor, reason, revision)
                VALUES (:tenant, :namespace, :cursor, :reason, :revision)
            """),
            scope | {"reason": reason, "cursor": cursor, "revision": revision},
        )
        return SyncResult(reason, cursor, revision)
