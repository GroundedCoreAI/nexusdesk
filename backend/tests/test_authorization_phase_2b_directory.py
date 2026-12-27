from asyncio import gather, to_thread
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from alembic.config import Config
from alembic.script import ScriptDirectory
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from test_access_control import activate, invite
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_platform_postgres import platform as _platform
from test_ticket_migrations import migrate, query

from agent_platform.core_platform.platform_services.identity.directory import (
    DirectoryBinding,
    DirectoryNode,
    DirectoryRepository,
    DirectorySnapshot,
)

migration_database = _migration_database
platform = _platform

REVISION = "0086_directory_projection"


def test_directory_revision_has_one_parent():
    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    assert len(scripts.get_heads()) == 1
    assert scripts.get_revision("0087_knowledge_org_subjects").down_revision == REVISION
    assert scripts.get_revision(REVISION).down_revision == "0085_knowledge_acl"


def test_directory_rejects_cycle_and_wide_external_id():
    with pytest.raises(ValidationError, match="128 bytes"):
        DirectoryNode(external_id="界" * 43, kind="DEPARTMENT")

    with pytest.raises(ValidationError, match="HIERARCHY_CYCLE"):
        DirectorySnapshot(
            event_id="cycle",
            cursor=1,
            observed_at=datetime.now(UTC) - timedelta(seconds=1),
            nodes=(
                DirectoryNode(external_id="a", kind="DEPARTMENT", parent="b"),
                DirectoryNode(external_id="b", kind="DEPARTMENT", parent="a"),
            ),
        )


@pytest_asyncio.fixture
async def directory(migration_database):
    await to_thread(migrate, migration_database, REVISION)
    engine = _engine(migration_database)
    try:
        yield engine
    finally:
        await engine.dispose()


async def _users(engine, *users):
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO enterprise_users (tenant_id, id, name) VALUES (:tenant, :id, 'Test')"
            ),
            [{"tenant": tenant, "id": user_id} for tenant, user_id in users],
        )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_tenant_identity_reporting_and_management_audit(directory):
    now = datetime.now(UTC)
    repository = DirectoryRepository(directory, max_age=timedelta(seconds=60), clock=lambda: now)
    a = DirectoryBinding(tenant="a", namespace="test", stream="main")
    b = DirectoryBinding(tenant="b", namespace="test", stream="main")
    a_member, b_member, reporter = uuid4(), uuid4(), uuid4()
    await _users(directory, ("a", a_member), ("a", reporter), ("b", b_member))
    snapshot = {
        "event_id": "private-event-id",
        "cursor": 1,
        "observed_at": now,
        "nodes": [{"external_id": "dept-01", "kind": "DEPARTMENT"}],
    }
    for binding, member in ((a, a_member), (b, b_member)):
        assert (
            await repository.sync(
                binding,
                snapshot | {"memberships": [{"external_id": "dept-01", "user_id": member}]},
            )
        ).reason == "APPLIED"
    a_proof = await repository.membership(a, a_member)
    b_proof = await repository.membership(b, b_member)
    assert len(a_proof.subjects) == len(b_proof.subjects) == 1
    assert a_proof.subjects.isdisjoint(b_proof.subjects)
    assert (await repository.membership(a, b_member)).reason == "MEMBERSHIP_SCOPE_MISMATCH"

    foreign = await repository.sync(
        a, snapshot | {"cursor": 2, "reporting": [{"user_id": reporter, "manager_id": b_member}]}
    )
    assert foreign.reason == "MEMBERSHIP_SCOPE_MISMATCH"
    assert foreign.revision == a_proof.revision
    foreign_parent = await repository.sync(
        a,
        snapshot
        | {
            "cursor": 2,
            "nodes": [{"external_id": "dept-01", "kind": "DEPARTMENT", "parent": str(b_member)}],
        },
    )
    assert foreign_parent.reason == "MEMBERSHIP_SCOPE_MISMATCH"
    assert foreign_parent.revision == a_proof.revision

    await repository.sync(
        a, snapshot | {"cursor": 2, "reporting": [{"user_id": reporter, "manager_id": a_member}]}
    )
    assert (await repository.membership(a, reporter)).subjects == frozenset()
    async with directory.connect() as connection:
        events = (
            await connection.execute(
                text("""
                    SELECT reason, cursor, revision FROM directory_sync_audit
                    WHERE tenant_id = 'a' ORDER BY id
                """)
            )
        ).all()
    assert events == [
        ("APPLIED", 1, 1),
        ("MEMBERSHIP_SCOPE_MISMATCH", 1, 1),
        ("MEMBERSHIP_SCOPE_MISMATCH", None, 1),
        ("APPLIED", 2, 2),
    ]


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_removal_duplicate_conflict_recovery_and_live_revision(directory):
    now = datetime.now(UTC)
    repository = DirectoryRepository(directory, max_age=timedelta(seconds=60), clock=lambda: now)
    binding = DirectoryBinding(tenant="tenant", namespace="test", stream="main")
    user = uuid4()
    await _users(directory, ("tenant", user))
    add = {
        "event_id": "add",
        "cursor": 9,
        "observed_at": now,
        "nodes": [{"external_id": "old", "kind": "DEPARTMENT"}],
        "memberships": [{"external_id": "old", "user_id": user}],
    }
    remove = {"event_id": "remove", "cursor": 10, "observed_at": now}
    await repository.sync(binding, add)
    original = await repository.membership(binding, user)
    assert original.revision == 1 and original.subjects

    first, second = await gather(repository.sync(binding, remove), repository.sync(binding, remove))
    assert {first.reason, second.reason} == {"APPLIED", "DUPLICATE"}
    assert first.cursor == second.cursor == 10 and first.revision == second.revision == 2
    reordered = await repository.sync(binding, add)
    assert (reordered.reason, reordered.cursor, reordered.revision) == ("REORDERED", 10, 2)

    restarted = DirectoryRepository(directory, max_age=timedelta(seconds=60), clock=lambda: now)
    proof = await restarted.membership(binding, user)
    assert proof.revision == 2 and proof.subjects == frozenset()
    async with directory.connect() as connection:
        tombstone = await connection.scalar(
            text("SELECT removed_cursor FROM directory_memberships")
        )
    assert tombstone == 10

    assert (await repository.sync(binding, remove | {"event_id": "conflict"})).reason == (
        "MEMBERSHIP_EVENT_CONFLICT"
    )
    proof = await restarted.membership(binding, user)
    assert proof.reason == "MEMBERSHIP_STALE" and proof.revision == 3 and not proof.subjects

    recover = add | {"event_id": "recover", "cursor": 11}
    assert (await repository.sync(binding, recover)).reason == "MEMBERSHIP_STALE"
    assert (await repository.sync(binding, recover, authoritative_resync=True)).reason == "APPLIED"
    assert (await restarted.membership(binding, user)).subjects == original.subjects
    now += timedelta(seconds=61)
    assert (await restarted.membership(binding, user)).reason == "MEMBERSHIP_STALE"


