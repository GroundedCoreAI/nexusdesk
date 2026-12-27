"""Keep legacy paths outside enrolled Knowledge content."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

# Correlated predicates for the owning library (k) and document (d) rows.
PROTECTED_LIBRARY = """
    EXISTS (
        SELECT 1 FROM knowledge_acl_enrollments e
        WHERE e.tenant_id=k.tenant_id AND e.business_id=k.business_id
          AND e.workspace_id=k.workspace_id
          AND (e.kb_id=k.id OR EXISTS (
              SELECT 1 FROM knowledge_links source
              JOIN knowledge_links protected_link ON source.document_id=protected_link.document_id
              WHERE source.kb_id=k.id AND protected_link.kb_id=e.kb_id)))
"""

PROTECTED_DOCUMENT = """
    EXISTS (
        SELECT 1 FROM knowledge_acl_enrollments e
        JOIN knowledge_links protected_link ON protected_link.kb_id=e.kb_id
        WHERE protected_link.document_id=d.id
          AND e.tenant_id=d.tenant_id AND e.business_id=d.business_id
          AND e.workspace_id=d.workspace_id)
"""
LEGACY_LIBRARY = " AND NOT " + PROTECTED_LIBRARY
LEGACY_DOCUMENT = " AND NOT " + PROTECTED_DOCUMENT

# Tasks can reference a KB directly, a document, or a KB in stored configuration.
LEGACY_TASK = f"""
    AND NOT EXISTS (
        SELECT 1 FROM knowledge_bases k WHERE k.tenant_id=task.tenant_id
          AND k.business_id=task.business_id AND k.workspace_id=task.workspace_id
          AND ((task.kind='index' AND k.id=task.resource_id)
            OR k.id::text IN (task.config->>'kb_id',task.config#>>'{{reprocess,library_id}}'))
          AND {PROTECTED_LIBRARY})
    AND NOT EXISTS (
        SELECT 1 FROM knowledge_documents d WHERE task.kind IN ('parse','preview')
          AND d.id=task.resource_id AND d.tenant_id=task.tenant_id
          AND d.business_id=task.business_id AND d.workspace_id=task.workspace_id
          AND {PROTECTED_DOCUMENT})
"""

# Review KB and document references are independently nullable.
LEGACY_REVIEW = f"""
    AND NOT EXISTS (
        SELECT 1 FROM knowledge_bases k
        WHERE k.tenant_id=r.tenant_id AND k.id=r.kb_id AND {PROTECTED_LIBRARY})
    AND NOT EXISTS (
        SELECT 1 FROM knowledge_documents d
        WHERE d.tenant_id=r.tenant_id AND d.id=r.document_id AND {PROTECTED_DOCUMENT})
"""


async def require_legacy_libraries(
    connection: AsyncConnection, tenant: str, library_ids: Sequence[UUID]
) -> None:
    blocked = await one(
        connection,
        f"""SELECT 1 FROM knowledge_bases k
            WHERE k.tenant_id=:tenant AND k.id=ANY(CAST(:ids AS uuid[]))
            AND {PROTECTED_LIBRARY} LIMIT 1""",
        tenant=tenant,
        ids=list(library_ids),
    )
    if blocked:
        raise DomainError("not_found", 404)


async def require_legacy_documents(
    connection: AsyncConnection, tenant: str, document_ids: Sequence[UUID]
) -> None:
    blocked = await one(
        connection,
        f"""SELECT 1 FROM knowledge_documents d
            WHERE d.tenant_id=:tenant AND d.id=ANY(CAST(:ids AS uuid[]))
            AND {PROTECTED_DOCUMENT} LIMIT 1""",
        tenant=tenant,
        ids=list(document_ids),
    )
    if blocked:
        raise DomainError("not_found", 404)
