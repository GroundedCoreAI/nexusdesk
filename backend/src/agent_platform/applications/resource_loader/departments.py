"""Install the official top-level departments once per tenant."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.local_departments import (
    Create,
    apply_change,
    local_nodes,
)
from agent_platform.core_platform.platform_services.persistence.store import audit, one
from agent_platform.extension_contracts import BusinessScope

from .catalog import ROOT, read

ACTOR = "seed:official-departments"
INSTALLATION = "official/departments/v1"


def department_names(root: Path = ROOT) -> list[str]:
    values = read(root / "official" / "departments" / "defaults.json")
    if not isinstance(values, list) or not values:
        raise ValueError("Expected a non-empty list of department names")
    names = [Create(name=value, preview=True, revision=0).name for value in values]
    if len({name.casefold() for name in names}) != len(names) or not all(
        name.isprintable() for name in names
    ):
        raise ValueError("Invalid or duplicate department name")
    return names


async def install_departments(
    conn: AsyncConnection, scope: BusinessScope, names: list[str]
) -> dict[str, list[str] | bool]:
    """Use the caller's transaction and serialize even across different workspaces."""
    tenant = scope.tenant_id
    revision = await GrantRepository.lock_revision(conn, scope)
    if await one(
        conn,
        """SELECT 1 FROM audit_records WHERE tenant_id=:tenant AND actor=:actor
        AND action='organization.defaults_installed' AND resource=:resource LIMIT 1""",
        tenant=tenant,
        actor=ACTOR,
        resource=INSTALLATION,
    ):
        return {"already_installed": True}

    existing = {
        row["name"].casefold()
        for row in await local_nodes(conn, tenant)
        if row["parent_id"] is None
    }
    actor = Principal(
        tenant=tenant,
        role="service",
        actor=ACTOR,
        user_id=str(uuid5(NAMESPACE_URL, f"{ACTOR}:{tenant}")),
    )
    created, preserved = [], []
    for name in names:
        if name.casefold() in existing:
            preserved.append(name)
            continue
        draft = Create(name=name, revision=revision, preview=True)
        preview = await apply_change(conn, scope, actor, None, draft, None)
        change = draft.model_copy(update={"preview": False, "digest": preview["digest"]})
        result = await apply_change(conn, scope, actor, None, change, uuid4())
        revision = result["revision"]
        created.append(name)
    await audit(
        conn,
        tenant,
        ACTOR,
        "organization.defaults_installed",
        INSTALLATION,
        scope_kind="tenant",
        created=created,
        preserved=preserved,
    )
    return {"created": created, "preserved": preserved}
