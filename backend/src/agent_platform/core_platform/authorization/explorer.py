"""Scope-bound decision discovery and metadata-only export."""

import csv
import io
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.authorization.governance import (
    GovernanceOperation,
    accept_discovery,
    audit_operation,
    require_operator,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many, one
from agent_platform.extension_contracts import BusinessScope

_UNAVAILABLE = "AUDIT_NOT_AVAILABLE"
_WHERE = """
    tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
    AND created_at>:cutoff AND created_at<=:now
    AND (CAST(:correlation AS uuid) IS NULL OR correlation_id=:correlation)
"""


class ExplorerQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=50, ge=1, le=100)
    cursor: UUID | None = None
    correlation_id: UUID | None = None


class DecisionMetadata(BaseModel):
    correlation_id: UUID
    created_at: datetime
    resource_type: str | None
    action: str | None
    decision: str | None
    reason_code: str | None
    policy_version: str | None


class DecisionPage(BaseModel):
    items: list[DecisionMetadata]
    cursor: UUID | None = None


_METADATA_FIELDS = (
    "resource_type",
    "action",
    "decision",
    "reason_code",
    "policy_version",
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class DecisionExplorer:
    def __init__(
        self,
        engine: AsyncEngine,
        *,
        visibility_days: int = 90,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.engine = engine
        self.visibility = timedelta(days=visibility_days)
        self.clock = clock

    async def page(
        self, scope: BusinessScope, actor: Principal | None, query: ExplorerQuery
    ) -> DecisionPage:
        return await self._read(scope, actor, query, "explorer.read")

    async def export(
        self,
        scope: BusinessScope,
        actor: Principal | None,
        query: ExplorerQuery,
        output: Literal["json", "csv"],
    ) -> str:
        page = await self._read(scope, actor, query, "explorer.export")
        if output == "json":
            return page.model_dump_json()
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(DecisionMetadata.model_fields))
        writer.writeheader()
        for item in page.items:
            writer.writerow(item.model_dump(mode="json"))
        return buffer.getvalue()

    async def _read(
        self,
        scope: BusinessScope,
        actor: Principal | None,
        query: ExplorerQuery,
        operation: GovernanceOperation,
    ) -> DecisionPage:
        now = self.clock()
        args = dict(
            scope.model_dump(),
            cutoff=now - self.visibility,
            now=now,
            correlation=query.correlation_id,
        )
        missing = False
        rows = []
        try:
            async with self.engine.begin() as conn:
                user = await require_operator(conn, scope, actor, operation, _UNAVAILABLE)
                await accept_discovery(conn, scope, user)
                seek = ""
                if query.cursor is not None:
                    position = await one(
                        conn,
                        f"""SELECT id,created_at FROM authorization_decision_records
                            WHERE {_WHERE} AND explorer_cursor=:cursor""",
                        **args,
                        cursor=query.cursor,
                    )
                    missing = position is None
                    if position:
                        seek = "AND (created_at,id)<(:previous_at,:previous_id)"
                        args.update(previous_at=position["created_at"], previous_id=position["id"])
                if not missing:
                    rows = await many(
                        conn,
                        f"""SELECT correlation_id,created_at,explorer_cursor,
                                decision->>'resource_type' AS resource_type,
                                decision->>'action' AS action, decision->>'decision' AS decision,
                                decision->>'reason_code' AS reason_code,
                                decision->>'policy_version' AS policy_version
                            FROM authorization_decision_records WHERE {_WHERE} {seek}
                            ORDER BY created_at DESC,id DESC LIMIT :limit""",
                        **args,
                        limit=query.limit + 1,
                    )
                    missing = query.correlation_id is not None and not rows
                await audit_operation(
                    conn,
                    scope,
                    user,
                    f"authorization.{operation}",
                    uuid4(),
                    "unavailable" if missing else "accepted",
                )
        except SQLAlchemyError:
            raise DomainError("AUDIT_STORE_UNAVAILABLE", 503) from None
        if missing:
            raise DomainError(_UNAVAILABLE, 404)
        visible = rows[: query.limit]
        return DecisionPage(
            items=[_metadata(row) for row in visible],
            cursor=visible[-1]["explorer_cursor"] if len(rows) > query.limit else None,
        )


def _metadata(row: dict) -> DecisionMetadata:
    # Existing writers use code-owned identifiers. Omit malformed legacy strings
    # and require a safe initial character for spreadsheet consumers.
    from re import fullmatch

    fields = {
        field: value
        if value is not None and fullmatch(r"[A-Za-z0-9][\w.:-]{0,127}", value)
        else None
        for field in _METADATA_FIELDS
        for value in (row[field],)
    }
    return DecisionMetadata(
        correlation_id=row["correlation_id"], created_at=row["created_at"], **fields
    )
