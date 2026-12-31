"""Fixed registration for the first-party native public client."""

import base64
import hashlib
import hmac
import re
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl
from uuid import UUID

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from fastapi import Request
from fastapi.responses import JSONResponse

from ..platform_settings.settings import Settings

CLIENT = "nexusdesk-desktop"
PREFIX = "/api/v1/oidc"
SCOPES = ("openid", "profile", "nexusdesk", "offline_access")
ACCESS_SECONDS = 900
REFRESH_SECONDS = 30 * 86400


@dataclass(frozen=True)
class Provider:
    issuer: str
    key: RSAPrivateKey
    jwk: dict

    @property
    def origin(self) -> str:
        return self.issuer.removesuffix(PREFIX)

    def id_token(self, user_id: UUID, name: str, params: dict) -> str:
        now = int(time.time())
        claims = {
            "iss": self.issuer,
            "sub": str(user_id),
            "aud": CLIENT,
            "nonce": params["nonce"],
            "iat": now,
            "exp": now + 300,
        }
        if "profile" in params["scope"].split():
            claims["name"] = name
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": self.jwk["kid"]})


def create_provider(settings: Settings) -> Provider | None:
    if not settings.oidc_issuer or not settings.oidc_signing_key:
        return None
    raw = base64.b64decode(settings.oidc_signing_key.get_secret_value(), validate=True)
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, RSAPrivateKey) or key.key_size < 2048:
        raise ValueError("OIDC requires an RSA signing key of at least 2048 bits")
    public = key.public_key()
    der = public.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(public, as_dict=True)
    jwk.update(use="sig", alg="RS256", kid=hashlib.sha256(der).hexdigest()[:24])
    return Provider(settings.oidc_issuer, key, jwk)


def error(code: str = "invalid_request", status: int = 400) -> JSONResponse:
    return JSONResponse({"error": code}, status_code=status)


def valid_authorization(params: dict[str, str]) -> bool:
    callback = re.fullmatch(
        r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/callback", params.get("redirect_uri", "")
    )
    scope = set(params.get("scope", "").split())
    return bool(
        callback
        and 1 <= int(callback[1]) <= 65535
        and params.get("client_id") == CLIENT
        and params.get("response_type") == "code"
        and params.get("response_mode", "query") == "query"
        and re.fullmatch(r"[a-z_]+(?: [a-z_]+)*", params.get("scope", ""))
        and {"openid", "nexusdesk"} <= scope <= set(SCOPES)
        and params.get("prompt", "consent") == "consent"
        and params.get("code_challenge_method") == "S256"
        and re.fullmatch(r"[A-Za-z0-9_-]{43}", params.get("code_challenge", ""))
        and all(re.fullmatch(r"[!-~]{8,512}", params.get(k, "")) for k in ("state", "nonce"))
        and not ({"request", "request_uri", "max_age", "claims", "id_token_hint"} & params.keys())
    )


def verified(params: dict[str, str], form: dict[str, str]) -> bool:
    value = form.get("code_verifier", "")
    if not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", value):
        return False
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest()).decode().rstrip("=")
    )
    return form.get("redirect_uri") == params["redirect_uri"] and hmac.compare_digest(
        challenge, params["code_challenge"]
    )


async def form_data(request: Request) -> dict[str, str]:
    if (
        request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/x-www-form-urlencoded"
    ):
        return {}
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            return {}
        body.extend(chunk)
    try:
        pairs = parse_qsl(
            body.decode("ascii"),
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=16,
            errors="strict",
        )
    except ValueError:
        return {}
    if len(dict(pairs)) != len(pairs) or any("\x00" in value for _, value in pairs):
        return {}
    return dict(pairs)
