"""Console navigation policy. Existing data authorization remains independent."""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from test_access_control import activate, invite
from test_platform_postgres import platform as _platform

from agent_platform.applications.customer_service.menu_registry import BUILTINS, menu_registry
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import execute, one
from agent_platform.extension_contracts.ui import (
    UiExtensionManifest,
    UiNavigationItem,
    UiRouteContribution,
)

platform = _platform
ROOT = "/api/v1/authorization/workspace"
GRANTS = "/api/v1/authorization/grants"
VIEWER = Principal("fixture", "viewer", "member")
ADMIN = Principal("fixture", "admin", "admin")


def test_builtin_menu_parity_and_precedence() -> None:
    sidebar = Path(__file__).resolve().parents[2] / "frontend/src/app/ConsoleSidebar.tsx"
    leaves = {leaf.id: leaf for leaf in BUILTINS}
    assert len(BUILTINS) == len(leaves)
    assert set(leaves) == set(re.findall(r"""leaf\(['"]([\w-]+)['"]\s*[,)]""", sidebar.read_text()))
    assert leaves["tools"].decide(VIEWER, []) == (True, ["DEFAULT"])
    assert leaves["extensions"].decide(VIEWER, []) == (False, ["DEFAULT"])
    assert leaves["extensions"].decide(ADMIN, []) == (True, ["DEFAULT"])
    mixed = [("ALLOW", "USER"), ("DENY", "ROLE"), ("DENY", "BUSINESS_ROLE")]
    assert leaves["tools"].decide(VIEWER, mixed) == (False, ["BUSINESS_ROLE", "ROLE"])
    assert leaves["workspace-authorization"].decide(ADMIN, mixed) == (True, ["RECOVERY"])
    assert leaves["workspace-authorization"].decide(VIEWER, mixed)[0] is False


