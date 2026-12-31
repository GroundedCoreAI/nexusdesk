import base64
import hashlib
import secrets
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from test_platform_postgres import _platform_session

from agent_platform.core_platform.platform_services.identity.local_admin import LocalAdmin
from agent_platform.core_platform.platform_services.identity.oidc_protocol import (
    CLIENT,
    PREFIX,
    create_provider,
    valid_authorization,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

ORIGIN = "https://desktop.example"
ISSUER = ORIGIN + PREFIX
CALLBACK = "http://127.0.0.1:45555/callback"


def authorization(verifier: str) -> dict:
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    return {
        "client_id": CLIENT,
        "response_type": "code",
        "redirect_uri": CALLBACK,
        "state": secrets.token_urlsafe(),
        "nonce": secrets.token_urlsafe(),
        "scope": "openid profile nexusdesk offline_access",
        "prompt": "consent",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }


def test_registration() -> None:
    assert create_provider(Settings(_env_file=None, oidc_issuer="", oidc_signing_key=None)) is None
    params = authorization(secrets.token_urlsafe(48))
    assert valid_authorization(params)
    for bad in [
        "http://localhost:4599/callback",
        "https://example.com/callback",
        CALLBACK + "?next=x",
        CALLBACK + "#x",
        CALLBACK + "/",
        "http://127.0.0.1:99999/callback",
    ]:
        assert not valid_authorization({**params, "redirect_uri": bad})
    for k, v in [
        ("response_type", "token"),
        ("client_id", "other"),
        ("scope", "openid"),
        ("code_challenge_method", "plain"),
        ("nonce", ""),
        ("state", ""),
    ]:
        assert not valid_authorization({**params, k: v})


@pytest.mark.asyncio
@pytest.mark.postgres
@pytest.mark.parametrize("source", ["local", "sso"])
async def test_desktop_grants(monkeypatch, source):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    monkeypatch.setenv("AGENT_OIDC_SIGNING_KEY", base64.b64encode(pem).decode())
    monkeypatch.setenv("AGENT_OIDC_ISSUER", ISSUER)
    async with _platform_session() as (client, runtime, settings):
        client.base_url = ORIGIN
        headers = {"X-NexusDesk-Web": "1", "Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
        if source == "sso":
            from test_enterprise_identity import IDENTITY, mock_flow, provider
            from test_enterprise_identity import result as sso_result

            config, _ = await provider(client)
            await mock_flow(client, runtime, config, monkeypatch)
            member = (await client.get(IDENTITY + "/users")).json()["items"][0]
            updated = await client.put(
                IDENTITY + "/users/" + member["id"],
                json={"name": member["name"], "role": "viewer", "enabled": True, "revision": 1},
            )
            assert updated.status_code == 200
            response, _ = await mock_flow(client, runtime, config, monkeypatch, web=True)
            proof = sso_result(response)["proof"]
        else:
            pw = secrets.token_urlsafe(32)
            await LocalAdmin(
                runtime.groups.runtime.engine, settings.tenant_id, settings.password_policy
            ).initialize("desktop.user", pw)
            login = await client.post(
                "/api/v1/auth/web/login",
                json={"username": "desktop.user", "password": pw},
                headers=headers,
            )
            proof = login.json()["proof"]
        client.headers.pop("Authorization")
        web = {**headers, "Authorization": "Bearer " + proof}
        doc = (await client.get(ISSUER + "/.well-known/openid-configuration")).json()
        assert doc["issuer"] == ISSUER
        jwk = (await client.get(doc["jwks_uri"])).json()["keys"][0]
        assert "d" not in jwk
        verifier = secrets.token_urlsafe(48)
        params = authorization(verifier)

        async def consent(action="approve"):
            start = await client.get(doc["authorization_endpoint"], params=params)
            assert start.status_code == 303
            handle = parse_qs(urlsplit(start.headers["location"]).query)["request"][0]
            form = {"handle": handle, "action": action}
            decision = ISSUER + "/decision"
            assert (
                await client.post(
                    decision, json=form, headers={**web, "Origin": "https://other.example"}
                )
            ).status_code == 403
            result = await client.post(decision, json=form, headers=web)
            assert result.status_code == 200, result.text
            assert (await client.post(decision, json=form, headers=web)).status_code == 400
            cb = parse_qs(urlsplit(result.json()["redirect_uri"]).query)
            assert cb["state"] == [params["state"]] and cb["iss"] == [ISSUER]
            return cb

        assert (await consent("deny"))["error"] == ["access_denied"]

        async def post(**fields):
            return await client.post(doc["token_endpoint"], data={"client_id": CLIENT, **fields})

        data = {
            "grant_type": "authorization_code",
            "redirect_uri": CALLBACK,
            "code_verifier": verifier,
        }
        for k, v in [
            ("code_verifier", secrets.token_urlsafe(48)),
            ("redirect_uri", CALLBACK + "x"),
        ]:
            code = (await consent())["code"][0]
            assert (await post(code=code, **{**data, k: v})).json()["error"] == "invalid_grant"
            assert (await post(code=code, **data)).status_code == 400

        async def grant():
            code = (await consent())["code"][0]
            result = await post(code=code, **data)
            assert result.status_code == 200, result.text
            assert (await post(code=code, **data)).status_code == 400
            return result.json()

        def bearer(tokens):
            return {"Authorization": "Bearer " + tokens["access_token"]}

        async def renew(tokens):
            return await post(grant_type="refresh_token", refresh_token=tokens["refresh_token"])

        params["scope"] = "openid nexusdesk"
        short = await grant()
        assert "refresh_token" not in short
        assert (
            "name" not in (await client.get(doc["userinfo_endpoint"], headers=bearer(short))).json()
        )
        assert (
            await client.post(
                doc["revocation_endpoint"],
                data={"client_id": CLIENT, "token": short["access_token"]},
            )
        ).status_code == 200
        assert (await client.get("/api/v1/me", headers=bearer(short))).status_code == 401
        params["scope"] = "openid profile nexusdesk offline_access"
        tokens = await grant()
        claims = jwt.decode(
            tokens["id_token"],
            jwt.PyJWK(jwk).key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=CLIENT,
        )
        assert claims["nonce"] == params["nonce"]
        info = await client.get(doc["userinfo_endpoint"], headers=bearer(tokens))
        assert info.json()["sub"] == claims["sub"]
        rotated = (await renew(tokens)).json()
        assert (await client.get("/api/v1/me", headers=bearer(tokens))).status_code == 401
        assert (await client.get("/api/v1/me", headers=bearer(rotated))).status_code == 200
        assert (await renew(tokens)).status_code == 400
        assert (await renew(rotated)).status_code == 400
        assert (await client.get("/api/v1/me", headers=bearer(rotated))).status_code == 401
        tokens = await grant()
        if source == "sso":
            assert (
                await client.get(IDENTITY + "/users", headers=bearer(tokens))
            ).status_code == 403
            assert (await client.post("/api/v1/sso/logout", headers=web)).status_code == 200
        else:
            assert (await client.post("/api/v1/auth/local/logout", headers=web)).status_code == 204
        assert (await client.get("/api/v1/me", headers=bearer(tokens))).status_code == 200
        assert (
            await client.post(
                doc["revocation_endpoint"],
                data={"token": tokens["refresh_token"], "client_id": CLIENT},
            )
        ).status_code == 200
        assert (await client.get("/api/v1/me", headers=bearer(tokens))).status_code == 401
