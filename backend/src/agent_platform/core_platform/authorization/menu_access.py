"""Resolve console navigation only. Operations retain their existing authorization."""

from collections import defaultdict
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.resources import MENU_VERSION
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many
from agent_platform.extension_contracts import BusinessScope


@dataclass(frozen=True, slots=True)
class MenuLeaf:
    id: str
    group: str
    label_key: str
    admin_only_default: bool = False
    recovery: bool = False
    extension_id: str | None = None
    enabled: bool = True
    permissions: tuple[str, ...] = ()

    @property
    def resource_id(self) -> str:
        if self.extension_id:
            return f"menu:extension:{self.extension_id}:{self.id}"
        return f"menu:{self.id}"

    def decide(self, user: Principal, matches: list[tuple[str, str]]) -> tuple[bool, list[str]]:
        if not self.enabled or not all(user.can(code) for code in self.permissions):
            return False, ["UNAVAILABLE"]
        if self.recovery and user.can("platform.admin"):
            return True, ["RECOVERY"]
        for effect in ("DENY", "ALLOW"):
            sources = {subject for value, subject in matches if value == effect}
            if sources:
                return effect == "ALLOW", sorted(sources)
        return user.can("platform.admin") or not self.admin_only_default, ["DEFAULT"]


async def menu_decisions(
    conn: AsyncConnection, scope: BusinessScope, user: Principal, leaves: tuple[MenuLeaf, ...]
) -> dict:
    # Recheck human identity in the same snapshot as grants. Service credentials
    # have a platform role only and can never acquire user or business-role matches.
    rows = await many(
        conn,
        """WITH viewer AS (
            SELECT CAST(:principal AS uuid) AS id, CAST(:role AS text) AS role
        )
        SELECT g.resource_id, g.effect, g.subject_type
        FROM viewer v
        LEFT JOIN resource_grants g ON g.tenant_id=:tenant_id
            AND g.business_id=:business_id AND g.workspace_id=:workspace_id
            AND g.resource_type='MENU' AND g.action='ACCESS' AND g.resource_version=:version
            AND g.status='ACTIVE' AND g.effective_at<=now()
            AND (g.expires_at IS NULL OR g.expires_at>now())
            AND ((g.subject_type='USER' AND g.subject_id=CAST(v.id AS text))
              OR (g.subject_type='ROLE' AND EXISTS (
                  SELECT 1 FROM roles b
                  WHERE b.tenant_id=g.tenant_id AND b.retired_at IS NULL
                    AND CAST(b.id AS text)=g.subject_id
                    AND ((v.id IS NULL AND b.builtin AND b.code=v.role) OR EXISTS (
                        SELECT 1 FROM effective_role_memberships m
                        WHERE m.role_id=b.id AND m.user_id=v.id AND m.tenant_id=g.tenant_id
                          AND m.business_id=g.business_id AND m.workspace_id=g.workspace_id
                    ))
              )))
        WHERE v.id IS NULL OR EXISTS (
            SELECT 1 FROM enterprise_users u WHERE u.tenant_id=:tenant_id
                AND u.id=v.id AND u.enabled AND projected_role(u.id,:business_id,:workspace_id)=v.role
        )""",
        **scope.model_dump(),
        principal=UUID(user.user_id) if user.user_id else None,
        role=user.role,
        version=MENU_VERSION,
    )
    if not rows:
        raise DomainError("MENU_PRINCIPAL_UNAVAILABLE", 403)
    matches = defaultdict(list)
    for row in rows:
        if row["resource_id"]:
            matches[row["resource_id"]].append((row["effect"], row["subject_type"]))
    items = []
    for leaf in leaves:
        allowed, sources = leaf.decide(user, matches[leaf.resource_id])
        items.append(
            {
                "id": leaf.id,
                "group": leaf.group,
                "label_key": leaf.label_key,
                "resource_id": leaf.resource_id,
                "resource_version": MENU_VERSION,
                "allowed": allowed,
                "sources": sources,
            }
        )
    return {"items": items}
