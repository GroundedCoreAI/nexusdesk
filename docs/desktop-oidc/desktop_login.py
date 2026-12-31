"""Desktop OIDC smoke test. Python 3.11+, httpx and PyJWT[crypto]."""

import argparse
import base64
import hashlib
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import jwt

CLIENT = "nexusdesk-desktop"
DEFAULT = "http://127.0.0.1:5173/api/v1/oidc"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def authorize(endpoint: str, issuer: str, verifier: str, nonce: str) -> tuple[str, str]:
    state = secrets.token_urlsafe(32)
    callback = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            # Never log the callback URI containing the code.
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            q = parse_qs(url.query, keep_blank_values=True)
            if (
                url.path != "/callback"
                or self.headers.get("Host") != address
                or q.get("state") != [state]
                or q.get("iss") != [issuer]
                or len(q.get("code", [])) + len(q.get("error", [])) != 1
            ):
                self.send_error(400)
                return
            callback.update(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write("已收到授权结果，可以关闭此页面，返回桌面端。".encode())

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        address = f"127.0.0.1:{server.server_port}"
        redirect = f"http://{address}/callback"
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        params = {
            "client_id": CLIENT,
            "response_type": "code",
            "scope": "openid profile nexusdesk offline_access",
            "prompt": "consent",
            "state": state,
            "nonce": nonce,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
            "redirect_uri": redirect,
        }
        require(
            webbrowser.open(endpoint + "?" + urlencode(params)),
            "Cannot open system browser",
        )
        deadline = time.monotonic() + 600
        server.timeout = 1
        while not callback and time.monotonic() < deadline:
            server.handle_request()
    require(bool(callback), "Authorization timed out")
    require("code" in callback, "Authorization was denied")
    return callback["code"][0], redirect


def run(issuer: str) -> None:
    url = urlsplit(issuer)
    require(
        url.path == "/api/v1/oidc"
        and bool(url.hostname)
        and url.username is None
        and issuer == f"{url.scheme}://{url.netloc}{url.path}"
        and (
            url.scheme == "https"
            or (url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost"})
        ),
        "Use a trusted HTTPS issuer or a local development issuer",
    )
    api = issuer.removesuffix("/oidc")
    with httpx.Client(timeout=15, trust_env=False) as client:
        doc = (
            client.get(issuer + "/.well-known/openid-configuration")
            .raise_for_status()
            .json()
        )
        require(doc["issuer"] == issuer, "Unexpected issuer")
        for field, path in [
            ("authorization_endpoint", "authorize"),
            ("token_endpoint", "token"),
            ("jwks_uri", "jwks"),
            ("userinfo_endpoint", "userinfo"),
            ("revocation_endpoint", "revoke"),
        ]:
            require(doc[field] == issuer + "/" + path, "Unexpected endpoint")
        verifier, nonce = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
        code, redirect = authorize(
            doc["authorization_endpoint"], issuer, verifier, nonce
        )

        def exchange(**params):
            response = client.post(
                doc["token_endpoint"], data={"client_id": CLIENT, **params}
            )
            return response.raise_for_status().json()

        tokens = exchange(
            grant_type="authorization_code",
            code=code,
            redirect_uri=redirect,
            code_verifier=verifier,
        )
        try:
            signed = tokens["id_token"]
            header = jwt.get_unverified_header(signed)
            keys = client.get(doc["jwks_uri"]).raise_for_status().json()["keys"]
            key = next(
                k for k in keys if k["kid"] == header["kid"] and k["alg"] == "RS256"
            )
            claims = jwt.decode(
                signed,
                jwt.PyJWK(key).key,
                algorithms=["RS256"],
                issuer=issuer,
                audience=CLIENT,
                options={"require": ["exp", "iat", "iss", "sub", "aud", "nonce"]},
            )
            require(claims["nonce"] == nonce, "Nonce mismatch")

            def authorized(endpoint):
                return client.get(
                    endpoint,
                    headers={"Authorization": "Bearer " + tokens["access_token"]},
                )

            info = authorized(doc["userinfo_endpoint"]).raise_for_status().json()
            require(info["sub"] == claims["sub"], "UserInfo subject mismatch")
            print("ID Token and UserInfo verified")
            tokens = exchange(
                grant_type="refresh_token", refresh_token=tokens["refresh_token"]
            )
            profile = authorized(api + "/me").raise_for_status().json()
            require(profile["user_id"] == claims["sub"], "API identity mismatch")
            print("Refresh and /me verified")
        finally:
            client.post(
                doc["revocation_endpoint"],
                data={"client_id": CLIENT, "token": tokens["refresh_token"]},
            ).raise_for_status()
        require(authorized(api + "/me").status_code == 401, "Expected revoked session")
        print("Desktop session revoked. Browser remains signed in.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issuer", default=DEFAULT)
    run(parser.parse_args().issuer)
