"""Avatar storage, upload/reset semantics and the authenticated read endpoint."""

import hashlib
from uuid import uuid4

import pytest
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform

from agent_platform.business_capabilities.agent_config import avatars, teams
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.extension_contracts import BusinessScope

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]

SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><rect width="8" height="8"/></svg>'
)
SVG_V2 = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><circle r="4"/></svg>'
SVG_V3 = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0h8"/></svg>'
UPLOAD_PNG = b"\x89PNG\r\n\x1a\n" + b"uploaded-avatar"


async def test_agent_avatar_roundtrip_and_upload_protection(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="default"
    )
    agent_id = agent["id"]
    async with runtime.repository.engine.begin() as c:
        assert await avatars.store(c, scope, "agent", agent_id, SVG, "image/svg+xml")
        # Identical official bytes are a no-op on repeated imports.
        assert not await avatars.store(c, scope, "agent", agent_id, SVG, "image/svg+xml")
        assert await avatars.store(c, scope, "agent", agent_id, SVG_V2, "image/svg+xml")
        # A user upload lives beside the official row and wins on reads.
        with pytest.raises(DomainError) as invalid:
            await avatars.store(
                c, scope, "agent", agent_id, b"not-a-png", "image/png", source="upload"
            )
        assert invalid.value.code == "avatar_invalid" and invalid.value.status == 400
        assert await avatars.store(
            c, scope, "agent", agent_id, UPLOAD_PNG, "image/png", source="upload"
        )
        assert not await avatars.store(
            c, scope, "agent", agent_id, UPLOAD_PNG, "image/png", source="upload"
        )
        # A later official import still refreshes only the official row.
        assert await avatars.store(c, scope, "agent", agent_id, SVG_V3, "image/svg+xml")
        stored = await avatars.load(c, scope, "agent", agent_id)
        assert stored["bytes"] == UPLOAD_PNG and stored["source"] == "upload"

    digest = hashlib.sha256(UPLOAD_PNG).hexdigest()
    expected = f"/api/v1/avatars/agent/{agent_id}?v={digest}"
    detail = (await client.get(f"/api/v1/agents/{agent_id}")).json()
    assert detail["avatar_url"] == expected and detail["avatar_source"] == "upload"
    catalog = (await client.get("/api/v1/agents/catalog")).json()
    assert catalog["items"][0]["avatar_url"] == expected
    assert catalog["items"][0]["avatar_source"] == "upload"
    listed = (await client.get("/api/v1/agents")).json()
    assert listed[0]["avatar_url"] == expected

    response = await client.get(expected)
    assert response.status_code == 200 and response.content == UPLOAD_PNG
    assert response.headers["content-type"].startswith("image/png")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-security-policy"] == "default-src 'none'; sandbox"
    assert "immutable" in response.headers["cache-control"]
    short = await client.get(f"/api/v1/avatars/agent/{agent_id}")
    assert "immutable" not in short.headers["cache-control"]

    # Reset falls back to the latest official bytes stored underneath.
    official_digest = hashlib.sha256(SVG_V3).hexdigest()
    reset = await client.delete(expected.split("?")[0])
    assert reset.status_code == 200
    assert reset.json() == {
        "avatar_url": f"/api/v1/avatars/agent/{agent_id}?v={official_digest}",
        "avatar_source": "official",
    }
    restored = await client.get(f"/api/v1/avatars/agent/{agent_id}")
    assert restored.status_code == 200 and restored.content == SVG_V3

    # Another scope reads neither the URL nor the bytes.
    other = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="other"
    )
    async with runtime.repository.engine.begin() as c:
        assert await avatars.load(c, other, "agent", agent_id) is None
        assert await avatars.urls_for(c, other, "agent", [agent_id]) == {}
    assert (await client.get(f"/api/v1/avatars/agent/{uuid4()}")).status_code == 404