@pytest.mark.postgres
def test_directory_clean_reversible_and_populated_downgrade_guard(migration_database):
    migrate(migration_database, REVISION)
    migrate(migration_database, "0085_knowledge_acl", "downgrade")
    query(
        migration_database,
        "INSERT INTO enterprise_users (id, tenant_id, name) VALUES (gen_random_uuid(), 'old', 'Old')",
    )
    migrate(migration_database, REVISION)
    assert (
        query(migration_database, "SELECT name FROM enterprise_users WHERE tenant_id='old'")[0][0]
        == "Old"
    )
    query(
        migration_database,
        "INSERT INTO directory_sources (tenant_id, namespace, stream) VALUES ('a','s','m')",
    )
    result = migrate(migration_database, "0085_knowledge_acl", "downgrade", success=False)
    assert "Directory projection exists" in result.stderr
    assert query(migration_database, "SELECT count(*) FROM directory_sources")[0][0] == 1


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_membership_expiry_and_live_user_status(directory):
    now = datetime.now(UTC)
    repository = DirectoryRepository(directory, max_age=timedelta(seconds=60), clock=lambda: now)
    binding = DirectoryBinding(tenant="tenant", namespace="test", stream="main")
    user = uuid4()
    await _users(directory, ("tenant", user))
    assert (await repository.membership(binding, user)).reason == "MEMBERSHIP_STALE"
    assert (
        await repository.sync(
            binding,
            {
                "event_id": "add",
                "cursor": 1,
                "observed_at": now,
                "nodes": [{"external_id": "dept", "kind": "DEPARTMENT"}],
                "memberships": [
                    {
                        "external_id": "dept",
                        "user_id": user,
                        "valid_until": now + timedelta(seconds=1),
                    }
                ],
            },
        )
    ).reason == "APPLIED"
    original = await repository.membership(binding, user)
    assert original.subjects
    renamed_kind = await repository.sync(
        binding,
        {
            "event_id": "change-node-type",
            "cursor": 2,
            "observed_at": now,
            "nodes": [{"external_id": "dept", "kind": "ORGANIZATION"}],
        },
    )
    assert renamed_kind.reason == "MEMBERSHIP_EVENT_CONFLICT"
    assert (await repository.membership(binding, user)) == original
    now += timedelta(seconds=1)
    expired = await repository.membership(binding, user)
    assert expired.reason == "READY" and not expired.subjects
    async with directory.begin() as connection:
        await connection.execute(
            text("UPDATE enterprise_users SET enabled = false WHERE id = :id"),
            {"id": user},
        )
    disabled = await repository.membership(binding, user)
    assert disabled.reason == "MEMBERSHIP_SCOPE_MISMATCH" and disabled.revision > original.revision


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_off_rejects_org_subjects_at_both_http_boundaries_without_rows(platform):
    client, runtime, settings = platform
    async with runtime.repository.engine.connect() as connection:
        initial = await connection.scalar(
            text("SELECT count(*) FROM resource_grants WHERE tenant_id=:tenant"),
            {"tenant": settings.tenant_id},
        )
    admin = "phase-2b-admin"
    member = await invite(client, admin, "admin")
    _, headers = await activate(client, admin, member["temporary_password"])
    headers |= {"X-Workspace-ID": "default"}
    for subject_type in ("ORGANIZATION", "DEPARTMENT"):
        subject = {"subject_type": subject_type, "subject_id": str(uuid4()), "effect": "ALLOW"}
        grant = await client.post(
            "/api/v1/authorization/grants",
            headers=headers,
            json=subject
            | {
                "resource_id": "ticket.lookup",
                "resource_version": "1",
                "effective_at": datetime.now(UTC).isoformat(),
                "reason": "BASELINE",
            },
        )
        knowledge = await client.post(
            "/api/v1/knowledge-workspace/acl/bindings",
            headers=headers | {"Idempotency-Key": str(uuid4())},
            json=subject | {"target_kind": "KB", "target_id": str(uuid4()), "action": "READ"},
        )
        for result in (grant, knowledge):
            assert result.status_code == 422, result.text
            assert [issue["loc"] for issue in result.json()["detail"]] == [["body", "subject_type"]]

    async with runtime.repository.engine.connect() as connection:
        scope = {"tenant": settings.tenant_id}
        grants = await connection.scalar(
            text("SELECT count(*) FROM resource_grants WHERE tenant_id = :tenant"), scope
        )
        acl = await connection.scalar(
            text("SELECT count(*) FROM knowledge_acl_bindings WHERE tenant_id = :tenant"), scope
        )
        assert grants == initial and acl == 0


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_audit_write_failure_rolls_back_snapshot_and_revision(directory):
    now = datetime.now(UTC)
    repository = DirectoryRepository(directory, max_age=timedelta(seconds=60), clock=lambda: now)
    binding = DirectoryBinding(tenant="tenant", namespace="test", stream="main")
    user = uuid4()
    await _users(directory, ("tenant", user))
    snapshot = {"event_id": "create", "observed_at": now, "cursor": 1}
    await repository.sync(binding, snapshot)
    baseline = await repository.membership(binding, user)
    async with directory.begin() as connection:
        await connection.execute(
            text("ALTER TABLE directory_sync_audit ADD CHECK (cursor IS DISTINCT FROM 2)")
        )
    with pytest.raises(IntegrityError):
        await repository.sync(
            binding,
            snapshot
            | {
                "event_id": "add",
                "cursor": 2,
                "nodes": [{"external_id": "dept", "kind": "DEPARTMENT"}],
                "memberships": [{"external_id": "dept", "user_id": user}],
            },
        )
    assert (await repository.membership(binding, user)) == baseline
    async with directory.connect() as connection:
        assert await connection.scalar(text("SELECT cursor FROM directory_sources")) == 1
        assert await connection.scalar(text("SELECT count(*) FROM directory_nodes")) == 0
        assert await connection.scalar(text("SELECT count(*) FROM directory_sync_audit")) == 1


@pytest.mark.postgres
def test_organization_acl_schema_retains_populated_bindings_on_rollback(migration_database):
    revision = "0087_knowledge_org_subjects"
    migrate(migration_database, revision)
    migrate(migration_database, REVISION, "downgrade")
    migrate(migration_database, revision)
    query(
        migration_database,
        """INSERT INTO knowledge_acl_revisions(tenant_id,business_id,workspace_id)
           VALUES ('tenant','business','workspace')""",
    )
    query(
        migration_database,
        """INSERT INTO knowledge_acl_bindings
             (id,tenant_id,business_id,workspace_id,target_kind,target_id,subject_type,
              subject_id,action,effect,created_by,updated_by)
           VALUES (gen_random_uuid(),'tenant','business','workspace','KB',gen_random_uuid(),
              'DEPARTMENT',gen_random_uuid()::text,'READ','ALLOW',gen_random_uuid(),gen_random_uuid())""",
    )
    result = migrate(migration_database, REVISION, "downgrade", success=False)
    assert "Organization ACL bindings exist" in result.stderr
    assert query(migration_database, "SELECT count(*) FROM knowledge_acl_bindings")[0][0] == 1
