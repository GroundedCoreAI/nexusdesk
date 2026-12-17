from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from test_platform_postgres import conversation, create_agent, create_published_application
from test_platform_postgres import platform as _platform

from agent_platform.business_capabilities.customer_service.service_apps.models import (
    ReceptionPolicy,
)
from agent_platform.business_capabilities.customer_service.service_apps.reception import (
    select_member,
)

platform = _platform


def test_reception_policy():
    primary, other = uuid4(), uuid4()
    policy = ReceptionPolicy(
        team_id=uuid4(),
        routes=[{"keyword": "return", "agent_id": other}],
        handoff_words=["complaint"],
        start_hour=22,
        end_hour=6,
        utc_offset=0,
        max_turns=3,
    )
    now = datetime(2026, 1, 1, 23, tzinfo=UTC)
    assert select_member(policy, "Return", primary, now, 0) == other
    assert select_member(policy, "other", primary, now, 1) == primary
    assert select_member(policy, "return complaint", primary, now, 1) is None
    assert select_member(policy, "return", primary, now, 3) is None
    assert select_member(policy, "return", primary, now.replace(hour=6), 1) is None


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_service_result(platform):
    client, _, _ = platform
    conv = await conversation(client)
    base = "/api/v1/conversations/" + conv["id"]
    data = {"resolved": True, "rating": 4}
    assert (await client.post(base + "/outcome", json=data)).status_code == 409
    closed = await client.post(
        base + "/transition", json={"operation": "close", "revision": conv["revision"]}
    )
    assert closed.status_code == 200, closed.text
    assert (await client.post(base + "/outcome", json={"resolved": False})).status_code == 422
    saved = await client.post(base + "/outcome", json=data)
    assert saved.status_code == 200, saved.text
    assert (await client.post(base + "/outcome", json=data)).status_code == 409
    report = await client.get("/api/v1/conversations/analytics")
    assert report.status_code == 200, report.text
    assert report.json()["reviewed"] == 1 and float(report.json()["rating"]) == 4
    for action in ("reopen", "close"):
        current = (await client.get(base)).json()
        changed = await client.post(
            base + "/transition", json={"operation": action, "revision": current["revision"]}
        )
        assert changed.status_code == 200, changed.text
    assert (await client.get(base)).json()["outcome"] is None
    assert (await client.get("/api/v1/conversations/analytics")).json()["reviewed"] == 0
    assert (await client.post(base + "/outcome", json=data)).status_code == 200
    assert (await client.get("/api/v1/conversations/analytics")).json()["first_contact"] == 0


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_team_release_and_delegate(platform):
    client, services, settings = platform
    primary, _ = await create_agent(client)
    other, _ = await create_agent(client)
    team = await client.post(
        "/api/v1/ai-teams",
        json={
            "name": "Reception",
            "description": "Test reception",
            "settings": {"realtime": True},
            "members": [{"agent_id": a["id"], "role": "support"} for a in [primary, other]],
            "owner_agent_id": primary["id"],
            "default_agent_id": primary["id"],
        },
    )
    assert team.status_code == 201, team.text
    app = await create_published_application(client, primary)
    path = "/api/v1/service-apps/" + app["key"]
    rules = {
        **app["rules"],
        "reception": {
            "team_id": team.json()["id"],
            "handoff_words": ["urgent"],
            "routes": [{"keyword": "return", "agent_id": other["id"]}],
        },
    }
    updated = await client.put(path, json={"revision": app["revision"], "rules": rules})
    assert updated.status_code == 200, updated.text
    detail = (await client.get(path)).json()
    assert detail["rules"]["reception"]["team_id"] == team.json()["id"]
    result = await client.post(path + "/publish", json={"revision": detail["revision"]})
    assert result.status_code == 200, result.text
    business = services.groups.business
    async with services.repository.engine.begin() as c:
        context = await business.customer.application_runtime.resolve(
            c, settings.tenant_id, app["id"], 2
        )
        assert len(context.team["members"]) == 2
        for message in ["return", "urgent"]:
            row = await business.conversations.create(
                settings.tenant_id,
                "test",
                str(uuid4()),
                UUID(primary["id"]),
                connection=c,
                application_id=UUID(app["id"]),
                application_version=2,
                agent_version=1,
            )
            reply = await business.customer.send(
                settings.tenant_id, "test", row["id"], message, c, application_context=context
            )
            if message == "urgent":
                assert reply["handoff"]["status"] == "waiting" and not reply["run"]
            else:
                run_id = reply["run"]["id"]
    run = await services.repository.get(run_id, settings.tenant_id)
    assert run["config"]["agent"]["id"] == other["id"]
    for version in (1, 2):
        revision = (await client.get(path)).json()["revision"]
        restored = await client.post(
            path + "/rollback", json={"revision": revision, "version": version}
        )
        assert restored.status_code == 200, restored.text
        assert restored.json()["published_version"] == version + 2
