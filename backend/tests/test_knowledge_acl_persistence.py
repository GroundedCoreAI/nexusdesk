from asyncio import gather, to_thread
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from test_authorization_phase_0 import _engine, _seed_workspace
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import head_revision, migrate

from agent_platform.business_capabilities.knowledge.acl import AclBindingKey
from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError

migration_database = _migration_database

pytestmark = [pytest.mark.postgres, pytest.mark.asyncio]


async def test_scoped_create_retry_revoke_and_rollback_retains_rows(migration_database):
    await to_thread(migrate, migration_database, "0084_authorization_grants")
    engine = _engine(migration_database)
    tenant, admin_id, viewer_id, kb_id = "phase-two-acl", uuid4(), uuid4(), uuid4()
    async with engine.begin() as connection:
        await _seed_workspace(connection, tenant)
        for uid, role in ((admin_id, "admin"), (viewer_id, "viewer")):
            await connection.execute(
                text("INSERT INTO enterprise_users(id,tenant_id,name,role) VALUES(:u,:t,:r,:r)"),
                {"u": uid, "t": tenant, "r": role},
            )
        await connection.execute(
            text("INSERT INTO knowledge_bases(id,tenant_id,name) VALUES(:k,:t,'Prior KB')"),
            {"k": kb_id, "t": tenant},
        )
    await engine.dispose()
    await to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    admin = Principal(
        tenant,
        "admin",
        f"enterprise:{admin_id}",
        str(admin_id),
        "local",
        business_id="customer-service",
        workspace_id="default",
    )
    viewer = Principal(
        tenant,
        "admin",
        f"enterprise:{viewer_id}",
        str(viewer_id),
        "local",
        business_id="customer-service",
        workspace_id="default",
    )
    key = AclBindingKey(
        target_kind="KB",
        target_id=kb_id,
        subject_type="USER",
        subject_id=str(viewer_id),
        action="READ",
        effect="ALLOW",
    )
    operation = uuid4()
    try:
        repo = AclRepository(engine)
        with pytest.raises(DomainError, match="ADMIN_REQUIRED"):
            await repo.create(viewer, key, operation)
        incomplete = replace(admin, workspace_id=None)
        with pytest.raises(DomainError, match="ACL_SCOPE_MISSING"):
            await repo.create(incomplete, key, operation)
        with pytest.raises(DomainError, match="ACL_SCOPE_MISSING"):
            await repo.revoke(incomplete, uuid4())
        with pytest.raises(DomainError, match="ACL_EXPIRY_INVALID"):
            await repo.create(admin, key, operation, datetime.now(UTC) - timedelta(days=1))
        otherscope = replace(admin, workspace_id="other")
        with pytest.raises(DomainError, match="ACL_SUBJECT_INVALID"):
            await repo.create(otherscope, key, uuid4())
        binding_id, retry_id = await gather(
            repo.create(admin, key, operation), repo.create(admin, key, operation)
        )
        assert binding_id == retry_id
        with pytest.raises(DomainError, match="ACL_BINDING_UNAVAILABLE"):
            await repo.revoke(otherscope, binding_id)
        with pytest.raises(DomainError, match="ACL_IDEMPOTENCY_CONFLICT"):
            await repo.create(admin, key.model_copy(update={"effect": "DENY"}), operation)
        assert await repo.create(admin, key, uuid4()) == binding_id
        await repo.revoke(admin, binding_id)
        await repo.revoke(admin, binding_id)
        assert await repo.create(admin, key, operation) == binding_id
        async with engine.connect() as connection:
            rows = (
                (
                    await connection.execute(
                        text("""SELECT action,details FROM audit_records
                    WHERE tenant_id=:t AND details->>'outcome'='ACL_SCOPE_MISSING'
                    ORDER BY action"""),
                        {"t": tenant},
                    )
                )
                .mappings()
                .all()
            )
            assert [row["action"] for row in rows] == [
                "knowledge.acl.create",
                "knowledge.acl.revoke",
            ]
            assert all(row["details"]["requested_workspace_id"] is None for row in rows)
            assert (
                await connection.scalar(
                    text("SELECT name FROM knowledge_bases WHERE id=:id"), {"id": kb_id}
                )
                == "Prior KB"
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM knowledge_acl_enrollments")) == 0
            )
            assert (
                await connection.scalar(text("SELECT revision FROM knowledge_acl_revisions")) == 2
            )
            assert (
                await connection.scalar(text("SELECT status FROM knowledge_acl_bindings"))
                == "REVOKED"
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM audit_records WHERE action LIKE 'knowledge.acl.%' AND tenant_id=:t"
                    ),
                    {"t": tenant},
                )
                >= 3
            )
        timed = await repo.create(admin, key, uuid4(), datetime.now(UTC) + timedelta(days=1))
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE knowledge_acl_bindings SET expires_at=now()-interval '1 second' WHERE id=:id"
                ),
                {"id": timed},
            )
        replacement = await repo.create(admin, key, uuid4())
        assert replacement != timed
        async with engine.connect() as connection:
            row = (
                await connection.execute(
                    text("SELECT id,status FROM knowledge_acl_bindings WHERE id IN (:old,:new)"),
                    {"old": timed, "new": replacement},
                )
            ).all()
            assert dict(row) == {timed: "EXPIRED", replacement: "ACTIVE"}
    finally:
        await engine.dispose()
    await to_thread(migrate, migration_database, "0084_authorization_grants", "downgrade", False)


async def test_empty_acl_schema_downgrade_and_reupgrade(migration_database):
    await to_thread(migrate, migration_database, "head")
    await to_thread(migrate, migration_database, "0084_authorization_grants", "downgrade")
    engine = _engine(migration_database)
    try:
        async with engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('knowledge_acl_bindings')"))
                is None
            )
        await to_thread(migrate, migration_database, "head")
        async with engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == head_revision()
            )
    finally:
        await engine.dispose()
