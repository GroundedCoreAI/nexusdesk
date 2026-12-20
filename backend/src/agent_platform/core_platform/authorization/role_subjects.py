"""Resolve role subjects in the policy's real tenant and workspace."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import many, one
from agent_platform.extension_contracts import BusinessScope

ROLE_SCOPE = "b.tenant_id=:tenant_id AND b.retired_at IS NULL"


async def canonical_role_id(
    conn: AsyncConnection, scope: BusinessScope, subject_id: str
) -> str | None:
    try:
        subject_id = str(UUID(subject_id))
    except ValueError:
        pass  # Legacy built-in codes are resolved in the same tenant.
    row = await one(
        conn,
        f"""SELECT b.id FROM roles b WHERE {ROLE_SCOPE}
            AND (CAST(b.id AS text)=:subject OR (b.builtin AND b.code=:subject)) FOR SHARE""",
        **scope.model_dump(),
        subject=subject_id,
    )
    return str(row["id"]) if row else None


async def member_role_ids(
    conn: AsyncConnection, scope: BusinessScope, user_id: UUID
) -> frozenset[UUID]:
    rows = await many(
        conn,
        """SELECT role_id AS id FROM effective_role_memberships
            WHERE tenant_id=:tenant_id AND business_id=:business_id
              AND workspace_id=:workspace_id AND user_id=:user_id""",
        **scope.model_dump(),
        user_id=user_id,
    )
    return frozenset(row["id"] for row in rows)


async def affects_actor(
    conn: AsyncConnection, scope: BusinessScope, user_id: UUID, subject: dict
) -> bool:
    if subject["subject_type"] == "USER":
        try:
            return UUID(subject["subject_id"]) == user_id
        except ValueError:
            return False
    if subject["subject_type"] not in ("ROLE", "BUSINESS_ROLE"):
        return False
    identifier = await canonical_role_id(conn, scope, subject["subject_id"])
    return identifier is not None and UUID(identifier) in await member_role_ids(
        conn, scope, user_id
    )