def test_extension_namespace_and_mandatory_requirements() -> None:
    manifest = UiExtensionManifest(
        extension_id="sample",
        version="1.0.0",
        navigation=(
            UiNavigationItem(
                id="sample-page",
                label_key="sample.label",
                path="/sample",
                icon="Book",
                group="platform",
                required_capability="sample",
            ),
        ),
        routes=(
            UiRouteContribution(
                id="sample-route",
                path="/sample",
                feature="sample",
                required_permissions=("member.manage",),
            ),
        ),
    )
    runtime = SimpleNamespace(
        ui_extensions=SimpleNamespace(list=lambda: (manifest,)),
        extensions=SimpleNamespace(is_enabled=lambda key: key == "sample"),
    )
    leaf = menu_registry(runtime)[-1]
    assert leaf.resource_id == "menu:extension:sample:sample-page"
    assert leaf.decide(VIEWER, [("ALLOW", "USER")]) == (False, ["UNAVAILABLE"])
    assert leaf.decide(ADMIN, []) == (True, ["DEFAULT"])
    runtime.extensions.is_enabled = lambda key: False
    assert menu_registry(runtime)[-1].decide(ADMIN, [("ALLOW", "ROLE")]) == (False, ["UNAVAILABLE"])


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_scoped_menu_grant_lifecycle(platform: tuple) -> None:
    client, runtime, settings = platform

    passwords = {}

    async def relogin(old):
        assert (await client.get("/api/v1/me", headers=old)).status_code == 401
        result = await client.post(
            "/api/v1/auth/local/login",
            json={"username": "menu-viewer", "password": passwords["viewer"]},
        )
        assert result.status_code == 200
        return {
            "Authorization": "Bearer " + result.json()["access_token"],
            "X-Workspace-ID": "default",
        }

    async def member(role: str) -> tuple[str, dict]:
        name = "menu-" + role
        created = await invite(client, name, role)
        passwords[role] = uuid4().hex
        _, headers = await activate(client, name, created["temporary_password"], passwords[role])
        return created["member"]["id"], headers

    _, admin = await member("admin")
    user_id, viewer = await member("viewer")
    admin["X-Workspace-ID"] = viewer["X-Workspace-ID"] = "default"
    outsider = str(uuid4())
    async with runtime.repository.engine.begin() as conn:
        await execute(
            conn,
            """INSERT INTO enterprise_users(id,tenant_id,name)
               VALUES (:id,'other-tenant','External member')""",
            id=UUID(outsider),
        )
        await execute(
            conn,
            """INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
            VALUES (:t,'customer-service','other','Other')""",
            t=settings.tenant_id,
        )

    async def decision(headers: dict, page: str = "extensions") -> tuple[bool, list[str]]:
        response = await client.get(ROOT + "/menu-access", headers=headers)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        item = next(row for row in response.json()["items"] if row["id"] == page)
        return item["allowed"], item["sources"]

    catalog = await client.get(ROOT + "/menus", headers=admin)
    assert catalog.status_code == 200, catalog.text
    assert (await client.get(ROOT + "/menus", headers=viewer)).status_code == 403
    assert await decision(viewer) == (False, ["DEFAULT"])
    role = await client.post(ROOT + "/roles", headers=admin, json={"name": "Menu operators"})
    role_path = ROOT + "/roles/" + role.json()["id"]
    assert (await client.put(role_path + "/members/" + user_id, headers=admin)).status_code == 204
    viewer = await relogin(viewer)
    now = datetime.now(UTC)
    grant = {
        "resource_type": "MENU",
        "action": "ACCESS",
        "resource_id": "menu:extensions",
        "resource_version": "v1",
        "reason": "MENU_TEST",
        "subject_type": "ROLE",
        "subject_id": "viewer",
        "effect": "ALLOW",
        "effective_at": (now - timedelta(days=1)).isoformat(),
    }

    async def create(**changes: str) -> str:
        result = await client.post(GRANTS, headers=admin, json=grant | changes)
        assert result.status_code == 201, result.text
        return result.json()["id"]

    for changes, status in [
        ({"resource_id": "menu:roles"}, 404),
        ({"resource_id": "menu:https://example.org"}, 404),
        ({"resource_version": "v2"}, 404),
        ({"action": "USE"}, 422),
        ({"subject_id": "owner"}, 400),
        ({"subject_type": "USER", "subject_id": str(uuid4())}, 400),
        ({"subject_type": "USER", "subject_id": outsider}, 400),
    ]:
        assert (
            await client.post(GRANTS, headers=admin, json=grant | changes)
        ).status_code == status
    assert (await client.post(GRANTS, headers=viewer, json=grant)).status_code == 403
    await create(expires_at=(now - timedelta(hours=1)).isoformat())
    await create(effect="DENY", effective_at=(now + timedelta(days=1)).isoformat())
    assert await decision(viewer) == (False, ["DEFAULT"])
    platform_id = await create()
    assert await decision(viewer) == (True, ["ROLE"])
    assert (
        await client.get(ROOT + "/menu-access", headers=viewer | {"X-Workspace-ID": "other"})
    ).status_code == 403
    assert (
        await client.post(ROOT + "/roles", headers=viewer, json={"name": "forbidden"})
    ).status_code == 403
    business_subject = {"subject_type": "BUSINESS_ROLE", "subject_id": role.json()["id"]}
    invalid = await client.post(
        GRANTS, headers=admin, json=grant | business_subject | {"subject_id": "Menu operators"}
    )
    assert invalid.status_code == 422
    await create(**business_subject)
    user_deny = await create(subject_type="USER", subject_id=user_id.upper(), effect="DENY")
    assert await decision(viewer) == (False, ["USER"])
    async with runtime.repository.engine.connect() as conn:
        record = await one(
            conn,
            """SELECT details FROM audit_records WHERE tenant_id=:tenant
              AND workspace_id='default' AND action='authorization.grant.create'
              AND resource='menu:extensions' AND details->>'subject_id'=:member
              AND details->>'outcome'='accepted'""",
            tenant=settings.tenant_id,
            member=user_id,
        )
        assert record and record["details"]["effect"] == "DENY"
        assert all("token" not in key and "password" not in key for key in record["details"])
    me = await client.get("/api/v1/me", headers=viewer)
    assert (
        me.json()["menu_access"] == (await client.get(ROOT + "/menu-access", headers=viewer)).json()
    )
    assert (await client.delete(GRANTS + "/" + user_deny, headers=admin)).status_code == 204
    assert await decision(viewer) == (True, ["ROLE"])
    assert (await client.delete(GRANTS + "/" + platform_id, headers=admin)).status_code == 204
    assert await decision(viewer) == (True, ["ROLE"])
    revision = (await client.get("/api/v1/authorization/console/roles", headers=admin)).json()[
        "revision"
    ]
    assert (
        await client.delete(role_path, headers=admin, params={"expected_revision": revision})
    ).status_code == 204
    viewer = await relogin(viewer)
    assert await decision(viewer) == (False, ["DEFAULT"])
    retired = await client.post(GRANTS, headers=admin, json=grant | business_subject)
    assert retired.status_code == 400 and retired.json()["detail"] == "INVALID_GRANT_SUBJECT"
    await create(resource_id="menu:workspace-authorization", subject_id="admin", effect="DENY")
    assert await decision(admin, "workspace-authorization") == (True, ["RECOVERY"])


@pytest.mark.asyncio
async def test_batch_delegation_does_not_authorize_menu_edits() -> None:
    from unittest.mock import AsyncMock

    from agent_platform.core_platform.authorization.bulk_governance import (
        CreateGrantOperation,
        GrantBatchStore,
        RevokeOperation,
    )
    from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
    from agent_platform.core_platform.platform_services.persistence.store import DomainError
    from agent_platform.extension_contracts import BusinessScope

    store = GrantBatchStore(GrantRepository(AsyncMock()))
    grant = GrantInput(
        subject_type="ROLE",
        subject_id="viewer",
        resource_type="MENU",
        resource_id="menu:tools",
        resource_version="v1",
        action="ACCESS",
        effect="DENY",
        reason="MENU_TEST",
        effective_at=datetime.now(UTC),
    )
    store._get_grant = AsyncMock(return_value=grant.model_dump())
    scope = BusinessScope(
        tenant_id="fixture", business_id="customer-service", workspace_id="default"
    )
    for operation in (
        CreateGrantOperation(operation="create", grant=grant),
        RevokeOperation(operation="revoke", id=uuid4()),
    ):
        with pytest.raises(DomainError) as exc:
            await store.validate(AsyncMock(), scope, operation, uuid4(), "operator")
        assert exc.value.code == "BATCH_NOT_AVAILABLE"


