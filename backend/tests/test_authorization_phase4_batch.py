"""Phase 4 batch tests."""

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from authorization_phase4_fixtures import NOW, OTHER, SCOPE, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)

migration_database = _migration_database


def test_p4_ut02_preview_digest_preserves_order_and_canonical_fields():
    from agent_platform.core_platform.authorization.bulk_governance import batch_digest

    assert batch_digest({"b": 2, "a": 1}) == batch_digest({"a": 1, "b": 2})
    assert batch_digest([{"a": 1}, {"a": 2}]) != batch_digest([{"a": 2}, {"a": 1}])


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_it02_batch_fault_rolls_back_then_replays_once(migration_database):
    from agent_platform.core_platform.authorization.bindings import RunIdentity
    from agent_platform.core_platform.authorization.bulk_governance import (
        BatchInput,
        BulkGovernance,
        GrantBatchStore,
        GrantOperation,
    )
    from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine)
        repository = GrantRepository(engine)
        service = BulkGovernance(engine, GrantBatchStore(repository))
        viewer = uuid4()
        async with engine.begin() as conn:
            await execute(
                conn,
                """INSERT INTO enterprise_users(id,tenant_id,name)
                   VALUES(:u,:t,'Grant viewer')""",
                u=viewer,
                t=SCOPE.tenant_id,
            )
            await execute(
                conn,
                "SELECT assign_builtin_role(:u,'viewer',:business,:workspace)",
                u=viewer,
                business=SCOPE.business_id,
                workspace=SCOPE.workspace_id,
            )
        identity = RunIdentity(**SCOPE.model_dump(), principal_id=str(viewer), role="viewer")
        before = await repository.evaluate_exact(
            identity,
            "tool:customer.ticket.lookup",
            "v1",
            "TOOL",
            "INVOKE",
        )
        assert not before.allowed
        grants = [
            GrantInput(
                subject_type="ROLE",
                subject_id=role,
                resource_id="tool:customer.ticket.lookup",
                resource_version="v1",
                effect="ALLOW",
                reason="FIXTURE",
                effective_at=NOW - timedelta(days=1),
            )
            for role in ("viewer", "operator")
        ]
        batch = BatchInput[GrantOperation](
            operations=[{"operation": "create", "grant": g} for g in grants]
        )
        preview = await service.preview(SCOPE, actor, batch)
        parallel_preview = await service.preview(SCOPE, actor, batch)
        changed = batch.model_copy(update={"operations": list(reversed(batch.operations))})
        with pytest.raises(DomainError, match="BATCH_PREVIEW_STALE"):
            await service.commit(SCOPE, actor, changed, preview.id, uuid4())
        async with engine.begin() as conn:
            await execute(
                conn,
                """CREATE FUNCTION test_batch_fault() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN
                        IF EXISTS (SELECT FROM roles WHERE tenant_id=NEW.tenant_id
                            AND code='operator' AND id::text=NEW.subject_id)
                        THEN RAISE EXCEPTION 'fixture fault'; END IF;
                        RETURN NEW;
                    END $$""",
            )
            await execute(
                conn,
                """CREATE TRIGGER test_batch_fault BEFORE INSERT ON resource_grants
                   FOR EACH ROW EXECUTE FUNCTION test_batch_fault()""",
            )
        replay = uuid4()
        with pytest.raises(DomainError, match="BATCH_COMMIT_FAILED"):
            await service.commit(SCOPE, actor, batch, preview.id, replay)
        async with engine.begin() as conn:
            assert (await one(conn, "SELECT count(*) AS n FROM resource_grants"))["n"] == 0
            revision = await one(
                conn,
                "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:t",
                t=SCOPE.tenant_id,
            )
            assert (revision["revision"] if revision else 0) == preview.revision
            assert (
                await one(
                    conn,
                    """SELECT count(*) AS n FROM audit_records
                    WHERE action='authorization.bulk.commit' AND details->>'outcome'='failed'""",
                )
            )["n"] == 1
            await execute(conn, "DROP TRIGGER test_batch_fault ON resource_grants")
        result, retry = await asyncio.gather(
            service.commit(SCOPE, actor, batch, preview.id, replay),
            service.commit(SCOPE, actor, batch, preview.id, replay),
        )
        assert retry == result
        assert len(result.ids) == 2
        assert result.changed == [True, True]
        assert result.revision == preview.revision + 1
        intended_expiry = grants[0].model_copy(update={"expires_at": NOW + timedelta(days=1)})
        incompatible = BatchInput[GrantOperation](
            operations=[{"operation": "create", "grant": intended_expiry}]
        )
        with pytest.raises(DomainError, match="BATCH_GRANT_CONFLICT"):
            await service.preview(SCOPE, actor, incompatible)
        same = BatchInput[GrantOperation](operations=[{"operation": "create", "grant": grants[0]}])
        noop_preview = await service.preview(SCOPE, actor, same)
        noop = await service.commit(SCOPE, actor, same, noop_preview.id, uuid4())
        assert noop.revision == result.revision and noop.changed == [False]
        after = await repository.evaluate_exact(
            identity,
            "tool:customer.ticket.lookup",
            "v1",
            "TOOL",
            "INVOKE",
        )
        assert after.allowed and after.revision == result.revision > before.revision
        with pytest.raises(DomainError, match="BATCH_PREVIEW_STALE"):
            await service.commit(SCOPE, actor, batch, preview.id, uuid4())
        with pytest.raises(DomainError, match="BATCH_PREVIEW_STALE"):
            await service.commit(SCOPE, actor, batch, parallel_preview.id, uuid4())
        async with engine.connect() as conn:
            assert (await one(conn, "SELECT count(*) AS n FROM resource_grants"))["n"] == 2
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_knowledge_batch_protects_delegation_and_uses_one_acl_revision(migration_database):
    from agent_platform.business_capabilities.knowledge.acl_governance import (
        KnowledgeBatchStore,
        KnowledgeOperation,
    )
    from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
    from agent_platform.core_platform.authorization.bulk_governance import (
        BatchInput,
        BulkGovernance,
    )

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        await seed_scope(engine)
        user = uuid4()
        kb_id = uuid4()
        organizational_binding = uuid4()
        delegate = Principal(
            SCOPE.tenant_id,
            "operator",
            "delegate",
            user_id=str(user),
            auth_source="sso",
            session_id=str(uuid4()),
        )
        async with engine.begin() as conn:
            await execute(
                conn,
                """INSERT INTO enterprise_users(id,tenant_id,name)
                   VALUES(:u,:t,'Delegated fixture')""",
                u=user,
                t=SCOPE.tenant_id,
            )
            await execute(
                conn,
                "SELECT assign_builtin_role(:u,'operator',:business,:workspace)",
                u=user,
                business=SCOPE.business_id,
                workspace=SCOPE.workspace_id,
            )
            await execute(
                conn,
                """INSERT INTO authorization_governance_delegations
                    (tenant_id,business_id,workspace_id,user_id,operation,expires_at)
                    VALUES(:t,:b,'a',:u,'batch.preview',now()+interval '1 day'),
                          (:t,:b,'a',:u,'batch.commit',now()+interval '1 day')""",
                u=user,
                t=SCOPE.tenant_id,
                b=SCOPE.business_id,
            )
            await execute(
                conn,
                """INSERT INTO knowledge_bases(id,tenant_id,business_id,workspace_id,name)
                   VALUES(:id,:t,:b,'a','Fixture KB')""",
                id=kb_id,
                t=SCOPE.tenant_id,
                b=SCOPE.business_id,
            )
            await execute(
                conn,
                """INSERT INTO knowledge_acl_revisions(tenant_id,business_id,workspace_id)
                    VALUES(:t,:b,'a')""",
                t=SCOPE.tenant_id,
                b=SCOPE.business_id,
            )
            await execute(
                conn,
                """INSERT INTO knowledge_acl_bindings
                    (id,tenant_id,business_id,workspace_id,target_kind,target_id,
                     subject_type,subject_id,action,effect,created_by,updated_by)
                   VALUES(:id,:t,:b,'a','KB',:kb,'ORGANIZATION',:org,'READ','ALLOW',:u,:u)""",
                id=organizational_binding,
                t=SCOPE.tenant_id,
                b=SCOPE.business_id,
                kb=kb_id,
                org=str(uuid4()),
                u=user,
            )
        batch = BatchInput[KnowledgeOperation](
            operations=[
                {
                    "operation": "create",
                    "binding": {
                        "target_kind": "KB",
                        "target_id": kb_id,
                        "subject_type": "ROLE",
                        "subject_id": "viewer",
                        "action": action,
                        "effect": "ALLOW",
                    },
                }
                for action in ("READ", "SEARCH")
            ]
        )
        service = BulkGovernance(engine, KnowledgeBatchStore(AclRepository(engine)))
        with pytest.raises(DomainError, match="BATCH_NOT_AVAILABLE"):
            await service.preview(OTHER, delegate, batch)
        organizational_change = BatchInput[KnowledgeOperation](
            operations=[{"operation": "revoke", "id": organizational_binding}]
        )
        with pytest.raises(DomainError, match="BATCH_NOT_AVAILABLE"):
            await service.preview(SCOPE, delegate, organizational_change)
        preview = await service.preview(SCOPE, delegate, batch)
        result = await service.commit(SCOPE, delegate, batch, preview.id, uuid4())
        assert result.revision == preview.revision + 1
        assert len(result.ids) == 2
        async with engine.begin() as conn:
            await execute(
                conn,
                "UPDATE authorization_governance_delegations SET revoked_at=now() WHERE user_id=:u",
                u=user,
            )
        with pytest.raises(DomainError, match="BATCH_NOT_AVAILABLE"):
            await service.preview(SCOPE, delegate, batch)
    finally:
        await engine.dispose()


def test_p4_batch_digest_keeps_json_types_unicode_and_null_distinct():
    from agent_platform.core_platform.authorization.bulk_governance import batch_digest

    assert batch_digest({"范围": [None, True]}) == batch_digest({"\u8303\u56f4": [None, True]})
    assert batch_digest({"范围": [None, True]}) != batch_digest({"范围": [None, 1]})
    assert batch_digest({"expires_at": None}) != batch_digest({})
