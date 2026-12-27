"""Local and SSO accounts share live authorization and account-edit guards."""

from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from test_access_control import activate, invite
from test_platform_postgres import platform as _platform

from agent_platform.core_platform.platform_services.identity import memberships
from agent_platform.core_platform.platform_services.persistence.store import execute
from agent_platform.extension_contracts import BusinessScope

platform = _platform


@pytest.mark.asyncio
async def test_live_memberships_do_not_inherit_viewer_or_admin(monkeypatch) -> None:
    scope = BusinessScope(tenant_id="t", business_id="business", workspace_id="workspace")
    rows = [
        {"code": None, "action_code": "role.manage"},
        {"code": None, "action_code": "ticket.manage"},
    ]
    query = AsyncMock(return_value=rows)
    monkeypatch.setattr(memberships, "many", query)
    uid = uuid4()
    assert await memberships.live_access(None, "other", uid, scope) == (None, frozenset())
    query.assert_not_called()
    assert await memberships.live_access(None, "t", uid, scope) == ("custom", {"ticket.manage"})
    assert query.await_args.kwargs["workspace"] == "workspace"
    rows.extend(
        [{"code": "viewer", "action_code": None}, {"code": "operator", "action_code": None}]
    )
    assert await memberships.live_access(None, "t", uid, scope) == (
        "operator",
        memberships.permissions_for("operator") | {"ticket.manage"},
    )
    rows.clear()
    assert await memberships.live_access(None, "t", uid, scope) == (None, frozenset())


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_pending_custom_login_scope_edits_and_revocation(platform) -> None:
    client, runtime, settings = platform
    invited = await invite(client, "pending.member", None)
    member = invited["member"]
    assert member["role"] is None
    denied = await client.post(
        "/api/v1/auth/local/login",
        json={"username": "pending.member", "password": invited["temporary_password"]},
    )
    assert denied.status_code == 401
    engine = runtime.repository.engine
    rid = uuid4()
    async with engine.begin() as c:
        await execute(
            c,
            """INSERT INTO roles(id,tenant_id,name)
        VALUES (:id,:tenant,'Tickets')""",
            id=rid,
            tenant=settings.tenant_id,
        )
        await execute(
            c,
            "INSERT INTO role_actions(role_id,action_code,business_id,workspace_id) VALUES(:id,'ticket.read','customer-service','default')",
            id=rid,
        )
        await execute(
            c,
            "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES(:id,:uid,'customer-service','default')",
            id=rid,
            uid=UUID(member["id"]),
        )
    _, headers = await activate(client, "pending.member", invited["temporary_password"])
    scoped = {**headers, "X-Workspace-ID": "default"}
    assert (await client.get("/api/v1/me", headers=scoped)).json()["permissions"] == ["ticket.read"]
    assert (await client.get("/api/v1/tickets", headers=scoped)).status_code == 200
    assert (await client.get("/api/v1/tickets", headers=headers)).status_code == 403
    assert (await client.get("/api/v1/conversations", headers=scoped)).status_code == 403
    assert (await client.get("/api/v1/members", headers=scoped)).status_code == 403
    assistant_url = "/api/v1/conversations/assistant/sessions"
    assert (await client.get(assistant_url, headers=scoped)).status_code == 403
    async with engine.begin() as c:
        await execute(
            c,
            """INSERT INTO role_actions(role_id,action_code,business_id,workspace_id)
            VALUES(:id,'runtime.run','customer-service','default')""",
            id=rid,
        )
    assert (await client.get(assistant_url, headers=scoped)).status_code == 200
    uid = member["id"]
    body = {
        "revision": member["revision"],
        "name": member["name"],
        "role": "admin",
        "enabled": True,
    }
    for response in (
        await client.put(f"/api/v1/open-platform/identity/users/{uid}", json=body),
        await client.patch(f"/api/v1/members/{uid}", json=body),
    ):
        assert response.status_code == 409
        assert response.json()["detail"] == "ROLE_PREVIEW_REQUIRED"
    async with engine.begin() as c:
        await execute(c, "DELETE FROM roles WHERE id=:id", id=rid)
    assert (await client.get("/api/v1/me", headers=scoped)).status_code == 403


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_sso_custom_access_and_multi_role_edit_protection(platform, monkeypatch) -> None:
    from test_enterprise_identity import IDENTITY, mock_flow, provider, result

    client, runtime, settings = platform
    config, _ = await provider(client)
    response, _ = await mock_flow(client, runtime, config, monkeypatch)
    assert result(response)["error"] == "workbench_access_pending"
    user = (await client.get(IDENTITY + "/users")).json()["items"][0]
    uid = UUID(user["id"])
    rid = uuid4()
    async with runtime.repository.engine.begin() as conn:
        await execute(
            conn,
            """INSERT INTO roles(id,tenant_id,name)
            VALUES (:id,:tenant,'Desk')""",
            id=rid,
            tenant=settings.tenant_id,
        )
        await execute(
            conn,
            "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES(:id,:uid,'customer-service','default')",
            id=rid,
            uid=uid,
        )
    response, _ = await mock_flow(client, runtime, config, monkeypatch)
    session = result(response)["session"]
    headers = {"Authorization": "Bearer " + session["access_token"], "X-Workspace-ID": "default"}
    me = (await client.get("/api/v1/me", headers=headers)).json()
    assert me["role"] == "custom" and me["permissions"] == []
    async with runtime.repository.engine.begin() as conn:
        await execute(
            conn,
            """INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id)
               SELECT id,:uid,'customer-service','default' FROM roles WHERE tenant_id=:tenant AND code='viewer'""",
            tenant=settings.tenant_id,
            uid=uid,
        )
    user = (await client.get(IDENTITY + "/users")).json()["items"][0]
    assert user["role"] == "viewer"
    for role in ("viewer", str(rid)):
        page = await client.get("/api/v1/members", params={"role": role})
        assert [item["id"] for item in page.json()["items"]] == [str(uid)]
    body = {"name": user["name"], "enabled": True, "revision": user["revision"]}
    denied = await client.put(f"{IDENTITY}/users/{uid}", json={**body, "role": "operator"})
    assert denied.status_code == 409
    assert denied.json()["detail"] == "ROLE_PREVIEW_REQUIRED"
    profile = await client.put(f"{IDENTITY}/users/{uid}", json=body)
    assert profile.status_code == 200 and profile.json()["role"] == "viewer"
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 401


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_recovery_only_restores_after_lockout(platform):
    import secrets

    from agent_platform.applications.recover_local_admin import recover
    from agent_platform.core_platform.platform_services.identity.local_admin import LocalAdmin
    from agent_platform.core_platform.platform_services.persistence.store import DomainError

    _, runtime, settings = platform
    auth = LocalAdmin(runtime.repository.engine, settings.tenant_id, settings.password_policy)
    secret = secrets.token_urlsafe(24)
    user = await auth.initialize("recovery", secret)
    with pytest.raises(DomainError, match="RECOVERY_NOT_REQUIRED"):
        await recover(auth, "recovery", secret)
    async with auth.engine.begin() as conn:
        await execute(conn, "DELETE FROM role_memberships WHERE user_id=:id", id=UUID(user["id"]))
    with pytest.raises(DomainError, match="RECOVERY_DENIED"):
        await recover(auth, "recovery", secrets.token_urlsafe(24))
    assert await recover(auth, "recovery", secret) is None
    with pytest.raises(DomainError, match="RECOVERY_NOT_REQUIRED"):
        await recover(auth, "recovery", secret)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_local_demotion_racing_sso_disable_keeps_one_manager(platform, monkeypatch) -> None:
    import asyncio

    from test_enterprise_identity import IDENTITY, mock_flow, provider, result

    client, runtime, _ = platform
    config, _ = await provider(client)
    response, _ = await mock_flow(client, runtime, config, monkeypatch)
    assert result(response)["error"] == "workbench_access_pending"
    user = (await client.get(IDENTITY + "/users")).json()["items"][0]
    url = IDENTITY + "/users/" + user["id"]
    promoted = await client.put(
        url,
        json={"name": user["name"], "role": "admin", "enabled": True, "revision": user["revision"]},
    )
    assert promoted.status_code == 200
    local = (await invite(client, "local.manager", "admin"))["member"]
    responses = await asyncio.gather(
        client.put(
            url,
            json={"name": user["name"], "enabled": False, "revision": promoted.json()["revision"]},
        ),
        client.patch(
            "/api/v1/members/" + local["id"],
            json={
                "name": local["name"],
                "role": None,
                "enabled": True,
                "revision": local["revision"],
            },
        ),
    )
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert (
        next(r.json()["detail"] for r in responses if r.status_code == 409)
        == "last_admin_protected"
    )
    page = await client.get("/api/v1/members", params={"role": "admin", "status": "enabled"})
    assert page.json()["total"] == 1


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_scoped_builtin_never_becomes_global_on_login_or_legacy_edit(platform) -> None:
    client, runtime, settings = platform
    invited = await invite(client, "scoped.viewer", None)
    uid = UUID(invited["member"]["id"])
    async with runtime.repository.engine.begin() as conn:
        await execute(
            conn,
            """INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
               VALUES(:tenant,'customer-service','isolated','Isolated')""",
            tenant=settings.tenant_id,
        )
        await execute(
            conn,
            "SELECT assign_builtin_role(:uid,'operator','customer-service','isolated')",
            uid=uid,
        )
    _, auth = await activate(client, "scoped.viewer", invited["temporary_password"])
    me = (await client.get("/api/v1/me", headers=auth)).json()
    assert me["role"] == "operator" and not me["can_operate"]
    assert [w["workspace_id"] for w in me["eligible_workspaces"]] == ["isolated"]
    assert (
        await client.get("/api/v1/me", headers={**auth, "X-Workspace-ID": "default"})
    ).status_code == 403
    scoped = (await client.get("/api/v1/me", headers={**auth, "X-Workspace-ID": "isolated"})).json()
    assert "conversation.write" in scoped["permissions"] and scoped["can_operate"]
    pending = await client.get(
        "/api/v1/members", params={"role": "unassigned"}, headers={"X-Workspace-ID": "default"}
    )
    assert [u["id"] for u in pending.json()["items"]] == [str(uid)]
    changed = await client.patch(
        f"/api/v1/members/{uid}",
        json={
            "name": "Changed",
            "role": "viewer",
            "enabled": True,
            "revision": invited["member"]["revision"],
        },
    )
    assert changed.status_code == 409 and changed.json()["detail"] == "ROLE_PREVIEW_REQUIRED"


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_last_sso_manager_cannot_lose_login_provider_or_identity(
    platform, monkeypatch
) -> None:
    from test_enterprise_identity import IDENTITY, mock_flow, provider, result

    client, runtime, _ = platform
    config, body = await provider(client)
    response, _ = await mock_flow(client, runtime, config, monkeypatch)
    assert result(response)["error"] == "workbench_access_pending"
    user = (await client.get(IDENTITY + "/users")).json()["items"][0]
    promoted = await client.put(
        IDENTITY + "/users/" + user["id"],
        json={"name": user["name"], "role": "admin", "enabled": True, "revision": user["revision"]},
    )
    assert promoted.status_code == 200
    second = (await invite(client, "pending.local", None))["member"]
    for response in (
        await client.put(
            IDENTITY + "/providers/" + config["id"],
            json={**body, "revision": 1, "secret": None, "enabled": False},
        ),
        await client.post(
            IDENTITY + "/identities/" + user["identities"][0]["id"] + "/link",
            json={"user_id": second["id"]},
        ),
    ):
        assert response.status_code == 409 and response.json()["detail"] == "last_admin_protected"
    login, _ = await mock_flow(client, runtime, config, monkeypatch)
    assert result(login)["session"]["user"]["role"] == "admin"


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_restart_never_restores_removed_bootstrap_assignment(platform) -> None:
    import secrets

    from agent_platform.core_platform.platform_services.identity.local_admin import (
        LocalAdmin,
        seed_default_admin,
    )
    from agent_platform.core_platform.platform_services.persistence.store import one

    client, runtime, settings = platform
    auth = LocalAdmin(runtime.repository.engine, settings.tenant_id, settings.password_policy)
    account = await auth.initialize("bootstrap", secrets.token_urlsafe(24))
    uid = UUID(account["id"])
    invited = await invite(client, "second.manager", "admin")
    _, headers = await activate(client, "second.manager", invited["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    root = "/api/v1/authorization"
    directory = (await client.get(root + "/console/roles", headers=headers)).json()
    admin = next(item["id"] for item in directory["items"] if item["code"] == "admin")
    body = {
        "add": [],
        "remove": [admin],
        "member_ids": [str(uid)],
        "revision": directory["revision"],
    }
    preview = await client.post(root + "/roles/preview", headers=headers, json=body)
    assert preview.status_code == 200, preview.text
    changes = preview.json()
    assert "platform.admin" in changes["changes"][0]["lost"]
    commit = await client.post(
        root + "/members/roles/batch",
        headers={**headers, "Idempotency-Key": str(uuid4())},
        json={
            **body,
            "digest": changes["digest"],
            "expires_at": changes["expires_at"],
            "confirm_loss": True,
        },
    )
    assert commit.status_code == 200, commit.text
    await seed_default_admin(auth.engine, settings.tenant_id)
    async with auth.engine.connect() as conn:
        assert await memberships.active_admin_exists(conn, settings.tenant_id)
        assert await memberships.live_access(conn, settings.tenant_id, uid) == (None, frozenset())
        counts = await one(
            conn,
            """SELECT (SELECT count(*) FROM roles WHERE tenant_id=:tenant) AS roles,
                      (SELECT count(*) FROM enterprise_users WHERE tenant_id=:tenant) AS users""",
            tenant=settings.tenant_id,
        )
        assert counts == {"roles": 3, "users": 2}


def test_machine_profiles_are_independent_of_human_roles(monkeypatch):
    from agent_platform.core_platform.platform_services.identity.machine_profiles import (
        MACHINE_PROFILES,
        machine_permissions,
    )
    from agent_platform.core_platform.platform_services.identity.permissions import (
        ACTION_REGISTRY,
        ROLE_PERMISSIONS,
    )

    assert len(MACHINE_PROFILES) == 5
    assert all(actions <= ACTION_REGISTRY.keys() for actions in MACHINE_PROFILES.values())
    assert not machine_permissions("service_credential", "admin")
    assert not machine_permissions("service_token", "custom")
    for source in ("service_token", "service_credential"):
        assert "conversation.write" in machine_permissions(source, "operator")
        assert "conversation.write" not in machine_permissions(source, "viewer")
    monkeypatch.setitem(ROLE_PERMISSIONS, "viewer", frozenset({"role.manage"}))
    assert "role.manage" not in machine_permissions("service_token", "viewer")


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_live_credential_matrix_survives_human_edit_and_rejects_disabled_staff(platform):
    from agent_platform.core_platform.platform_services.identity.machine_profiles import (
        MACHINE_PROFILES,
    )

    client, _, settings = platform
    profiles = {}
    for code, secret in (
        ("admin", settings.api_token),
        ("operator", settings.operator_api_token),
        ("viewer", settings.viewer_api_token),
    ):
        profiles["service_token", code] = (secret.get_secret_value(), None)
    for code in ("operator", "viewer"):
        result = await client.post("/api/v1/staff", json={"name": f"fixture-{code}", "role": code})
        assert result.status_code == 201
        profiles["service_credential", code] = (result.json()["token"], result.json()["id"])

    async def get_profile(token):
        return await client.get(
            "/api/v1/me", headers={"X-Workspace-ID": "default", "Authorization": "Bearer " + token}
        )

    async def decisions():
        matrix = {}
        for key, (token, _) in profiles.items():
            result = await get_profile(token)
            assert result.status_code == 200
            data = result.json()
            assert data["user_id"] is None and data["auth_source"] == key[0]
            assert set(data["permissions"]) == MACHINE_PROFILES[key]
            matrix[key] = (data["permissions"], data["menu_access"])
            response = await client.get(
                "/api/v1/authorization/console/roles",
                headers={"X-Workspace-ID": "default", "Authorization": "Bearer " + token},
            )
            assert response.status_code == 403
        return matrix

    before = await decisions()
    member = (await invite(client, "human.edit", "operator"))["member"]
    changed = await client.patch(
        "/api/v1/members/" + member["id"],
        json={
            "name": member["name"],
            "enabled": True,
            "role": "viewer",
            "revision": member["revision"],
        },
    )
    assert changed.status_code == 200
    assert before == await decisions()
    for token, staff_id in profiles.values():
        if staff_id:
            assert (
                await client.patch("/api/v1/staff/" + staff_id, json={"enabled": False})
            ).status_code == 200
            assert (await get_profile(token)).status_code == 401


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_custom_submit_and_preferences_do_not_confer_review_or_settings_write(platform):
    client, runtime, settings = platform
    member = await invite(client, "submit.only", None)
    rid = uuid4()
    async with runtime.repository.engine.begin() as conn:
        await execute(
            conn,
            "INSERT INTO roles(id,tenant_id,name) VALUES(:id,:tenant,'Submitter')",
            id=rid,
            tenant=settings.tenant_id,
        )
        await execute(
            conn,
            """INSERT INTO role_actions(role_id,action_code,business_id,workspace_id)
          SELECT :id,unnest(ARRAY['approval.submit','settings.read']),'customer-service','default'""",
            id=rid,
        )
        await execute(
            conn,
            """INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id)
          VALUES(:id,:uid,'customer-service','default')""",
            id=rid,
            uid=UUID(member["member"]["id"]),
        )
    _, headers = await activate(client, "submit.only", member["temporary_password"])
    scoped = headers | {"X-Workspace-ID": "default"}
    assert (
        await client.get("/api/v1/system/settings/preferences", headers=scoped)
    ).status_code == 200
    assert (
        await client.get("/api/v1/system/settings/preferences", headers=headers)
    ).status_code == 403
    assert (
        await client.put(
            "/api/v1/system/settings/general", headers=scoped, json={"version": 0, "values": {}}
        )
    ).status_code == 403
    result = await client.post("/api/v1/approvals", headers=scoped, json={"title": "Submit only"})
    assert result.status_code == 201, result.text
    item = result.json()
    assert (await client.get("/api/v1/approvals", headers=scoped)).status_code == 403
    assert (
        await client.post(
            "/api/v1/approvals/" + item["id"] + "/decision",
            headers=scoped,
            json={"decision": "approve", "revision": item["revision"]},
        )
    ).status_code == 403
