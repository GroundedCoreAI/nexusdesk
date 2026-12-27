"""Replay the retained Phase 7 demo on two isolated, schema-matched copies.

Run once per source tree (0110 and 0111), then compare the private exports.
The timeline is reconstructed from actual assignment deltas. Refuse incomplete
or unsupported histories rather than treating missing decisions as denials.
"""

import asyncio
import json
import os
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from agent_platform.applications.customer_service.menu_registry import menu_registry
from agent_platform.core_platform.authorization.bindings import RunIdentity
from agent_platform.core_platform.authorization.business_roles import WORKSPACE_ACTIONS, catalog
from agent_platform.core_platform.authorization.menu_access import menu_decisions
from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.authorization.resources import QUERY_RESOURCES
from agent_platform.core_platform.extension_platform.builtins import (
    CUSTOMER_SERVICE_UI_MANIFEST,
    KNOWLEDGE_UI_MANIFEST,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.permissions import PERMISSIONS
from agent_platform.extension_contracts import BusinessScope

# Map the pre-cutover route dependencies to the operations split out of them.
# Keep this baseline independent of the current registry so a new grant or
# registry entry cannot silently modify the reference result.
READ = {
    "application.read",
    "authorization.catalog.read",
    "channel.read",
    "knowledge.browse",
    "memory.browse",
    "metric.read",
    "model.read",
    "monitoring.read",
    "open-platform.read",
    "platform.read",
    "runtime.read",
    "settings.read",
    "team.read",
    "team.task.read",
    "tool.read",
    "workspace.metadata.read",
}
OPERATE = READ | {
    "application.run",
    "approval.process",
    "approval.submit",
    "confirmation.decide",
    "memory.manage",
    "model.invoke",
    "platform.operate",
    "runtime.run",
    "team.task.control",
    "team.task.manage",
    "team.task.review",
    "team.task.submit",
}
ADMIN = OPERATE | {
    "application.manage",
    "application.publish",
    "evaluation.manage",
    "execution.audit",
    "execution.manage",
    "handoff.override",
    "identity.manage",
    "knowledge.acl.manage",
    "metric.seal",
    "monitoring.manage",
    "open-platform.manage",
    "platform.admin",
    "role.assign",
    "settings.manage",
    "team.manage",
}
MAPPED = {"viewer": READ, "operator": OPERATE, "admin": ADMIN}

BUILTINS = menu_registry(
    SimpleNamespace(
        ui_extensions=SimpleNamespace(
            list=lambda: [CUSTOMER_SERVICE_UI_MANIFEST, KNOWLEDGE_UI_MANIFEST]
        ),
        extensions=SimpleNamespace(is_enabled=lambda key: True),
    )
)

TYPES = {
    "local_admin.initialized",
    "member.created",
    "authorization.role.batch",
    "authorization.role.actions",
    "authorization.role.create",
    "authorization.grant.provision",
}
PROFILES = [("service_token", c) for c in ("admin", "operator", "viewer")] + [
    ("service_credential", c) for c in ("operator", "viewer")
]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


async def checkpoint(conn, repo, scope, users, modern):
    people = {}
    roles = await catalog(conn, scope)
    for uid in sorted(users):
        if modern:
            from agent_platform.core_platform.platform_services.identity.memberships import (
                live_access,
            )

            role, permissions = await live_access(conn, scope.tenant_id, uid, scope)
            options = {"resolved_permissions": permissions}
        else:
            role = await conn.scalar(
                text("SELECT role FROM enterprise_users WHERE id=:uid"), {"uid": uid}
            )
            options = {
                "workspace_actions": frozenset(
                    action
                    for row in roles
                    if uid in row["member_ids"] and not row["builtin"]
                    for action in row["actions"]
                    if action in WORKSPACE_ACTIONS
                )
            }
        people[str(uid)] = (
            Principal(
                scope.tenant_id, role, "replay", user_id=str(uid), auth_source="local", **options
            )
            if role
            else None
        )
    for source, code in PROFILES:
        options = {}
        if modern:
            from agent_platform.core_platform.platform_services.identity.machine_profiles import (
                machine_permissions,
            )

            options = {"resolved_permissions": machine_permissions(source, code)}
        people[source + "/" + code] = Principal(
            scope.tenant_id, code, source, auth_source=source, **options
        )
    results = {}
    for key, user in people.items():
        entry = {"actions": [], "menus": {}, "objects": {}, "role": None}
        results[key] = entry
        if user is None:
            continue
        entry["role"] = user.role
        entry["actions"] = sorted(user.permissions)
        items = (await menu_decisions(conn, scope, user, BUILTINS))["items"]
        entry["menus"] = {item["resource_id"]: [item["allowed"], item["sources"]] for item in items}
        for resource in QUERY_RESOURCES.values():
            identity = RunIdentity(principal_id=key, role=user.role, **scope.model_dump())
            result = await repo.evaluate(identity, resource.resource_id, resource.version, conn)
            allowed = bool(
                result.allowed
                and result.resource_enabled
                and resource.permission in result.permissions
                and (not result.connector or result.connector.allowed)
            )
            entry["objects"][f"{resource.resource_id}/{resource.version}/INVOKE"] = [
                allowed,
                result.allowed,
                list(map(str, result.matched_grant_ids)),
                list(result.effects),
            ]
    return results


async def replay(conn, modern):
    scope = BusinessScope(
        **(
            await conn.execute(
                text("SELECT tenant_id,business_id,workspace_id FROM tenant_workspaces")
            )
        )
        .mappings()
        .one()
    )
    require(
        await conn.scalar(text("SELECT version_num FROM alembic_version"))
        == ("0111_scoped_assignments" if modern else "0110_unified_roles"),
        "schema mismatch",
    )
    unsupported = await conn.scalar(
        text("""SELECT EXISTS(SELECT FROM knowledge_acl_bindings)
        OR EXISTS(SELECT FROM authorization_decision_records) OR EXISTS(SELECT FROM staff_accounts)
        OR EXISTS(SELECT FROM enterprise_users WHERE NOT enabled OR tenant_id<>:tenant)
        OR EXISTS(SELECT FROM roles WHERE retired_at IS NOT NULL)
        OR EXISTS(SELECT FROM resource_grants WHERE status<>'ACTIVE' OR expires_at IS NOT NULL
            OR effective_at>created_at OR resource_type<>'TOOL')"""),
        {"tenant": scope.tenant_id},
    )
    require(
        not unsupported,
        "different fixture requires replay of additional policy or decision sources",
    )
    rows = (
        (
            await conn.execute(
                text("""SELECT action,resource,details,created_at FROM audit_records
        WHERE action LIKE 'authorization.%' OR action LIKE 'member.%' OR action='local_admin.initialized'
        ORDER BY created_at,id""")
            )
        )
        .mappings()
        .all()
    )
    require(
        all(
            r["action"] in TYPES or r["action"].startswith("authorization.department.")
            for r in rows
        ),
        "unhandled event",
    )
    users = set((await conn.execute(text("SELECT id FROM enterprise_users"))).scalars())
    roles = {
        r["id"]: r["code"]
        for r in (await conn.execute(text("SELECT id,code FROM roles"))).mappings()
    }
    require(
        {UUID(r["resource"]) for r in rows if r["action"] == "authorization.role.create"}
        == {rid for rid, code in roles.items() if not code},
        "role history incomplete",
    )
    require(
        {UUID(r["resource"]) for r in rows if r["action"] == "authorization.role.batch"}
        == set((await conn.execute(text("SELECT event_id FROM role_change_receipts"))).scalars()),
        "receipt mismatch",
    )
    grants = (
        await conn.execute(
            text(
                "SELECT subject_id,resource_id,resource_version,action,effect,created_at FROM resource_grants"
            )
        )
    ).all()
    require(
        Counter(map(tuple, grants))
        == Counter(
            (
                r["details"]["subject_id"],
                r["resource"],
                r["details"]["resource_version"],
                r["details"]["grant_action"],
                r["details"]["effect"],
                r["created_at"],
            )
            for r in rows
            if r["action"] == "authorization.grant.provision"
        ),
        "grant history incomplete",
    )
    repo = GrantRepository(conn.engine)
    timeline = {}
    for when, group in groupby(reversed(rows), key=lambda row: row["created_at"]):
        timeline[when.isoformat()] = await checkpoint(conn, repo, scope, users, modern)
        for event in group:
            kind, details = event["action"], event["details"]
            if kind.startswith("authorization.department."):
                continue  # Local department links confer no implicit rights.
            if kind == "authorization.grant.provision":
                result = await conn.execute(
                    text(
                        "DELETE FROM resource_grants WHERE subject_id=:subject AND resource_id=:target AND created_at=:clock"
                    ),
                    {"subject": details["subject_id"], "target": event["resource"], "clock": when},
                )
                require(result.rowcount == 1, "grant mismatch")
                continue
            rid = UUID(event["resource"])
            if kind == "authorization.role.batch":
                for delta in details["changes"]:
                    uid = UUID(delta["member_id"])
                    require(uid in users, "unknown member")
                    for role in delta["added"]:
                        result = await conn.execute(
                            text(
                                "DELETE FROM role_memberships WHERE role_id=:rid AND user_id=:uid"
                            ),
                            {"rid": UUID(role), "uid": uid},
                        )
                        require(result.rowcount == 1, "membership delta mismatch")
                    for role in delta["removed"]:
                        params = {"rid": UUID(role), "uid": uid, **scope.model_dump()}
                        if roles[UUID(role)] == "admin":
                            params.update(business_id="*", workspace_id="*")
                        sql = (
                            "INSERT INTO role_memberships VALUES (:rid,:uid,:business_id,:workspace_id)"
                            if modern
                            else "INSERT INTO role_memberships VALUES (:rid,:uid)"
                        )
                        await conn.execute(text(sql), params)
            elif kind == "authorization.role.actions":
                require(not details["before"], "unexpected action history")
                removed = await conn.execute(
                    text("DELETE FROM role_actions WHERE role_id=:rid RETURNING action_code"),
                    {"rid": rid},
                )
                require(sorted(removed.scalars()) == sorted(details["after"]), "action mismatch")
            elif kind in {"member.created", "local_admin.initialized"}:
                if kind == "local_admin.initialized":
                    result = await conn.execute(
                        text("DELETE FROM role_memberships WHERE user_id=:uid RETURNING role_id"),
                        {"uid": rid},
                    )
                    require(roles[result.scalar_one()] == "admin", "bootstrap mismatch")
                require(
                    not await conn.scalar(
                        text("SELECT count(*) FROM role_memberships WHERE user_id=:uid"),
                        {"uid": rid},
                    ),
                    "unexplained membership",
                )
                users.remove(rid)
    require(
        not users and not await conn.scalar(text("SELECT count(*) FROM role_actions")),
        "unexplained state",
    )
    return {
        "scope": scope.model_dump(),
        "events": len(rows),
        "timeline": timeline,
        "actions": sorted(PERMISSIONS),
    }


async def export(path, modern):
    url = make_url(os.environ["TEST_DATABASE_URL"])
    require(
        url.host == "127.0.0.1" and url.database == ("replay" if modern else "before0111"),
        "isolated database required",
    )
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            result = await replay(conn, modern)
            await conn.rollback()
        with path.open("x") as output:
            json.dump(result, output, sort_keys=True)
    finally:
        await engine.dispose()


def compare(old, new):
    require(
        old["scope"] == new["scope"] and old["events"] == new["events"], "scope or event mismatch"
    )
    require(old["timeline"].keys() == new["timeline"].keys(), "missing time boundary")
    require(set(old["actions"]) | ADMIN == set(new["actions"]), "unmapped permission registry")
    counts = Counter()
    changes = Counter()
    for when, people in old["timeline"].items():
        updated = new["timeline"][when]
        require(people.keys() == updated.keys(), "identity mismatch")
        for key, entry in people.items():
            other = updated[key]
            require(entry["role"] == other["role"], "login or projection mismatch")
            counts["profiles" if "/" in key else "humans"] += 1
            for action in old["actions"]:
                require(
                    (action in entry["actions"]) == (action in other["actions"]),
                    f"changed action {action}",
                )
                counts["actions"] += 1
            expected = set(entry["actions"]) | MAPPED.get(entry["role"], set())
            require(
                expected == set(other["actions"]),
                f"mapped action delta: {expected ^ set(other['actions'])}",
            )
            counts["mapped_actions"] += len(ADMIN)
            require(entry["objects"] == other["objects"], "resource decision changed")
            counts["objects"] += len(entry["objects"])
            require(entry["menus"].keys() == other["menus"].keys(), "menu set mismatch")
            for menu, decision in entry["menus"].items():
                counts["menus"] += 1
                after = other["menus"][menu]
                if decision != after:
                    leaf = next(x for x in BUILTINS if x.resource_id == menu)
                    require(
                        entry["role"] == "custom"
                        and decision == [True, ["DEFAULT"]]
                        and after == [False, ["UNAVAILABLE"]]
                        and not set(leaf.permissions) <= set(other["actions"]),
                        f"unexplained menu delta {menu}",
                    )
                    changes[menu] += 1
    return {
        "events": old["events"],
        "boundaries": len(old["timeline"]),
        "comparisons": counts,
        "hidden_by_missing_action": changes,
    }


if __name__ == "__main__":
    os.umask(0o077)
    mode = sys.argv[1]
    if mode == "compare":
        print(
            json.dumps(compare(*(json.loads(Path(p).read_text()) for p in sys.argv[2:])), indent=2)
        )
    else:
        require(mode in {"before", "after"}, "expected before, after or compare")
        asyncio.run(export(Path(sys.argv[2]), mode == "after"))
