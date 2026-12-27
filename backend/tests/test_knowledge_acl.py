from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from agent_platform.business_capabilities.knowledge.acl import (
    AclBinding,
    AclBindingKey,
    evaluate_acl,
)
from agent_platform.extension_contracts import BusinessScope

SCOPE = BusinessScope(tenant_id="tenant", business_id="business", workspace_id="workspace")
NOW = datetime(2026, 12, 5, tzinfo=UTC)
USER = uuid4()
LIBRARY_A, LIBRARY_B, DOCUMENT = uuid4(), uuid4(), uuid4()


def binding(target: UUID, *, kind="KB", effect="ALLOW", **overrides) -> AclBinding:
    data = {
        "target_kind": kind,
        "target_id": target,
        "subject_type": "USER",
        "subject_id": str(USER),
        "action": "READ",
        "effect": effect,
    }
    key = AclBindingKey.model_validate(data | overrides.pop("key_overrides", {}))
    return AclBinding(id=uuid4(), scope=SCOPE, key=key, **overrides)


def decide(rules, *, library=LIBRARY_A, linked=True, action="READ", role="viewer", scope=SCOPE):
    return evaluate_acl(
        rules,
        scope=scope,
        kb_id=library,
        document_id=DOCUMENT,
        linked=linked,
        user_id=USER,
        role=role,
        action=action,
        now=NOW,
    )


def test_empty_protected_acl_denies_without_matches():
    decision = decide([])
    assert decision.reason == "ACL_DENY"
    assert not decision.allowed
    assert decision.matched_ids == ()


def test_kb_deny_is_local_but_document_deny_applies_to_every_path():
    allow_a = binding(LIBRARY_A)
    allow_b = binding(LIBRARY_B)
    deny_b = binding(LIBRARY_B, effect="DENY")
    rules = [allow_a, allow_b, deny_b]
    assert decide(rules).matched_ids == (allow_a.id,)
    assert decide(rules).allowed
    denied = decide(rules, library=LIBRARY_B)
    assert not denied.allowed
    assert set(denied.matched_ids) == {allow_b.id, deny_b.id}

    deny_document = binding(DOCUMENT, kind="DOCUMENT", effect="DENY")
    for library, allow in [(LIBRARY_A, allow_a), (LIBRARY_B, allow_b)]:
        denied = decide([allow, deny_document], library=library)
        assert not denied.allowed
        assert set(denied.matched_ids) == {allow.id, deny_document.id}


def test_document_allow_requires_an_independent_linked_library_allow():
    document_allow = binding(DOCUMENT, kind="DOCUMENT")
    assert not decide([document_allow]).allowed
    assert not decide([binding(LIBRARY_A), document_allow], linked=False).allowed
    assert decide([binding(LIBRARY_A), document_allow]).allowed


def test_rules_match_live_role_exact_scope_action_and_lifecycle():
    role_allow = binding(LIBRARY_A, key_overrides={"subject_type": "ROLE", "subject_id": "viewer"})
    assert decide([role_allow]).allowed
    assert not decide([role_allow], role="operator").allowed
    assert not decide([role_allow], action="SEARCH").allowed
    for scope in [
        BusinessScope(tenant_id="other", business_id="business", workspace_id="workspace"),
        BusinessScope(tenant_id="tenant", business_id="other", workspace_id="workspace"),
        BusinessScope(tenant_id="tenant", business_id="business", workspace_id="other"),
    ]:
        assert not decide([role_allow], scope=scope).allowed
    assert not decide([binding(LIBRARY_A, status="REVOKED")]).allowed
    assert not decide([binding(LIBRARY_A, expires_at=NOW)]).allowed
    assert decide([binding(LIBRARY_A, expires_at=NOW + timedelta(seconds=1))]).allowed
    assert decide([binding(LIBRARY_A), binding(LIBRARY_A, effect="DENY", expires_at=NOW)]).allowed


def test_canonical_subject_keys_reject_unapproved_subject_types():
    data = binding(LIBRARY_A).key.model_dump()
    assert AclBindingKey.model_validate(data | {"subject_id": str(USER).upper()}) == (
        AclBindingKey.model_validate(data)
    )
    for override in [
        {"subject_type": "EXTERNAL_GROUP"},
        {"subject_type": "ROLE", "subject_id": "arbitrary"},
        {"subject_id": "not-a-uuid"},
    ]:
        with pytest.raises(ValidationError):
            AclBindingKey.model_validate(data | override)


def test_missing_scope_cannot_match_incomplete_policy_data():
    scope = BusinessScope(tenant_id="tenant")
    rule = binding(LIBRARY_A).model_copy(update={"scope": scope})
    decision = decide([rule], scope=scope)
    assert not decision.allowed
    assert decision.reason == "ACL_SCOPE_MISSING"
    assert decision.matched_ids == ()


def test_organization_rules_require_enabled_fresh_membership_before_matching():
    key = AclBindingKey(
        target_kind="KB",
        target_id=LIBRARY_A,
        subject_type="DEPARTMENT",
        subject_id=str(USER),
        action="READ",
        effect="ALLOW",
    )
    org = AclBinding(id=uuid4(), scope=SCOPE, key=key)
    inputs = {
        "scope": SCOPE,
        "kb_id": LIBRARY_A,
        "document_id": DOCUMENT,
        "linked": True,
        "user_id": USER,
        "role": "viewer",
        "action": "READ",
        "now": NOW,
    }
    off = evaluate_acl([org], **inputs)
    assert (off.allowed, off.reason, off.matched_ids) == (False, "SUBJECT_TYPE_UNSUPPORTED", ())
    stale = evaluate_acl([org], **inputs, organization_enabled=True)
    assert (stale.allowed, stale.reason, stale.matched_ids) == (False, "MEMBERSHIP_NOT_READY", ())
    active = evaluate_acl(
        [org],
        **inputs,
        organization_enabled=True,
        organization_subjects=frozenset({("DEPARTMENT", USER)}),
    )
    assert active.allowed and active.matched_ids == (org.id,)


def test_uuid_roles_deny_across_memberships_without_implicit_viewer() -> None:
    allow, deny = uuid4(), uuid4()
    rules = [
        binding(
            LIBRARY_A,
            effect=effect,
            key_overrides={
                "subject_type": "ROLE",
                "subject_id": str(subject).upper() if isinstance(subject, UUID) else subject,
            },
        )
        for effect, subject in [("ALLOW", allow), ("DENY", deny), ("ALLOW", "viewer")]
    ]

    def check(*ids: UUID) -> bool:
        return evaluate_acl(
            rules,
            scope=SCOPE,
            kb_id=LIBRARY_A,
            document_id=DOCUMENT,
            linked=True,
            user_id=USER,
            role="custom",
            action="READ",
            now=NOW,
            business_roles=frozenset(ids),
        ).allowed

    assert not check()
    assert check(allow)
    assert not check(allow, deny)
    assert not check(uuid4())
