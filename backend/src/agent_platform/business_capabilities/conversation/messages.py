"""Messages shared by runtime history, business ledger and outgoing channels."""

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.business_capabilities.service_messages import service_text
from agent_platform.core_platform.platform_services.i18n import customer_language
from agent_platform.core_platform.platform_services.persistence.store import one


def transition_text(operation: str, language: str | None, text: str) -> str:
    return service_text.text(operation, customer_language(language, text))


async def conversation_language(c: AsyncConnection, tenant: str, row: dict) -> str:
    """Resolve a scoped conversation's agent preference before inferring from user text."""
    language = None
    if row.get("agent_id"):
        version = await one(
            c,
            """SELECT v.config->>'reply_language' AS language
            FROM agents a JOIN agent_versions v ON v.agent_id=a.id
            AND v.version=COALESCE(:version, a.published_version)
            WHERE a.id=:aid AND a.tenant_id=:tenant""",
            version=row.get("agent_version"),
            aid=row["agent_id"],
            tenant=tenant,
        )
        language = version and version["language"]
    recent = None
    if not language or language == "auto":
        recent = await one(
            c,
            """SELECT left(content, 1000) AS text FROM conversation_messages
            WHERE conversation_id=:cid AND role='user'
            ORDER BY seq DESC LIMIT 1""",
            cid=row["id"],
        )
    return customer_language(language, recent["text"] if recent else "")
