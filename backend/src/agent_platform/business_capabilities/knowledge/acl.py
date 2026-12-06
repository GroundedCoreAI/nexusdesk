"""Knowledge-owned policy evaluation for a single verified library path."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator

from agent_platform.core_platform.platform_services.identity.permissions import ROLE_NAMES
from agent_platform.extension_contracts import BusinessScope

AclAction = Literal["READ", "SEARCH"]


class AclBindingKey(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    target_kind: Literal["KB", "DOCUMENT"]
    target_id: UUID
    subject_type: Literal["USER", "ROLE"]
    subject_id: str
    action: AclAction
    effect: Literal["ALLOW", "DENY"]

    @model_validator(mode="after")
    def validate_subject(self) -> Self:
        if self.subject_type == "USER":
            object.__setattr__(self, "subject_id", str(UUID(self.subject_id)))
        elif self.subject_id not in ROLE_NAMES:
            raise ValueError("Unknown Knowledge ACL role")
        return self


class AclBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    scope: BusinessScope
    key: AclBindingKey
    status: Literal["ACTIVE", "REVOKED", "EXPIRED"] = "ACTIVE"
    expires_at: AwareDatetime | None = None


@dataclass(frozen=True)
class AclDecision:
    allowed: bool
    reason: Literal[
        "ACL_ALLOW",
        "ACL_DENY",
        "ACL_SCOPE_MISSING",
        "ACL_ENFORCE_NOT_READY",
        "ACL_PRINCIPAL_UNSUPPORTED",
    ]
    matched_ids: tuple[UUID, ...] = ()


def evaluate_acl(
    bindings: Iterable[AclBinding],
    *,
    scope: BusinessScope,
    kb_id: UUID,
    document_id: UUID,
    linked: bool,
    user_id: UUID,
    role: str,
    action: AclAction,
    now: datetime,
) -> AclDecision:
    """Evaluate live rules for a server-verified path and authenticated user."""
    if scope.business_id is None or scope.workspace_id is None:
        return AclDecision(False, "ACL_SCOPE_MISSING")
    if not linked:
        return AclDecision(False, "ACL_DENY")

    targets = {("KB", kb_id), ("DOCUMENT", document_id)}
    subjects = {("USER", str(user_id)), ("ROLE", role)}
    matches = []
    for binding in bindings:
        key = binding.key
        if (
            binding.scope == scope
            and binding.status == "ACTIVE"
            and (binding.expires_at is None or binding.expires_at > now)
            and (key.target_kind, key.target_id) in targets
            and (key.subject_type, key.subject_id) in subjects
            and key.action == action
        ):
            matches.append(binding)

    matched_ids = tuple(sorted(binding.id for binding in matches))
    allowed = not any(binding.key.effect == "DENY" for binding in matches) and any(
        binding.key.target_kind == "KB" and binding.key.effect == "ALLOW" for binding in matches
    )
    return AclDecision(allowed, "ACL_ALLOW" if allowed else "ACL_DENY", matched_ids)
