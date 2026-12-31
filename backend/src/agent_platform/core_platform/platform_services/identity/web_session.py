"""Browser credentials require both an HttpOnly cookie and an explicit session proof."""

import hashlib
import hmac

from fastapi import HTTPException, Request, Response


def _cookie(request: Request) -> str:
    if request.url.hostname in {"localhost", "127.0.0.1", "::1"} and request.url.scheme == "http":
        return "nd_local_web"
    return "__Host-nd_web"


def check_browser(request: Request) -> None:
    # Only first-party fetches can set this custom header without a CORS preflight.
    if (
        request.headers.get("x-nexusdesk-web") != "1"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
        or request.headers.get("origin") == "null"
        or ("origin" in request.headers and "sec-fetch-site" not in request.headers)
    ):
        raise HTTPException(403, "invalid_web_origin")


def proof(token: str) -> str:
    # Domain separation keeps the proof distinct from the stored session digest.
    source = "local" if token.startswith("local_") else "sso"
    digest = hashlib.sha256(("nexusdesk-web-v1:" + token).encode()).hexdigest()
    return f"web_{source}_{digest}"


def browser_token(request: Request) -> str:
    value = request.cookies.get(_cookie(request), "")
    return value if value.startswith(("local_", "ssow_")) else ""


def set_browser_session(request: Request, response: Response, token: str) -> None:
    name = _cookie(request)
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        name, token, httponly=True, secure=name.startswith("__Host-"), samesite="lax", path="/"
    )


def clear_browser_session(request: Request, response: Response) -> None:
    name = _cookie(request)
    response.delete_cookie(name, path="/", secure=name.startswith("__Host-"), httponly=True)


def resolve_browser(request: Request, authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer web_"):
        return authorization
    token = browser_token(request)
    if (
        not token
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
        or not hmac.compare_digest(authorization.encode(), ("Bearer " + proof(token)).encode())
    ):
        raise HTTPException(401, "invalid_web_session")
    return "Bearer " + token
