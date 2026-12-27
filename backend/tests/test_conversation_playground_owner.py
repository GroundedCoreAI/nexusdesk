"""Playground conversations are console chats, so they need a human owner.

A playground row created by a service token carries no principal, and the
ownership gate never treats an unowned playground row as shared with the scope.
Such a row could therefore be created but never reopened, which is why the
creation itself is refused before any row is written.
"""

import pytest

from agent_platform.business_capabilities.conversation.service import ConversationService
from agent_platform.core_platform.platform_services.persistence.store import DomainError

pytestmark = pytest.mark.asyncio


async def test_playground_creation_without_an_owner_is_refused():
    # No engine is passed: the guard runs before the transaction opens, so this
    # also proves no insert is ever attempted for an ownerless playground row.
    service = ConversationService(engine=None)

    with pytest.raises(DomainError) as refused:
        await service.create("tenant", "actor", "playground-1", "agent-1", source="playground")

    assert refused.value.code == "playground_owner_required"
    assert refused.value.status == 403


async def test_missing_playground_agent_is_reported_before_the_owner_check():
    service = ConversationService(engine=None)

    with pytest.raises(DomainError) as refused:
        await service.create("tenant", "actor", "playground-1", source="playground")

    assert refused.value.code == "playground_agent_required"
    assert refused.value.status == 422