async def test_upload_endpoint_validation_and_permissions(platform):
    client, _runtime, _settings = platform
    agent, _ = await create_agent(client)
    agent_id = agent["id"]
    path = f"/api/v1/avatars/agent/{agent_id}"

    # Instance credentials can manage agents but not upload as a viewer.
    denied = await client.put(
        path,
        headers={"Authorization": "Bearer platform-viewer", "Content-Type": "image/png"},
        content=UPLOAD_PNG,
    )
    assert denied.status_code == 403

    uploaded = await client.put(path, headers={"Content-Type": "image/png"}, content=UPLOAD_PNG)
    assert uploaded.status_code == 200
    body = uploaded.json()
    assert body["avatar_source"] == "upload"
    assert body["avatar_url"] == (
        f"/api/v1/avatars/agent/{agent_id}?v={hashlib.sha256(UPLOAD_PNG).hexdigest()}"
    )

    # Missing content type falls back to sniffing the image bytes.
    sniffed = await client.put(
        path,
        headers={"Content-Type": "application/octet-stream"},
        content=SVG_V2,
    )
    assert sniffed.status_code == 200 and sniffed.json()["avatar_source"] == "upload"

    unsupported = await client.put(
        path, headers={"Content-Type": "text/plain"}, content=b"hello world"
    )
    assert unsupported.status_code == 415
    invalid = await client.put(path, headers={"Content-Type": "image/png"}, content=b"not-a-png")
    assert invalid.status_code == 400
    unsafe_svg = await client.put(
        path,
        headers={"Content-Type": "image/svg+xml"},
        content=b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
    )
    assert unsafe_svg.status_code == 400
    oversized = await client.put(
        path,
        headers={"Content-Type": "image/png"},
        content=UPLOAD_PNG + b"0" * avatars.UPLOAD_MAX_BYTES,
    )
    assert oversized.status_code == 413
    missing = await client.put(
        f"/api/v1/avatars/agent/{uuid4()}",
        headers={"Content-Type": "image/png"},
        content=UPLOAD_PNG,
    )
    assert missing.status_code == 404


async def test_team_and_member_avatars_in_list_and_detail(platform):
    client, runtime, settings = platform
    agent, _ = await create_agent(client)
    scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="default"
    )
    async with runtime.repository.engine.begin() as c:
        saved = await teams.save_team(
            c,
            scope,
            "tester",
            teams.TeamDraft(
                name="头像团队",
                description="验证团队头像",
                settings=teams.TeamSettings(realtime=True, icon=2),
                members=[
                    teams.TeamMemberInput(
                        agent_id=agent["id"], role="负责人", responsibility="交付"
                    )
                ],
                owner_agent_id=agent["id"],
                default_agent_id=agent["id"],
            ),
        )
        team_icon = b"<svg>team</svg>"
        assert await avatars.store(c, scope, "team", saved["id"], team_icon, "image/svg+xml")
        assert await avatars.store(c, scope, "agent", agent["id"], SVG, "image/svg+xml")

    team_id = str(saved["id"])
    team_url = "/api/v1/avatars/team/" + team_id + "?v=" + hashlib.sha256(team_icon).hexdigest()
    agent_url = "/api/v1/avatars/agent/" + agent["id"] + "?v=" + hashlib.sha256(SVG).hexdigest()
    rows = (await client.get("/api/v1/ai-teams")).json()
    assert rows[0]["avatar_url"] == team_url
    detail = (await client.get(f"/api/v1/ai-teams/{team_id}")).json()
    assert detail["avatar_url"] == team_url
    assert detail["members"][0]["avatar_url"] == agent_url
    options = (await client.get("/api/v1/ai-teams/options")).json()
    assert options["agents"][0]["avatar_url"] == agent_url
    response = await client.get(team_url)
    assert response.status_code == 200 and response.content == team_icon

    uploaded = await client.put(
        f"/api/v1/avatars/team/{team_id}",
        headers={"Content-Type": "image/png"},
        content=UPLOAD_PNG,
    )
    assert uploaded.status_code == 200 and uploaded.json()["avatar_source"] == "upload"
    detail = (await client.get(f"/api/v1/ai-teams/{team_id}")).json()
    assert detail["avatar_url"] == uploaded.json()["avatar_url"]
    reset = await client.delete(f"/api/v1/avatars/team/{team_id}")
    assert reset.json()["avatar_url"] == team_url
    assert reset.json()["avatar_source"] == "official"
