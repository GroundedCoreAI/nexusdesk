"""Manage reviewed query grants through the authenticated server API."""

import argparse
import asyncio
import json
import os
from uuid import UUID

import httpx


async def _run(args: argparse.Namespace, token: str) -> int:
    url = httpx.URL(args.base_url)
    if (
        not url.host
        or (
            url.scheme != "https"
            and not (url.scheme == "http" and url.host in {"localhost", "127.0.0.1", "::1"})
        )
        or url.userinfo
    ):
        raise SystemExit("Use HTTPS or a loopback HTTP server without URL credentials.")
    method, suffix = ("POST", "/seed") if args.command == "seed" else ("DELETE", f"/{args.id}")
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=30) as client:
        try:
            response = await client.request(
                method,
                f"/api/v1/authorization/grants{suffix}",
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.RequestError:
            raise SystemExit("Authorization server request failed.") from None
    if not response.is_success:
        raise SystemExit(f"Authorization server returned HTTP {response.status_code}.")
    if response.status_code == 204:
        return 0
    print(json.dumps(response.json()))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed")
    revoke = commands.add_parser("revoke")
    revoke.add_argument("id", type=UUID)
    args = parser.parse_args()
    token = os.environ.get("NEXUSDESK_GRANT_ADMIN_TOKEN")
    if not token:
        parser.error("NEXUSDESK_GRANT_ADMIN_TOKEN is required.")
    return asyncio.run(_run(args, token))


if __name__ == "__main__":
    raise SystemExit(main())
