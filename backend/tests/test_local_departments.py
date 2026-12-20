"""Local roster graph checks and transaction regression."""

import asyncio
from uuid import UUID, uuid4

import pytest
from authorization_phase4_fixtures import SCOPE, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.core_platform.platform_services.identity.local_departments import (
    Create,
    Edit,
    Links,
    apply_change,
    local_nodes,
    plan,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

migration_database = _migration_database


def test_local_graph_guards() -> None:
    parent, child, user = uuid4(), uuid4(), uuid4()
    graph = {
        parent: {"name": "Group", "parent_id": None, "lead_user_id": None, "member_ids": []},
        child: {"name": "Team", "parent_id": parent, "lead_user_id": user, "member_ids": [user]},
    }
    preview = {"preview": True, "revision": 0}
    for node, body, error in [
        (parent, Edit(**preview, parent_id=child), "CYCLE"),
        (parent, Edit(**preview, retire=True), "NOT_EMPTY"),
        (child, Links(**preview, operation="remove", member_ids=[user]), "LEAD"),
        (parent, Edit(**preview, lead_user_id=user), "INVALID_LEAD"),
        (uuid4(), Create(**preview, name=" GrOup "), "NAME_UNAVAILABLE"),
        (uuid4(), Create(**preview, name="Team", parent_id=uuid4()), "UNAVAILABLE"),
    ]:
        with pytest.raises(DomainError, match=error):
            plan(graph, node, body)
    result = plan(graph, child, Edit(**preview, parent_id=None))
    assert result["before"] == ["Group", "Team"] and result["after"] == ["Team"]


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_local_links_replay_and_stale(migration_database: str) -> None:
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine)
        async with engine.begin() as conn:

            async def commit(node: UUID | None, body: Create | Links | Edit) -> UUID:
                review = await apply_change(conn, SCOPE, actor, node, body, None)
                replay = uuid4()
                edited = body.model_copy(update={"preview": False, "digest": review["digest"]})
                done = await apply_change(conn, SCOPE, actor, node, edited, replay)
                repeated = await apply_change(conn, SCOPE, actor, node, edited, replay)
                assert repeated["id"] == str(done["id"])
                return done["id"]

            a = await commit(None, Create(preview=True, revision=0, name="A"))
            b = await commit(None, Create(preview=True, revision=1, name="B", parent_id=a))
            await commit(
                a, Links(preview=True, revision=2, operation="add", member_ids=[actor.user_id])
            )
            await commit(
                a,
                Links(
                    preview=True,
                    revision=3,
                    operation="transfer",
                    member_ids=[actor.user_id],
                    destination_id=b,
                ),
            )
            with pytest.raises(DomainError, match="STALE"):
                await commit(b, Edit(preview=True, revision=3, name="stale"))
            nodes = {row["id"]: row for row in await local_nodes(conn, SCOPE.tenant_id)}
            assert nodes[a]["member_ids"] == [] and nodes[b]["member_ids"] == [UUID(actor.user_id)]
            assert (
                await one(
                    conn,
                    "SELECT count(*) AS n FROM audit_records WHERE action LIKE 'authorization.department.%'",
                )
            )["n"] == 4
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_directory_source_is_read_only_and_scoped(migration_database: str) -> None:
    from datetime import UTC, datetime
    from types import SimpleNamespace

    from agent_platform.applications.customer_service.organization_routes import (
        directory_nodes,
        edit,
    )
    from agent_platform.business_capabilities.knowledge.acl_directory import AclDirectory
    from agent_platform.core_platform.platform_services.identity.directory import (
        DirectorySnapshot,
        ScopedDirectoryBinding,
    )
    from agent_platform.core_platform.platform_services.persistence.store import execute

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine)
        binding = ScopedDirectoryBinding(
            tenant=SCOPE.tenant_id,
            business_id=SCOPE.business_id,
            workspace_id=SCOPE.workspace_id,
            namespace="fixture",
            stream="s",
            max_age_seconds=120,
        )
        directory = AclDirectory(engine, binding)
        snapshot = DirectorySnapshot.model_validate(
            {
                "cursor": 1,
                "event_id": "first",
                "observed_at": datetime.now(UTC),
                "nodes": [{"kind": "DEPARTMENT", "external_id": "A"}],
                "memberships": [{"external_id": "A", "user_id": actor.user_id}],
            }
        )
        await directory.repository.sync(directory.binding, snapshot)
        request = SimpleNamespace(
            state=SimpleNamespace(business_scope=SCOPE),
            app=SimpleNamespace(
                state=SimpleNamespace(
                    runtime=SimpleNamespace(repository=SimpleNamespace(engine=engine)),
                    settings=SimpleNamespace(knowledge_directory_scope=binding),
                )
            ),
        )
        response = await directory_nodes(request, actor)
        assert response["sync"]["status"] == "ready"
        assert len(response["members"]) == 1
        synced = response["items"][0]
        assert synced["member_ids"] == [UUID(actor.user_id)]
        from agent_platform.applications.customer_service.role_console_routes import (
            RoleBatch,
            verify_department,
        )

        batch = RoleBatch(
            department_id=synced["id"],
            member_ids=synced["member_ids"],
            revision=response["revision"],
            add=[uuid4()],
            remove=[],
        )
        async with engine.begin() as conn:
            await verify_department(conn, directory, SCOPE, batch)
            await execute(
                conn,
                "UPDATE directory_memberships SET valid_until=now()-interval '1 second' WHERE tenant_id=:tenant",
                tenant=actor.tenant,
            )
            with pytest.raises(DomainError, match="ROLE_PREVIEW_STALE"):
                await verify_department(conn, directory, SCOPE, batch)
        with pytest.raises(DomainError, match="MANAGED"):
            await edit(
                request,
                actor,
                synced["id"],
                Edit(preview=True, revision=response["revision"], name="Other"),
            )
        async with engine.begin() as conn:
            await execute(
                conn,
                "UPDATE directory_sources SET quarantined=true WHERE tenant_id=:t",
                t=actor.tenant,
            )
        quarantined = await directory_nodes(request, actor)
        assert quarantined["sync"]["status"] == "quarantined"
        assert not quarantined["items"] and quarantined["members"] == response["members"]
        request.state.business_scope = SCOPE.model_copy(update={"workspace_id": "b"})
        assert (await directory_nodes(request, actor))["sync"] == {"status": "unavailable"}
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_transfer_invalidates_concurrent_local_role_batch(migration_database: str) -> None:
    from types import SimpleNamespace

    from agent_platform.applications.customer_service import role_console_routes as routes
    from agent_platform.core_platform.platform_services.persistence.store import execute

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        admin = await seed_scope(engine)
        member, role = uuid4(), uuid4()
        obj = SimpleNamespace
        request = obj(
            state=obj(business_scope=SCOPE),
            app=obj(
                state=obj(
                    runtime=obj(repository=obj(engine=engine), ui_extensions=obj(list=list)),
                    settings=obj(knowledge_directory_scope=None),
                )
            ),
        )
        async with engine.begin() as conn:
            await execute(
                conn,
                """INSERT INTO enterprise_users(id,tenant_id,name)
                VALUES (:id,:tenant,'Viewer')""",
                id=member,
                tenant=admin.tenant,
            )
            await execute(
                conn,
                "SELECT assign_builtin_role(:id,'viewer',:business_id,:workspace_id)",
                id=member,
                **SCOPE.model_dump(),
            )
            await execute(
                conn,
                """INSERT INTO roles(id,tenant_id,name)
                VALUES (:id,:tenant,'Desk')""",
                id=role,
                tenant=admin.tenant,
            )

            async def change(node: UUID | None, body: Create | Links | Edit) -> UUID:
                review = await apply_change(conn, SCOPE, admin, node, body, None)
                body = body.model_copy(update={"preview": False, "digest": review["digest"]})
                return (await apply_change(conn, SCOPE, admin, node, body, uuid4()))["id"]

            a = await change(None, Create(preview=True, revision=0, name="A"))
            b = await change(None, Create(preview=True, revision=1, name="B", parent_id=a))
            await change(a, Links(preview=True, revision=2, operation="add", member_ids=[member]))
            await change(a, Edit(preview=True, revision=3, name="Team", lead_user_id=member))
            with pytest.raises(DomainError, match="NOT_EMPTY"):
                await change(a, Edit(preview=True, revision=4, retire=True))
            await change(a, Edit(preview=True, revision=4, lead_user_id=None))
            await change(b, Edit(preview=True, revision=5, parent_id=None))
        batch = routes.RoleBatch(
            member_ids=[member], department_id=a, revision=6, add=[role], remove=[]
        )
        async with engine.begin() as conn:
            await change(
                a,
                Links(
                    preview=True,
                    revision=6,
                    operation="transfer",
                    member_ids=[member],
                    destination_id=b,
                ),
            )
            # The preview reads the old roster, then waits for the member row lock.
            pending = asyncio.create_task(routes.preview(batch, request, admin))
            async with asyncio.timeout(10):
                while not await one(
                    conn,
                    """SELECT 1 FROM pg_locks
                    WHERE NOT granted AND pg_backend_pid()=ANY(pg_blocking_pids(pid))""",
                ):
                    if pending.done():
                        await pending
                        pytest.fail("Preview did not wait on the transfer")
                    await asyncio.sleep(0.01)
        preview = await pending
        body = routes.Commit(
            **batch.model_dump(), digest=preview["digest"], expires_at=preview["expires_at"]
        )
        with pytest.raises(DomainError, match="ROLE_PREVIEW_STALE"):
            await routes.commit(body, request, admin, uuid4())
        async with engine.begin() as conn:
            nodes = {node["id"]: node for node in await local_nodes(conn, admin.tenant)}
            assert nodes[a]["member_ids"] == [] and nodes[b]["member_ids"] == [member]
            assert (
                await one(conn, "SELECT 1 FROM role_memberships WHERE role_id=:rid", rid=role)
                is None
            )
            assert await one(conn, "SELECT 1 FROM role_change_receipts") is None
            assert (
                await one(
                    conn, "SELECT 1 FROM audit_records WHERE action='authorization.role.batch'"
                )
                is None
            )
            record = await one(
                conn,
                "SELECT details FROM audit_records WHERE action='authorization.department.transfer'",
            )
            assert record["details"]["before"] == ["Team"]
            assert record["details"]["after"] == ["B"]
            assert record["details"]["affected_ids"] == [str(member)]
            await change(a, Edit(preview=True, revision=7, retire=True))
            assert [node["id"] for node in await local_nodes(conn, admin.tenant)] == [b]
    finally:
        await engine.dispose()
