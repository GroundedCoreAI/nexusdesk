"""Versioned product action catalog. New actions have no baseline or delegation by default."""

from dataclasses import dataclass
from typing import Literal

ROLE_NAMES = ("admin", "operator", "viewer")

PERMISSIONS = {
    "member.read": "View organization members",
    "member.manage": "Create, update, enable, and disable members",
    "role.read": "View roles and permission mappings",
    "role.manage": "Manage roles and permission mappings",
    "session.self": "View and revoke the current user's sessions",
    "session.read": "View member sessions",
    "session.revoke": "Revoke member sessions",
    "credential.read": "View service credentials",
    "credential.manage": "Create and disable service credentials",
    "conversation.read": "View conversations",
    "conversation.write": "Reply to conversations",
    "handoff.manage": "Claim, resume, and close human handoffs",
    "ticket.manage": "Process service tickets",
    "agent.read": "View agents",
    "agent.manage": "Configure agents",
    "agent.publish": "Publish or archive agents",
    "knowledge.read": "View knowledge bases and documents",
    "knowledge.manage": "Edit knowledge bases and documents",
    "knowledge.publish": "Publish knowledge",
    "model.manage": "Configure model gateway resources",
    "tool.manage": "Configure tools",
    "channel.manage": "Configure customer channels",
    "evaluation.read": "View evaluations",
    "evaluation.run": "Run evaluations",
    "observability.read": "View runtime observability",
    "audit.read": "View operation audit",
    "extension.read": "View installed extensions",
    "extension.manage": "Enable, disable, upgrade, and roll back extensions",
    "ticket.read": "View service tickets",
    "approval.read": "View approval requests",
    "approval.manage": "Create and decide approval requests",
    "memory.read": "View customer memory",
    "skill.read": "View the global Skill capability library",
    "skill.manage": "Create and edit Skill drafts",
    "skill.test": "Execute Skill tests",
    "skill.publish": "Publish and roll back Skill versions",
    "application.experience.read": "Read published service application experience",
    "platform.admin": "Administer the platform",
    "platform.operate": "Operate platform workflows",
    "platform.read": "Read platform status",
    "workspace.metadata.read": "View workspace identifiers and names",
    "authorization.catalog.read": "View the permission catalog",
    "role.assign": "Assign bounded roles to workspace members",
    "handoff.override": "Override handoff ownership",
    "confirmation.decide": "Confirm or reject pending actions",
    "approval.submit": "Submit approval requests",
    "approval.process": "Process approvals in the console",
    "knowledge.browse": "Browse the knowledge workspace",
    "knowledge.acl.manage": "Manage knowledge access rules",
    "tool.read": "View tools and tool versions",
    "model.read": "View model gateway configuration and activity",
    "model.invoke": "Invoke model gateway profiles",
    "channel.read": "View channels and deliveries",
    "evaluation.manage": "Manage evaluation cases",
    "memory.browse": "Browse customer memory in the console",
    "memory.manage": "Edit customer memory",
    "team.read": "View teams",
    "team.manage": "Configure teams",
    "team.task.read": "View team tasks",
    "team.task.manage": "Resume legacy team tasks",
    "team.task.submit": "Submit team tasks",
    "team.task.control": "Cancel, retry, rerun or revise team tasks",
    "team.task.review": "Approve, accept or return team tasks",
    "application.read": "View service applications",
    "application.manage": "Configure service applications",
    "application.publish": "Publish and roll back service applications",
    "application.run": "Run service application sessions and previews",
    "open-platform.read": "View open platform integrations",
    "open-platform.manage": "Configure open platform integrations",
    "identity.manage": "Configure enterprise identity",
    "monitoring.read": "View health and notifications",
    "monitoring.manage": "Manage monitoring checks",
    "settings.manage": "Configure system settings",
    "settings.read": "Read system preferences",
    "runtime.read": "View run status and events",
    "runtime.run": "Start and cancel runs",
    "execution.manage": "Inspect execution adapters and workers",
    "execution.audit": "Inspect execution governance",
    "metric.read": "Query governed metrics",
    "metric.seal": "Seal metric snapshots",
}


