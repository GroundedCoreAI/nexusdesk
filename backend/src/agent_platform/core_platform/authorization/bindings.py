"""Internal identities persisted independently of model-visible runtime config."""

from collections.abc import Mapping
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.memberships import live_access
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.extension_contracts import BusinessScope


class RunIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    principal_id: str = Field(min_length=1)
    role: Literal["viewer", "operator", "admin", "custom"]
    required_action: Literal[
        "runtime.run",
        "conversation.write",
        "team.task.manage",
        "team.task.submit",
        "team.task.control",
    ] = "runtime.run"
    tenant_id: str = Field(min_length=1)
    business_id: str = Field(min_length=1)
    workspace_id: str = Field(min_length=1)


async def live_actions(connection: AsyncConnection, identity: RunIdentity) -> frozenset[str]:
    """Revalidate human work against the persisted scope before dispatch or resume."""
    try:
        uid = UUID(identity.principal_id)
    except ValueError:
        return frozenset()
    scope = BusinessScope(
        tenant_id=identity.tenant_id,
        business_id=identity.business_id,
        workspace_id=identity.workspace_id,
    )
    _, actions = await live_access(connection, identity.tenant_id, uid, scope)
    return actions


async def has_live_action(connection: AsyncConnection, identity: RunIdentity, action: str) -> bool:
    return action in await live_actions(connection, identity)


class RunBinding(RunIdentity):
    conversation_id: UUID
    run_id: UUID
    assistant_version: str = Field(min_length=1)
    authorization_revision: int | None = Field(default=None, ge=0)
    authorized_at: AwareDatetime | None = None


def identity_for(principal: Principal, scope: BusinessScope) -> RunIdentity | None:
    if principal.auth_source not in {"local", "sso"} or not principal.user_id:
        return None
    if (
        principal.tenant != scope.tenant_id
        or (principal.business_id is not None and principal.business_id != scope.business_id)
        or (principal.workspace_id is not None and principal.workspace_id != scope.workspace_id)
    ):
        raise DomainError("IDENTITY_MISMATCH", 403)
    return RunIdentity(
        principal_id=principal.user_id,
        role=principal.role,
        tenant_id=scope.tenant_id,
        business_id=scope.business_id,
        workspace_id=scope.workspace_id,
    )


def check_owner(identity: RunIdentity | None, owner: str | None) -> None:
    if identity is None:
        if owner is not None:
            raise DomainError("IDENTITY_MISMATCH", 403)
    elif owner is None:
        raise DomainError("OWNER_UNRESOLVED", 403)
    elif owner != identity.principal_id:
        raise DomainError("CONVERSATION_OWNER_MISMATCH", 403)


def check_row_owner(identity: RunIdentity | None, row: Mapping) -> None:
    check_owner(identity, row.get("authorization_owner_id"))
    if identity and any(
        getattr(identity, name) != row.get(name)
        for name in ("tenant_id", "business_id", "workspace_id")
    ):
        raise DomainError("IDENTITY_MISMATCH", 403)


def assistant_version(config: Mapping) -> str:
    agent = config.get("agent")
    if not agent:
        return "base:" + str(config.get("fingerprint") or "unversioned")
    agent_id, version = agent.get("id"), agent.get("version")
    if not agent_id or version is None:
        raise DomainError("RUN_SCOPE_MISSING", 403)
    return f"{agent_id}:{version}"


def restore_binding(row: Mapping) -> RunBinding:
    try:
        bound = RunBinding.model_validate(row.get("authorization_binding"))
    except ValidationError:
        raise DomainError("RUN_SCOPE_MISSING", 403) from None
    if (
        any(
            getattr(bound, name) != row.get(name)
            for name in (
                "tenant_id",
                "business_id",
                "workspace_id",
                "conversation_id",
            )
        )
        or bound.run_id != row.get("id")
        or bound.principal_id != row.get("authorization_owner_id")
        or bound.assistant_version != assistant_version(row["config"])
    ):
        raise DomainError("RUN_SCOPE_CONFLICT", 403)
    return bound
