"""Persist scoped query grants and read their live, deterministic outcome."""

from collections.abc import Awaitable, Callable, Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.bindings import RunBinding, RunIdentity
from agent_platform.core_platform.authorization.business_roles import WORKSPACE_ACTIONS
from agent_platform.core_platform.authorization.resources import (
    CONNECTOR_VERSION,
    MENU_VERSION,
    resolve_query_resource,
    reviewed_connectors,
)
from agent_platform.core_platform.authorization.role_subjects import canonical_role_id
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.permissions import (
    ROLE_NAMES,
    permissions_for,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    one,
    transaction,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope
from agent_platform.extension_contracts import BusinessScope

_GRANT_KEY = """tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
    AND subject_type=:subject_type AND subject_id=:subject_id AND resource_type=:resource_type
    AND resource_id=:resource_id AND resource_version=:resource_version
    AND action=:action AND effect=:effect"""
_ACTIVE_GRANT_KEY = _GRANT_KEY + " AND status='ACTIVE'"

# The reviewed baseline is applied by the process, so its audit and provenance
# carry a stable non-principal actor instead of an administrator's user id.
REVIEWED_BASELINE_ACTOR = "system:reviewed-baseline"


class GrantInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_type: Literal["ROLE", "USER", "BUSINESS_ROLE"]
    subject_id: str = Field(min_length=1, max_length=128)
    resource_type: Literal["TOOL", "SKILL", "METRIC", "APPLICATION", "TAB", "CONNECTOR", "MENU"] = (
        "TOOL"
    )
    action: Literal["INVOKE", "USE", "QUERY", "ACCESS"] = "INVOKE"
    resource_id: str = Field(min_length=1, max_length=255)
    resource_version: str = Field(min_length=1, max_length=64)
    effect: Literal["ALLOW", "DENY"]
    reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{0,127}$")
    effective_at: datetime
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_times(self) -> "GrantInput":
        if (self.resource_type, self.action) not in {
            ("TOOL", "INVOKE"),
            ("CONNECTOR", "INVOKE"),
            ("SKILL", "USE"),
            ("METRIC", "QUERY"),
            ("APPLICATION", "ACCESS"),
            ("TAB", "ACCESS"),
            ("MENU", "ACCESS"),
        }:
            raise ValueError("INVALID_RESOURCE_ACTION")
        if self.subject_type == "BUSINESS_ROLE" or (
            self.subject_type == "USER" and self.resource_type == "MENU"
        ):
            self.subject_id = str(UUID(self.subject_id))
        if self.effective_at.utcoffset() is None or (
            self.expires_at is not None
            and (self.expires_at.utcoffset() is None or self.expires_at <= self.effective_at)
        ):
            raise ValueError("INVALID_GRANT_PERIOD")
        return self


def grant_effects_allow(effects: Collection[str]) -> bool:
    """Apply the exact resource grant precedence used by runtime."""
    return "ALLOW" in effects and "DENY" not in effects


@dataclass(frozen=True, slots=True)
class ConnectorGrantDecision:
    resource_id: str
    matched_grant_ids: tuple[UUID, ...]
    allowed: bool


@dataclass(frozen=True, slots=True)
class GrantDecision:
    role: str | None
    revision: int
    matched_grant_ids: tuple[UUID, ...]
    allowed: bool
    scope: tuple[str, str, str, str] | None = None
    resource_enabled: bool = True
    effects: tuple[str, ...] = ()
    connector: ConnectorGrantDecision | None = None
    workspace_actions: frozenset[str] = frozenset()

    @property
    def permissions(self) -> frozenset[str]:
        return permissions_for(self.role) | (self.workspace_actions & WORKSPACE_ACTIONS)


class GrantRepository:
    def __init__(
        self,
        engine: AsyncEngine,
        *,
        resolve_skill: Callable[[AsyncConnection, BusinessScope, str, str], Awaitable[None]]
        | None = None,
        resolve_metric: Callable[[AsyncConnection, BusinessScope, str, str], Awaitable[None]]
        | None = None,
        resolve_access: Callable[[AsyncConnection, BusinessScope, str, str, str], Awaitable[None]]
        | None = None,
        resolve_menu: Callable[[str], bool] | None = None,
        tool_pilot_scope: BusinessScope | None = None,
        approved_calculator: Callable[[BusinessScope, str], bool] | None = None,
    ) -> None:
        self.engine = engine
        self.resolve_skill = resolve_skill
        self.resolve_metric = resolve_metric
        self.resolve_access = resolve_access
        self.resolve_menu = resolve_menu
        self.tool_pilot_scope = tool_pilot_scope
        self.approved_calculator = approved_calculator

    @staticmethod
    async def _role(connection: AsyncConnection, scope: BusinessScope, user_id: str) -> str | None:
        try:
            identifier = UUID(user_id)
        except ValueError:
            return None
        return await connection.scalar(
            text(
                """SELECT projected_role(id,:business_id,:workspace_id)
                FROM enterprise_users WHERE tenant_id=:tenant_id AND id=:id AND enabled"""
            ),
            {**scope.model_dump(), "id": identifier},
        )

    async def create(
        self, scope: BusinessScope, actor: Principal | None, grant: GrantInput
    ) -> UUID:
        return (await self.create_many(scope, actor, (grant,)))[0]

    async def create_many(
        self, scope: BusinessScope, actor: Principal | None, grants: tuple[GrantInput, ...]
    ) -> list[UUID]:
        scope = persisted_scope(scope.tenant_id, scope)
        async with self.engine.begin() as connection:
            ids: list[UUID] = []
            error = None
            try:
                await self._require_admin(connection, scope, actor)
                grants = tuple(
                    [await self.validate_grant(connection, scope, grant) for grant in grants]
                )
            except DomainError as exc:
                error = exc
            else:
                for grant in grants:
                    identifier, _ = await self._insert(connection, scope, actor.user_id, grant)
                    ids.append(identifier)
            for grant in grants:
                await audit(
                    connection,
                    scope.tenant_id,
                    f"enterprise:{actor.user_id}" if actor and actor.user_id else "anonymous",
                    "authorization.grant.create",
                    grant.resource_id,
                    business_id=scope.business_id,
                    workspace_id=scope.workspace_id,
                    subject_type=grant.subject_type,
                    subject_id=grant.subject_id,
                    resource_version=grant.resource_version,
                    grant_action=grant.action,
                    resource_type=grant.resource_type,
                    effect=grant.effect,
                    reason=grant.reason,
                    outcome=error.code if error else "accepted",
                )
        if error:
            raise error
        return ids

    async def provision_reviewed(
        self, scope: BusinessScope, grants: tuple[GrantInput, ...]
    ) -> list[UUID]:
        """Apply the reviewed permission baseline that ships with the application.

        Permission control is a requirement of running, not something a
        deployment opts into, so the reviewed baseline is applied by the process
        itself instead of waiting for an administrator to call the seed route.
        This is deliberately not an administration surface: the grants come from
        the packaged reviewed manifest and never from a caller, no actor is
        accepted, and the ordinary grant routes stay the only way to narrow or
        revoke what was provisioned here.
        """
        scope = persisted_scope(scope.tenant_id, scope)
        ids: list[UUID] = []
        async with self.engine.begin() as connection:
            await connection.execute(
                text("SELECT ensure_builtin_roles(:tenant)"), {"tenant": scope.tenant_id}
            )
            grants = tuple(
                [await self.validate_grant(connection, scope, grant) for grant in grants]
            )
            # Serialize startup replicas with administrative changes. Any prior
            # decision, including expiry or revocation, supersedes this default.
            await self.lock_revision(connection, scope)
            for grant in grants:
                if await connection.scalar(
                    text(f"SELECT EXISTS(SELECT 1 FROM resource_grants WHERE {_GRANT_KEY})"),
                    {**scope.model_dump(), **grant.model_dump()},
                ):
                    continue
                identifier, created = await self._insert(
                    connection, scope, REVIEWED_BASELINE_ACTOR, grant
                )
                if not created:
                    continue
                ids.append(identifier)
                await audit(
                    connection,
                    scope.tenant_id,
                    REVIEWED_BASELINE_ACTOR,
                    "authorization.grant.provision",
                    grant.resource_id,
                    business_id=scope.business_id,
                    workspace_id=scope.workspace_id,
                    subject_type=grant.subject_type,
                    subject_id=grant.subject_id,
                    resource_version=grant.resource_version,
                    grant_action=grant.action,
                    resource_type=grant.resource_type,
                    effect=grant.effect,
                    reason=grant.reason,
                    outcome="accepted",
                )
        return ids

    async def validate_grant(
        self, connection: AsyncConnection, scope: BusinessScope, grant: GrantInput
    ) -> GrantInput:
        if grant.resource_type == "TOOL":
            resource = resolve_query_resource(grant.resource_id, grant.resource_version)
            if resource.resource_id == "tool:skill.calculate":
                if grant.effect == "ALLOW" and (
                    grant.subject_type != "USER"
                    or not self.approved_calculator
                    or not self.approved_calculator(scope, grant.subject_id)
                ):
                    raise DomainError("RESOURCE_UNAVAILABLE", 404)
            elif resource.enforce_only and scope != self.tool_pilot_scope:
                raise DomainError("RESOURCE_UNAVAILABLE", 404)
        elif grant.resource_type == "CONNECTOR":
            if (
                grant.resource_id not in reviewed_connectors()
                or grant.resource_version != CONNECTOR_VERSION
            ) and not await published_connectors(
                connection, scope.tenant_id, grant.resource_id, grant.resource_version
            ):
                raise DomainError("RESOURCE_UNAVAILABLE", 404)
        elif grant.resource_type == "MENU":
            if (
                grant.resource_version != MENU_VERSION
                or not self.resolve_menu
                or not self.resolve_menu(grant.resource_id)
            ):
                raise DomainError("RESOURCE_UNAVAILABLE", 404)
        elif grant.resource_type in {"APPLICATION", "TAB"}:
            if self.resolve_access is None:
                raise DomainError("RESOURCE_UNAVAILABLE", 404)
            await self.resolve_access(
                connection,
                scope,
                grant.resource_type,
                grant.resource_id,
                grant.resource_version,
            )
        else:
            resolver = self.resolve_skill if grant.resource_type == "SKILL" else self.resolve_metric
            if resolver is None:
                raise DomainError("RESOURCE_UNAVAILABLE", 404)
            await resolver(connection, scope, grant.resource_id, grant.resource_version)
        if grant.subject_type in ("ROLE", "BUSINESS_ROLE"):
            subject_id = grant.subject_id
            if subject_id not in ROLE_NAMES:
                try:
                    subject_id = str(UUID(subject_id))
                except ValueError:
                    raise DomainError("INVALID_GRANT_SUBJECT", 400) from None
            identifier = await canonical_role_id(connection, scope, subject_id)
            if identifier:
                return grant.model_copy(update={"subject_type": "ROLE", "subject_id": identifier})
        elif await self._role(connection, scope, grant.subject_id):
            return grant.model_copy(update={"subject_id": str(UUID(grant.subject_id))})
        raise DomainError("INVALID_GRANT_SUBJECT", 400)

    async def _require_admin(
        self, connection: AsyncConnection, scope: BusinessScope, actor: Principal | None
    ) -> None:
        if (
            actor is None
            or not actor.user_id
            or actor.auth_source not in {"local", "sso"}
            or actor.tenant != scope.tenant_id
            or actor.business_id not in (None, scope.business_id)
            or actor.workspace_id not in (None, scope.workspace_id)
            or await self._role(connection, scope, actor.user_id) != "admin"
        ):
            raise DomainError("ADMIN_REQUIRED", 403)

    @staticmethod
    async def lock_revision(connection: AsyncConnection, scope: BusinessScope) -> int:
        params = {"tenant_id": scope.tenant_id}
        await connection.execute(
            text("""INSERT INTO tenant_authorization_revisions(tenant_id) VALUES (:tenant_id)
            ON CONFLICT DO NOTHING"""),
            params,
        )
        return await connection.scalar(
            text("""SELECT revision FROM tenant_authorization_revisions
            WHERE tenant_id=:tenant_id FOR UPDATE"""),
            params,
        )

    @staticmethod
    async def advance_revision(connection: AsyncConnection, scope: BusinessScope) -> None:
        await connection.execute(
            text("""UPDATE tenant_authorization_revisions SET revision=revision+1
            WHERE tenant_id=:tenant_id"""),
            {"tenant_id": scope.tenant_id},
        )

    @staticmethod
    async def _active_grant(connection: AsyncConnection, params: dict) -> dict | None:
        return await one(
            connection,
            f"""SELECT id,effective_at,expires_at,reason FROM resource_grants
                WHERE {_ACTIVE_GRANT_KEY} AND (expires_at IS NULL OR expires_at>now())""",
            **params,
        )

    @staticmethod
    def _check_batch_grant(existing: dict, grant: GrantInput) -> None:
        if (
            existing["effective_at"] != grant.effective_at
            or existing["expires_at"] != grant.expires_at
            or existing["reason"] != grant.reason
        ):
            raise DomainError("BATCH_GRANT_CONFLICT", 409)

    async def validate_batch_create(
        self, connection: AsyncConnection, scope: BusinessScope, grant: GrantInput
    ) -> None:
        grant = await self.validate_grant(connection, scope, grant)
        existing = await self._active_grant(
            connection, {**scope.model_dump(), **grant.model_dump()}
        )
        if existing is not None:
            self._check_batch_grant(existing, grant)

    @staticmethod
    async def _insert(
        connection: AsyncConnection,
        scope: BusinessScope,
        actor_id: str,
        grant: GrantInput,
        *,
        batch_version: int | None = None,
    ) -> tuple[UUID, bool]:
        revision = (
            batch_version
            if batch_version is not None
            else await GrantRepository.lock_revision(connection, scope) + 1
        )
        params = {
            **scope.model_dump(),
            **grant.model_dump(),
            "actor": actor_id,
            "id": uuid4(),
            "revision": revision,
        }
        await connection.execute(
            text(f"""UPDATE resource_grants SET status='EXPIRED', updated_by=:actor, updated_at=now(),
            policy_version=:revision WHERE {_ACTIVE_GRANT_KEY} AND expires_at<=now()"""),
            params,
        )
        existing = await GrantRepository._active_grant(connection, params)
        if existing is not None:
            if batch_version is not None:
                GrantRepository._check_batch_grant(existing, grant)
            return existing["id"], False
        inserted = await connection.scalar(
            text("""INSERT INTO resource_grants(
                id,tenant_id,business_id,workspace_id,subject_type,subject_id,resource_type,resource_id,
                resource_version,action,effect,policy_version,reason,effective_at,expires_at,created_by,updated_by
            ) VALUES (:id,:tenant_id,:business_id,:workspace_id,:subject_type,:subject_id,:resource_type,
                :resource_id,:resource_version,:action,:effect,:revision,:reason,:effective_at,:expires_at,:actor,:actor)
            RETURNING id"""),
            params,
        )
        if batch_version is None:
            await GrantRepository.advance_revision(connection, scope)
        return inserted, True

    async def evaluate(
        self, binding: RunBinding, key: str, version: str, connection: AsyncConnection | None = None
    ) -> GrantDecision:
        resource = resolve_query_resource(key, version)
        return await self.evaluate_exact(
            binding,
            key,
            version,
            "TOOL",
            "INVOKE",
            connection,
            connector=resource.connector_resource,
        )

    async def evaluate_skill(
        self, binding: RunBinding, key: str, version: str, connection: AsyncConnection
    ) -> GrantDecision:
        return await self.evaluate_exact(binding, key, version, "SKILL", "USE", connection)

    async def evaluate_metric(
        self, identity: RunIdentity, key: str, version: str, connection: AsyncConnection
    ) -> GrantDecision:
        return await self.evaluate_exact(identity, key, version, "METRIC", "QUERY", connection)

    async def evaluate_access(
        self,
        identity: RunIdentity,
        typ: Literal["APPLICATION", "TAB"],
        key: str,
        version: str,
        connection: AsyncConnection,
    ) -> GrantDecision:
        return await self.evaluate_exact(identity, key, version, typ, "ACCESS", connection)

    async def evaluate_exact(
        self,
        binding: RunIdentity,
        key: str,
        version: str,
        resource_type: str,
        action: str,
        connection: AsyncConnection | None = None,
        *,
        connector: str | None = None,
    ) -> GrantDecision:
        try:
            principal = UUID(binding.principal_id)
        except ValueError:
            return GrantDecision(None, 0, (), False)
        async with transaction(self.engine, connection) as conn:
            rows = (
                (
                    await conn.execute(
                        text("""SELECT u.id AS principal, u.tenant_id, projected_role(u.id,:business,:workspace) AS role, coalesce(r.revision,0) AS revision,
                      ARRAY(SELECT a.action_code FROM role_actions a
                            JOIN effective_role_memberships m ON m.role_id=a.role_id
                              AND m.business_id=a.business_id AND m.workspace_id=a.workspace_id
                            JOIN roles b ON b.id=m.role_id AND NOT b.builtin
                            WHERE m.user_id=u.id AND m.tenant_id=u.tenant_id
                              AND m.business_id=:business AND m.workspace_id=:workspace
                      ) AS workspace_actions,
                      (:key <> 'tool:customer.ticket.lookup' OR coalesce(r.ticket_lookup_enabled,true)) AS resource_enabled,
                      EXISTS (
                          SELECT 1 FROM resource_grants policy
                          WHERE policy.tenant_id=u.tenant_id AND policy.business_id=:business
                            AND policy.workspace_id=:workspace AND policy.resource_type='CONNECTOR'
                            AND policy.resource_id=:connector AND policy.resource_version=:connector_version
                      ) AS connector_configured,
                      g.id, g.effect, g.business_id, g.workspace_id, g.resource_type
                    FROM enterprise_users u
                    JOIN tenant_workspaces w ON w.tenant_id=u.tenant_id AND w.business_id=:business
                      AND w.workspace_id=:workspace AND w.enabled
                    JOIN tenant_businesses biz ON biz.tenant_id=w.tenant_id
                      AND biz.business_id=w.business_id AND biz.enabled
                    LEFT JOIN tenant_authorization_revisions r ON r.tenant_id=u.tenant_id
                    LEFT JOIN resource_grants g ON g.tenant_id=u.tenant_id
                      AND g.business_id=:business AND g.workspace_id=:workspace
                      AND ((g.resource_type=:resource_type AND g.resource_id=:key
                              AND g.resource_version=:version AND g.action=:action)
                        OR (g.resource_type='CONNECTOR' AND g.resource_id=:connector
                              AND g.resource_version=:connector_version AND g.action='INVOKE'))
                      AND g.status='ACTIVE' AND g.effective_at<=now()
                      AND (g.expires_at IS NULL OR g.expires_at>now())
                      AND ((g.subject_type='USER' AND g.subject_id=CAST(u.id AS text))
                        OR (g.subject_type='ROLE' AND EXISTS (
                            SELECT 1 FROM effective_role_memberships m
                            WHERE m.tenant_id=g.tenant_id AND m.business_id=g.business_id
                              AND m.workspace_id=g.workspace_id
                              AND CAST(m.role_id AS text)=g.subject_id AND m.user_id=u.id
                        )))
                    WHERE u.id=:principal AND u.tenant_id=:tenant AND u.enabled
                    ORDER BY g.id"""),
                        {
                            "tenant": binding.tenant_id,
                            "business": binding.business_id,
                            "workspace": binding.workspace_id,
                            "principal": principal,
                            "key": key,
                            "version": version,
                            "resource_type": resource_type,
                            "action": action,
                            "connector": connector,
                            "connector_version": CONNECTOR_VERSION,
                        },
                    )
                )
                .mappings()
                .all()
            )
        if not rows or not rows[0]["role"]:
            return GrantDecision(None, 0, (), False)
        connector_decision = None
        if connector is not None and rows[0]["connector_configured"]:
            matched = [row for row in rows if row["resource_type"] == "CONNECTOR"]
            connector_decision = ConnectorGrantDecision(
                connector,
                tuple(row["id"] for row in matched),
                grant_effects_allow({row["effect"] for row in matched}),
            )
        matched = [row for row in rows if row["resource_type"] == resource_type]
        effects = {row["effect"] for row in matched}
        return GrantDecision(
            rows[0]["role"],
            rows[0]["revision"],
            tuple(row["id"] for row in matched),
            grant_effects_allow(effects),
            (
                str(rows[0]["principal"]),
                rows[0]["tenant_id"],
                rows[0]["business_id"] or binding.business_id,
                rows[0]["workspace_id"] or binding.workspace_id,
            ),
            rows[0]["resource_enabled"],
            tuple(sorted(effects)),
            connector_decision,
            frozenset(rows[0]["workspace_actions"]),
        )

    async def revoke(self, scope: BusinessScope, actor: Principal | None, grant_id: UUID) -> None:
        scope = persisted_scope(scope.tenant_id, scope)
        async with self.engine.begin() as connection:
            error = None
            details = {
                "subject_type": None,
                "subject_id": None,
                "resource_version": None,
                "effect": None,
            }
            try:
                await self._require_admin(connection, scope, actor)
                params = {**scope.model_dump(), "actor": actor.user_id, "id": grant_id}
                revision = await connection.scalar(
                    text("""SELECT revision FROM tenant_authorization_revisions
                    WHERE tenant_id=:tenant_id FOR UPDATE"""),
                    params,
                )
                row = (
                    (
                        await connection.execute(
                            text("""SELECT subject_type,subject_id,resource_id,resource_version,effect,
                        status,resource_type,action FROM resource_grants WHERE id=:id AND tenant_id=:tenant_id
                        AND business_id=:business_id AND workspace_id=:workspace_id"""),
                            params,
                        )
                    )
                    .mappings()
                    .one_or_none()
                )
                if row is None:
                    raise DomainError("GRANT_NOT_FOUND", 404)
                details = dict(row)
                if row["status"] == "ACTIVE":
                    await connection.execute(
                        text("""UPDATE resource_grants SET status='REVOKED', revoked_at=now(),
                        updated_at=now(), revoked_by=:actor, updated_by=:actor,
                        policy_version=:revision WHERE id=:id"""),
                        {**params, "revision": revision + 1},
                    )
                    await connection.execute(
                        text("""UPDATE tenant_authorization_revisions SET revision=revision+1
                        WHERE tenant_id=:tenant_id"""),
                        params,
                    )
            except DomainError as exc:
                error = exc
            await audit(
                connection,
                scope.tenant_id,
                f"enterprise:{actor.user_id}" if actor and actor.user_id else "anonymous",
                "authorization.grant.revoke",
                details.get("resource_id", str(grant_id)),
                grant_id=str(grant_id),
                business_id=scope.business_id,
                workspace_id=scope.workspace_id,
                grant_action=details.pop("action", "INVOKE"),
                reason="ADMIN_REVOKE",
                outcome=error.code if error else "accepted",
                **details,
            )
        if error:
            raise error

    async def set_ticket_query_enabled(
        self, scope: BusinessScope, actor: Principal | None, enabled: bool
    ) -> None:
        async with self.engine.begin() as connection:
            error = None
            try:
                await self._require_admin(connection, scope, actor)
                await connection.execute(
                    text("""INSERT INTO tenant_authorization_revisions
                    (tenant_id,revision,ticket_lookup_enabled) VALUES (:tenant,1,:enabled)
                    ON CONFLICT (tenant_id) DO UPDATE SET ticket_lookup_enabled=:enabled,
                    revision=tenant_authorization_revisions.revision+1
                    WHERE tenant_authorization_revisions.ticket_lookup_enabled IS DISTINCT FROM :enabled"""),
                    {"tenant": scope.tenant_id, "enabled": enabled},
                )
            except DomainError as exc:
                error = exc
            await audit(
                connection,
                scope.tenant_id,
                f"enterprise:{actor.user_id}" if actor and actor.user_id else "anonymous",
                "authorization.resource.configure",
                "tool:customer.ticket.lookup",
                outcome=error.code if error else "accepted",
                enabled=enabled,
            )
        if error:
            raise error


async def published_connectors(
    connection: AsyncConnection, tenant: str, key: str | None = None, version: str | None = None
) -> list[dict]:
    from agent_platform.core_platform.platform_services.persistence.store import many
    from agent_platform.core_platform.tool_gateway.registry import PUBLISHED_DATABASE_TOOLS

    return await many(
        connection,
        """SELECT 'CONNECTOR' AS resource_type, 'INVOKE' AS action,
        'connector:' || t.id::text AS resource_id, t.published_version::text AS resource_version,
        t.name AS tool_name """
        + PUBLISHED_DATABASE_TOOLS
        + """
        AND t.tenant_id=:tenant AND (g.id IS NULL OR g.tenant_id=:tenant)
        AND coalesce(v.spec->>'method','GET')='GET'
        AND (CAST(:key AS text) IS NULL OR 'connector:' || t.id::text=:key)
        AND (CAST(:version AS text) IS NULL OR t.published_version::text=:version)
        ORDER BY t.name""",
        tenant=tenant,
        key=key,
        version=version,
    )


async def connector_allowed(
    conn: AsyncConnection, identity: RunIdentity, tool_id: UUID, version: int
) -> bool:
    decision = await GrantRepository(conn.engine).evaluate_exact(
        identity, f"connector:{tool_id}", str(version), "CONNECTOR", "INVOKE", conn
    )
    return decision.allowed and decision.scope == (
        identity.principal_id,
        identity.tenant_id,
        identity.business_id,
        identity.workspace_id,
    )
