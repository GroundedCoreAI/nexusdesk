"""Scoped action edits and assignment preview, conflict, retry and revocation."""

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from authorization_phase4_fixtures import OTHER, SCOPE, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.applications.customer_service import authorization_console_routes as legacy
from agent_platform.applications.customer_service import role_console_routes as routes
from agent_platform.core_platform.authorization.business_roles import has_workspace_action
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)

migration_database = _migration_database


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_workspace_action_and_atomic_batch(migration_database: str) -> None:
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        admin = await seed_scope(engine)
        member, role = uuid4(), uuid4()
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
                VALUES (:id,:tenant_id,'Desk')""",
                id=role,
                **SCOPE.model_dump(),
            )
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
        data = await routes.roles(request, admin)
        assert len(data["items"]) == 4
        with pytest.raises(DomainError, match="ROLE_ACTION_UNAVAILABLE"):
            await routes.update_actions(
                role,
                routes.Actions(actions=["role.manage"], revision=data["revision"]),
                request,
                admin,
            )
        await routes.update_actions(
            role,
            routes.Actions(actions=["ticket.manage"], revision=data["revision"]),
            request,
            admin,
        )
        viewer = replace(admin, role="viewer", user_id=str(member))
        for operation in [legacy.assign_member, legacy.remove_member]:
            with pytest.raises(DomainError, match="ROLE_SELF_EXPANSION"):
                await operation(role, UUID(admin.user_id), request, admin)
            with pytest.raises(DomainError, match="ROLE_PREVIEW_REQUIRED"):
                await operation(role, member, request, admin)
        for assign in (True, False):
            data = await routes.roles(request, admin)
            batch = routes.RoleBatch(
                member_ids=[member],
                revision=data["revision"],
                add=[role] if assign else [],
                remove=[] if assign else [role],
            )
            preview = await routes.preview(batch, request, admin)
            assert preview["changes"][0]["gained" if assign else "lost"] == ["ticket.manage"]
            body = routes.Commit(
                **batch.model_dump(), digest=preview["digest"], expires_at=preview["expires_at"]
            )
            if not assign:
                with pytest.raises(DomainError, match="ROLE_LOSS_CONFIRMATION_REQUIRED"):
                    await routes.commit(body, request, admin, uuid4())
                body.confirm_loss = True
            key = uuid4()
            result = await routes.commit(body, request, admin, key)
            assert result == await routes.commit(body, request, admin, key)
            with pytest.raises(DomainError, match="ROLE_PREVIEW_STALE"):
                await routes.commit(body, request, admin, uuid4())
            assert (
                "ticket.manage" in (await routes.my_actions(request, viewer))["actions"]
            ) is assign
            if assign:
                with pytest.raises(DomainError, match="ROLE_PREVIEW_STALE"):
                    await legacy.retire_role(role, request, admin, data["revision"])
            async with engine.connect() as conn:
                assert await has_workspace_action(conn, SCOPE, member, "ticket.manage") is assign
                assert not await has_workspace_action(conn, OTHER, member, "ticket.manage")
        async with engine.begin() as conn:
            await execute(conn, "DELETE FROM role_memberships WHERE user_id=:id", id=member)
        data = await routes.roles(request, admin)
        builtin = {r["code"]: r["id"] for r in data["items"] if r["builtin"]}
        for add, remove, expected in (
            ([role], [], "custom"),
            ([builtin["operator"], builtin["viewer"]], [], "operator"),
            ([], [builtin["operator"]], "viewer"),
            ([], [builtin["viewer"]], "custom"),
        ):
            batch = routes.RoleBatch(
                member_ids=[member], add=add, remove=remove, revision=data["revision"]
            )
            preview = await routes.preview(batch, request, admin)
            body = routes.Commit(
                **batch.model_dump(),
                digest=preview["digest"],
                expires_at=preview["expires_at"],
                confirm_loss=True,
            )
            await routes.commit(body, request, admin, uuid4())
            data = await routes.roles(request, admin)
            assert (
                next(item["role"] for item in data["members"] if item["id"] == member) == expected
            )
            assert role in [r["id"] for r in data["items"] if member in r["member_ids"]]
        with pytest.raises(DomainError, match="ROLE_SELF_EXPANSION"):
            await routes.preview(
                routes.RoleBatch(
                    member_ids=[UUID(admin.user_id)],
                    add=[],
                    remove=[builtin["admin"]],
                    revision=data["revision"],
                ),
                request,
                admin,
            )
        delegate_id, manager_id, read_id = uuid4(), uuid4(), uuid4()
        async with engine.begin() as conn:
            await execute(
                conn,
                "INSERT INTO enterprise_users(id,tenant_id,name) VALUES (:id,:tenant,'Delegate')",
                id=delegate_id,
                tenant=admin.tenant,
            )
            for rid, name in [(manager_id, "Lead"), (read_id, "Reader")]:
                await execute(
                    conn,
                    "INSERT INTO roles(id,tenant_id,name) VALUES(:id,:tenant_id,:name)",
                    id=rid,
                    name=name,
                    **SCOPE.model_dump(),
                )
                await execute(
                    conn,
                    "INSERT INTO role_actions(role_id,business_id,workspace_id,action_code) VALUES(:rid,'customer-service','a','ticket.read')",
                    rid=rid,
                )
            await execute(
                conn,
                "INSERT INTO role_actions(role_id,business_id,workspace_id,action_code) VALUES(:rid,'customer-service','a','role.assign')",
                rid=manager_id,
            )
            await execute(
                conn,
                "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES(:rid,:uid,'customer-service','a')",
                rid=manager_id,
                uid=delegate_id,
            )
        delegate = replace(
            admin,
            user_id=str(delegate_id),
            actor="delegate",
            role="custom",
            workspace_id=SCOPE.workspace_id,
            business_id=SCOPE.business_id,
        )
        options = await routes.delegation(request, delegate)
        assert [r["id"] for r in options["roles"]] == [read_id]
        for forbidden in (role, manager_id, builtin["admin"]):
            with pytest.raises(DomainError, match="ROLE_DELEGATION_DENIED"):
                await routes.preview(
                    routes.RoleBatch(
                        member_ids=[member],
                        add=[forbidden],
                        remove=[],
                        revision=options["revision"],
                    ),
                    request,
                    delegate,
                )
        batch = routes.RoleBatch(
            member_ids=[member], add=[read_id], remove=[], revision=options["revision"]
        )
        proposal = await routes.preview(batch, request, delegate)
        decision = routes.Commit(
            **batch.model_dump(), digest=proposal["digest"], expires_at=proposal["expires_at"]
        )
        await routes.commit(decision, request, delegate, uuid4())
        async with engine.connect() as conn:
            assert await has_workspace_action(conn, SCOPE, member, "ticket.read")
        data = await routes.roles(request, admin)
        await legacy.retire_role(read_id, request, admin, data["revision"])
        data = await routes.roles(request, admin)
        await legacy.retire_role(role, request, admin, data["revision"])
        assert (await routes.roles(request, admin))["items"][-1]["retired"]
        async with engine.connect() as conn:
            assert (
                await one(
                    conn,
                    "SELECT projected_role(id) AS role FROM enterprise_users WHERE id=:id",
                    id=member,
                )
            )["role"] is None
    finally:
        await engine.dispose()


def test_role_deny_precedes_matching_allow_and_menu_default() -> None:
    allow, deny = uuid4(), uuid4()
    member = {"id": uuid4(), "role": "viewer"}
    roles = {allow: {"actions": [], "builtin": False}, deny: {"actions": [], "builtin": False}}
    menus = (routes.MenuLeaf("overview", "group", "label"),)
    rules = [
        {
            "resource_type": "KB",
            "resource_id": "X",
            "resource_version": "",
            "action": "READ",
            "state": "ACTIVE",
            "subject_type": "ROLE",
            "subject_id": str(rid),
            "effect": effect,
        }
        for rid, effect in [(allow, "ALLOW"), (deny, "DENY")]
    ]
    rules.append(
        {
            **rules[1],
            "resource_type": "MENU",
            "resource_id": "menu:overview",
            "resource_version": routes.MENU_VERSION,
            "action": "ACCESS",
        }
    )
    roles[deny]["rules"] = rules[1:]
    assert routes.potential_losses(set(), {deny}, roles) == {"KB / X / READ"}
    assert routes.contributions(member, {allow}, roles, rules, menus, "tenant") == {
        "KB / X / READ",
        "menu:overview",
    }
    assert routes.contributions(member, {allow, deny}, roles, rules, menus, "tenant") == set()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_reuse_and_revocation_are_scoped(migration_database: str) -> None:
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        admin = await seed_scope(engine)
        member = uuid4()
        async with engine.begin() as conn:
            await execute(
                conn,
                "INSERT INTO enterprise_users(id,tenant_id,name) VALUES (:id,:tenant,'Member')",
                id=member,
                tenant=admin.tenant,
            )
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
        role = (await legacy.create_role(legacy.RoleInput(name="Shared"), request, admin))["id"]
        for scope, action in ((SCOPE, "ticket.read"), (OTHER, "conversation.write")):
            request.state.business_scope = scope
            data = await routes.roles(request, admin)
            item = next(i for i in data["items"] if i["id"] == role)
            assert not item["actions"] and not item["member_ids"]
            await routes.update_actions(
                role, routes.Actions(actions=[action], revision=data["revision"]), request, admin
            )
            data = await routes.roles(request, admin)
            batch = routes.RoleBatch(
                add=[role], remove=[], member_ids=[member], revision=data["revision"]
            )
            plan = await routes.preview(batch, request, admin)
            await routes.commit(
                routes.Commit(
                    **batch.model_dump(), digest=plan["digest"], expires_at=plan["expires_at"]
                ),
                request,
                admin,
                uuid4(),
            )
        async with engine.connect() as conn:
            assert await has_workspace_action(conn, SCOPE, member, "ticket.read")
            assert not await has_workspace_action(conn, OTHER, member, "ticket.read")
            assert not await has_workspace_action(conn, SCOPE, member, "conversation.write")
        data = await routes.roles(request, admin)
        assert len(next(i for i in data["items"] if i["id"] == role)["affected_workspaces"]) == 2
        batch = routes.RoleBatch(
            add=[], remove=[role], member_ids=[member], revision=data["revision"]
        )
        plan = await routes.preview(batch, request, admin)
        await routes.commit(
            routes.Commit(
                **batch.model_dump(),
                digest=plan["digest"],
                expires_at=plan["expires_at"],
                confirm_loss=True,
            ),
            request,
            admin,
            uuid4(),
        )
        async with engine.connect() as conn:
            assert await has_workspace_action(conn, SCOPE, member, "ticket.read")
            assert not await has_workspace_action(conn, OTHER, member, "conversation.write")
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_conflicting_batch_and_atomic_retirement(
    migration_database: str, monkeypatch
) -> None:
    from unittest.mock import AsyncMock

    from agent_platform.core_platform.authorization.bindings import RunIdentity
    from agent_platform.core_platform.authorization.menu_access import menu_decisions
    from agent_platform.core_platform.authorization.repository import GrantRepository

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        admin = await seed_scope(engine)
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
        allow, deny = [
            (await legacy.create_role(legacy.RoleInput(name=name), request, admin))["id"]
            for name in ("A", "B")
        ]
        members = [uuid4(), uuid4()]
        async with engine.begin() as conn:
            for member in members:
                await execute(
                    conn,
                    "INSERT INTO enterprise_users(id,tenant_id,name) VALUES (:uid,:tenant,'Member')",
                    uid=member,
                    tenant=admin.tenant,
                )
                await execute(
                    conn,
                    "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES (:rid,:uid,:business_id,:workspace_id)",
                    rid=allow,
                    uid=member,
                    **SCOPE.model_dump(),
                )
            for rid, effect in [(allow, "ALLOW"), (deny, "DENY")]:
                for target in ("X", "Y", "menu:security"):
                    if target == "Y" and rid == deny:
                        continue
                    menu = target.startswith("menu:")
                    await execute(
                        conn,
                        """INSERT INTO resource_grants(id,tenant_id,business_id,workspace_id,subject_type,subject_id,
                        resource_type,resource_id,resource_version,action,effect,policy_version,reason,created_by,updated_by)
                        VALUES (:id,:tenant_id,:business_id,:workspace_id,'ROLE',:subject,:kind,:target,:version,:action,:effect,1,'TEST','test','test')""",
                        id=uuid4(),
                        subject=str(rid),
                        kind="MENU" if menu else "TOOL",
                        target=target,
                        version=routes.MENU_VERSION if menu else "v1",
                        action="ACCESS" if menu else "INVOKE",
                        effect=effect,
                        **SCOPE.model_dump(),
                    )

        async def check(permitted: bool):
            async with engine.connect() as conn:
                for uid in members:
                    identity = RunIdentity(
                        principal_id=str(uid), role="custom", **SCOPE.model_dump()
                    )
                    for key in ("X", "Y"):
                        decision = await GrantRepository(engine).evaluate_exact(
                            identity, key, "v1", "TOOL", "INVOKE", conn
                        )
                        assert decision.allowed is (permitted or key == "Y")
                    user = replace(admin, role="custom", user_id=str(uid))
                    result = await menu_decisions(
                        conn,
                        SCOPE,
                        user,
                        (routes.MenuLeaf("security", "group", "label", admin_only_default=True),),
                    )
                    assert result["items"][0]["allowed"] is permitted

        await check(True)
        rev = (await routes.roles(request, admin))["revision"]
        batch = routes.RoleBatch(member_ids=members, add=[deny], remove=[], revision=rev)
        plan = await routes.preview(batch, request, admin)
        assert len(plan["changes"]) == 2
        for change in plan["changes"]:
            assert "TOOL / X / v1 / INVOKE" in change["lost"]
            assert {
                rule["subject_id"] for rule in change["winning_rules"] if rule["effect"] == "DENY"
            } == {str(deny)}
        body = routes.Commit(
            **batch.model_dump(), digest=plan["digest"], expires_at=plan["expires_at"]
        )
        key = uuid4()
        with pytest.raises(DomainError, match="ROLE_LOSS_CONFIRMATION_REQUIRED"):
            await routes.commit(body, request, admin, key)
        await check(True)
        confirmed = body.model_copy(update={"confirm_loss": True})
        result = await routes.commit(confirmed, request, admin, key)
        assert await routes.commit(confirmed, request, admin, key) == result
        with pytest.raises(DomainError, match="ROLE_IDEMPOTENCY_CONFLICT"):
            await routes.commit(body, request, admin, key)
        await check(False)
        revision = (await routes.roles(request, admin))["revision"]
        with monkeypatch.context() as patch:
            patch.setattr(legacy, "audit", AsyncMock(side_effect=RuntimeError("audit failure")))
            with pytest.raises(RuntimeError, match="audit failure"):
                await legacy.retire_role(deny, request, admin, revision)
        await check(False)
        await legacy.retire_role(deny, request, admin, revision)
        await check(True)
    finally:
        await engine.dispose()