@dataclass(frozen=True, slots=True)
class ActionDefinition:
    description: str
    scope: Literal["TENANT", "WORKSPACE"]
    inheritable: bool = False
    delegable: bool = False
    assignable: bool = False


# Only reviewed, scope-bound routes may be assigned to a custom role.
# An assignment delegate cannot pass on its own assignment capability.
DELEGABLE_ACTIONS = frozenset(
    {
        "conversation.read",
        "conversation.write",
        "handoff.manage",
        "ticket.manage",
        "ticket.read",
        "knowledge.read",
        "approval.read",
        "team.read",
        "team.task.read",
        "application.experience.read",
        "metric.read",
    }
)
WORKSPACE_ACTIONS = DELEGABLE_ACTIONS | {
    "role.assign",
    "settings.read",
    "approval.process",
    "approval.submit",
    "team.task.submit",
    "team.task.control",
    "team.task.review",
}
_INHERITABLE = {"workspace.metadata.read", "authorization.catalog.read"}
_TENANT = _INHERITABLE | {
    "member.read",
    "member.manage",
    "role.read",
    "role.manage",
    "session.self",
    "session.read",
    "session.revoke",
    "credential.read",
    "credential.manage",
    "settings.manage",
    "identity.manage",
    "platform.admin",
    "extension.manage",
    "model.manage",
    "tool.manage",
    "execution.manage",
    "execution.audit",
}
ACTION_REGISTRY = {
    code: ActionDefinition(
        description=description,
        scope="TENANT" if code in _TENANT else "WORKSPACE",
        inheritable=code in _INHERITABLE,
        delegable=code in DELEGABLE_ACTIONS,
        assignable=code in WORKSPACE_ACTIONS,
    )
    for code, description in PERMISSIONS.items()
}

_VIEWER = {
    "platform.read",
    "workspace.metadata.read",
    "authorization.catalog.read",
    "session.self",
    "conversation.read",
    "agent.read",
    "knowledge.read",
    "knowledge.browse",
    "ticket.read",
    "approval.read",
    "evaluation.read",
    "observability.read",
    "application.experience.read",
    "skill.read",
    "tool.read",
    "model.read",
    "channel.read",
    "memory.browse",
    "team.read",
    "team.task.read",
    "application.read",
    "open-platform.read",
    "monitoring.read",
    "settings.read",
    "runtime.read",
    "metric.read",
}
_OPERATOR = _VIEWER | {
    "platform.operate",
    "conversation.write",
    "handoff.manage",
    "ticket.manage",
    "skill.test",
    "confirmation.decide",
    "approval.submit",
    "approval.process",
    "model.invoke",
    "memory.manage",
    "team.task.manage",
    "team.task.submit",
    "team.task.control",
    "team.task.review",
    "application.run",
    "runtime.run",
}
_ADMIN = _OPERATOR | {
    "platform.admin",
    "member.read",
    "member.manage",
    "role.read",
    "role.manage",
    "role.assign",
    "session.read",
    "session.revoke",
    "credential.read",
    "credential.manage",
    "agent.manage",
    "agent.publish",
    "knowledge.manage",
    "knowledge.publish",
    "knowledge.acl.manage",
    "model.manage",
    "tool.manage",
    "channel.manage",
    "evaluation.run",
    "evaluation.manage",
    "audit.read",
    "extension.read",
    "extension.manage",
    "approval.manage",
    "memory.read",
    "skill.manage",
    "skill.publish",
    "handoff.override",
    "team.manage",
    "application.manage",
    "application.publish",
    "open-platform.manage",
    "identity.manage",
    "monitoring.manage",
    "settings.manage",
    "execution.manage",
    "execution.audit",
    "metric.seal",
}

ROLE_PERMISSIONS = {
    "admin": frozenset(_ADMIN),
    "operator": frozenset(_OPERATOR),
    "viewer": frozenset(_VIEWER),
}


def permissions_for(role: str | None) -> frozenset[str]:
    return ROLE_PERMISSIONS.get(role or "", frozenset())
