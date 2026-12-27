from agent_platform.core_platform.platform_services.identity.permissions import (
    ROLE_PERMISSIONS,
    permissions_for,
)


def test_fixed_role_permission_mapping():
    assert permissions_for("admin") == ROLE_PERMISSIONS["admin"]
    assert "member.manage" in permissions_for("admin")
    assert "member.manage" not in permissions_for("operator")
    assert "conversation.write" in permissions_for("operator")
    assert "conversation.write" not in permissions_for("viewer")
    assert "session.self" in permissions_for("viewer")
    assert permissions_for(None) == frozenset()
