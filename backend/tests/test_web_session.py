import secrets

import pytest
from fastapi import HTTPException, Request, Response
from test_platform_postgres import platform  # noqa: F401

from agent_platform.core_platform.platform_services.identity.local_admin import LocalAdmin
from agent_platform.core_platform.platform_services.identity.web_session import (
    check_browser,
    proof,
    resolve_browser,
    set_browser_session,
)


def browser(token: str = "", site: str = "same-origin") -> Request:
    return Request(
        {
            "type": "http",
            "scheme": "https",
            "path": "/",
            "headers": [
                (b"host", b"console.example"),
                (b"cookie", ("__Host-nd_web=" + token).encode()),
                (b"sec-fetch-site", site.encode()),
                (b"x-nexusdesk-web", b"1"),
            ],
        }
    )


@pytest.mark.parametrize("prefix", ["local_", "ssow_"])
def test_cookie_binding(prefix: str) -> None:
    token = prefix + secrets.token_urlsafe()
    value = "Bearer " + proof(token)
    request = browser(token)
    response = Response()
    set_browser_session(request, response, token)
    header = response.headers["set-cookie"]
    for flag in ("HttpOnly", "Secure", "SameSite=lax", "Path=/", "__Host-nd_web="):
        assert flag in header
    assert resolve_browser(request, None) is None
    assert resolve_browser(request, "Bearer invalid") == "Bearer invalid"
    assert resolve_browser(request, value) == "Bearer " + token
    for bad in (browser(), browser(token + "x"), browser(token, "same-site"), browser("chat_")):
        with pytest.raises(HTTPException, match="invalid_web_session"):
            resolve_browser(bad, value)
    with pytest.raises(HTTPException, match="invalid_web_origin"):
        check_browser(browser(token, "cross-site"))


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_browser_login_and_revocation(platform):  # noqa: F811
    client, runtime, settings = platform
    password = secrets.token_urlsafe(24)
    await LocalAdmin(
        runtime.groups.runtime.engine, settings.tenant_id, settings.password_policy
    ).initialize("web.admin", password)
    client.headers.pop("Authorization")
    client.base_url = "https://test"
    path = "/api/v1/auth/web"
    data = {"username": "web.admin", "password": password}
    assert (await client.post(path + "/login", json=data)).status_code == 403
    headers = {"X-NexusDesk-Web": "1", "Sec-Fetch-Site": "same-origin"}
    result = await client.post(path + "/login", json=data, headers=headers)
    assert result.status_code == 200
    assert set(result.json()) == {"proof"}
    assert (await client.get(path + "/session", headers=headers)).json() == result.json()
    auth = {"Authorization": "Bearer " + result.json()["proof"]}
    assert (await client.get("/api/v1/me")).status_code == 401
    assert (await client.get("/api/v1/me", headers=auth)).status_code == 200
    cookie = client.cookies["__Host-nd_web"]
    assert (await client.post("/api/v1/auth/local/logout", headers=auth)).status_code == 204
    assert "__Host-nd_web" not in client.cookies
    client.cookies.set("__Host-nd_web", cookie)
    assert (await client.get("/api/v1/me", headers=auth)).status_code == 401
