"""System binding and private workspace assistant sessions."""

from uuid import UUID

from agent_platform.core_platform.authorization.bindings import live_actions
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many, one
from agent_platform.core_platform.platform_services.platform_settings.managed import read_group

PREFIX = "pa7-"

CANDIDATES = """
SELECT a.id,a.name,a.published_version,
 coalesce(v.config->>'resource_mode','manual') AS resource_mode,
 coalesce(v.config->'engine'->>'engine_id','react') AS engine_id
FROM agents a JOIN agent_versions v ON v.agent_id=a.id AND v.version=a.published_version
WHERE a.tenant_id=:tenant AND a.business_id=:business AND a.workspace_id=:workspace
AND NOT a.archived AND a.work_enabled
"""


def is_session(conv):
    return conv.get("channel") == "workspace" and str(conv.get("external_id")).startswith(PREFIX)


def params(identity):
    if not identity:
        raise DomainError("assistant_login_required", 403)
    return {
        "tenant": identity.tenant_id,
        "business": identity.business_id,
        "workspace": identity.workspace_id,
    }


async def candidates(conn, identity):
    scope = params(identity)
    if "agent.read" not in await live_actions(conn, identity):
        raise DomainError("IAM_DENY", 403)
    return await many(conn, CANDIDATES + " ORDER BY resource_mode,a.name,a.id", **scope)


async def resolve(conn, settings, identity):
    scope = params(identity)
    if "runtime.run" not in await live_actions(conn, identity):
        raise DomainError("IAM_DENY", 403)
    values = (await read_group(conn, settings, "general", identity))["values"]
    aid = values["assistantAgentId"]
    if not values["assistant"] or not aid:
        return None
    return await one(conn, CANDIDATES + " AND a.id=:aid", aid=UUID(aid), **scope)


async def history(conn, identity):
    scope = params(identity)
    if "conversation.read" not in await live_actions(conn, identity):
        return []
    return await many(
        conn,
        """SELECT c.id,c.agent_id,c.updated_at,
      (SELECT left(m.content,60) FROM conversation_messages m
       WHERE m.conversation_id=c.id AND m.role='user' ORDER BY m.seq LIMIT 1) AS title
      FROM runtime_conversations c
      WHERE c.tenant_id=:tenant AND c.business_id=:business AND c.workspace_id=:workspace
      AND c.authorization_owner_id=:owner AND c.channel='workspace'
      AND c.external_id LIKE :pattern ORDER BY c.updated_at DESC LIMIT 100""",
        **scope,
        owner=identity.principal_id,
        pattern=PREFIX + "%",
    )


async def validate_session(conn, settings, identity, conversation) -> None:
    if not is_session(conversation):
        return
    agent = await resolve(conn, settings, identity)
    if (
        not agent
        or agent["id"] != conversation["agent_id"]
        or conversation["authorization_owner_id"] != identity.principal_id
    ):
        raise DomainError("assistant_unavailable", 409)