def test_builtin_manifest_ownership_and_collisions() -> None:
    from agent_platform.applications.customer_service.menu_registry import valid_menu_identity
    from agent_platform.core_platform.extension_platform.builtins import (
        CUSTOMER_SERVICE_UI_MANIFEST,
        KNOWLEDGE_UI_MANIFEST,
    )

    runtime = SimpleNamespace(
        ui_extensions=SimpleNamespace(
            list=lambda: (CUSTOMER_SERVICE_UI_MANIFEST, KNOWLEDGE_UI_MANIFEST)
        ),
        extensions=SimpleNamespace(is_enabled=lambda key: key != "knowledge"),
    )
    leaves = {leaf.id: leaf for leaf in menu_registry(runtime)}
    assert len(leaves) == len(BUILTINS)
    assert leaves["tickets"].resource_id == "menu:tickets"
    assert leaves["tickets"].permissions == ("ticket.read",)
    assert leaves["tickets"].decide(VIEWER, []) == (True, ["DEFAULT"])
    assert leaves["knowledge"].resource_id == "menu:knowledge"
    assert leaves["knowledge"].permissions == ("knowledge.read",)
    assert leaves["knowledge"].decide(ADMIN, [("ALLOW", "ROLE")]) == (False, ["UNAVAILABLE"])
    runtime.ui_extensions.list = lambda: ()
    assert not next(leaf for leaf in menu_registry(runtime) if leaf.id == "tickets").enabled
    for item_id, path in (
        ("knowledge", "/knowledge"),
        ("roles", "/extensions/roles"),
        ("tools", "/extensions/other"),
        ("sample", "/knowledge/manage"),
        ("sample", "/authorization-check"),
        ("workspace-authorization", "/other"),
    ):
        assert not valid_menu_identity("other", item_id, path)
    assert valid_menu_identity(
        "sample-operations", "sample-operations-home", "/extensions/sample-operations"
    )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_menu_unavailable_capability_and_disabled_scope(platform: tuple) -> None:
    client, runtime, settings = platform
    created = await invite(client, "menu-admin", "admin")
    _, admin = await activate(client, "menu-admin", created["temporary_password"], uuid4().hex)
    scoped = admin | {"X-Workspace-ID": "default"}
    grant = {
        "resource_type": "MENU",
        "resource_version": "v1",
        "resource_id": "menu:tickets",
        "action": "ACCESS",
        "subject_type": "ROLE",
        "subject_id": "admin",
        "effect": "ALLOW",
        "reason": "MENU_TEST",
        "effective_at": datetime.now(UTC).isoformat(),
    }
    assert (await client.post(GRANTS, headers=scoped, json=grant)).status_code == 201

    async def read() -> dict:
        result = await client.get(ROOT + "/menu-access", headers=admin)
        assert result.status_code == 200, result.text
        return {item["id"]: item for item in result.json()["items"]}

    assert (await read())["tickets"]["sources"] == ["ROLE"]
    for capability in ("memory", "customer-service", "knowledge"):
        await runtime.extensions.disable(capability)
    decisions = await read()
    catalog = await client.get(ROOT + "/menus", headers=scoped)
    assert catalog.status_code == 200
    for page in ("knowledge", "tickets"):
        assert decisions[page]["sources"] == ["UNAVAILABLE"]
        assert not decisions[page]["allowed"]
        assert not any(item["id"] == page for item in catalog.json()["items"])
        response = await client.post(
            GRANTS, headers=scoped, json=grant | {"resource_id": "menu:" + page}
        )
        assert response.status_code == 404
    for capability in ("knowledge", "customer-service", "memory"):
        await runtime.extensions.enable(capability)
    assert (await read())["tickets"]["sources"] == ["ROLE"]
    async with runtime.repository.engine.begin() as conn:
        await execute(
            conn,
            """UPDATE tenant_workspaces SET enabled=false WHERE tenant_id=:tenant
            AND business_id='customer-service' AND workspace_id='default'""",
            tenant=settings.tenant_id,
        )
    assert (await client.get(ROOT + "/menu-access", headers=admin)).status_code == 403
    assert (await client.get(ROOT + "/menus", headers=scoped)).status_code == 403
    assert (await client.post(GRANTS, headers=admin, json=grant)).status_code == 403


def test_limited_customer_navigation():
    leaves = {leaf.id: leaf for leaf in BUILTINS}
    member = Principal(
        "fixture", "custom", "agent", resolved_permissions=frozenset({"conversation.read"})
    )
    assert leaves["enterprise"].decide(member, [])[0]
    assert leaves["conversations"].decide(member, [])[0]
    for key in ("business-analytics", "overview", "tickets"):
        assert not leaves[key].decide(member, [("ALLOW", "ROLE")])[0]
