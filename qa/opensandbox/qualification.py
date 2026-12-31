"""Phase 0 candidate checks and an explicitly requested, single-use SDK trial."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import platform
import re
import sys
import time
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from opensandbox import Sandbox, SandboxManager
from opensandbox.config import ConnectionConfig
from opensandbox.exceptions.sandbox import SandboxApiException
from opensandbox.models.execd import RunCommandOpts
from opensandbox.models.sandboxes import NetworkPolicy, SandboxFilter
from opensandbox.transport.retry import RetryPolicy

ROOT = Path(__file__).resolve().parent
CANDIDATE = json.loads((ROOT / "candidate.json").read_text())
PINS = ("server_digest", "execd_digest", "egress_digest", "workload_digest")


def _endpoint(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?/?", value
    ):
        return False
    try:
        url = urlsplit(value)
        return bool(url.hostname) and url.port != 0
    except ValueError:
        return False


def missing(candidate, *, credential_present):
    if not isinstance(candidate, dict):
        return ["manifest"]
    issues = []
    if set(candidate) - set(CANDIDATE):
        issues.append("unexpected_fields")
    if not _endpoint(candidate.get("endpoint")):
        issues.append("endpoint")
    if not credential_present:
        issues.append("credential")
    for k in PINS:
        value = candidate.get(k)
        if not isinstance(value, str) or not re.fullmatch(
            r"sha256:[a-f0-9]{64}", value
        ):
            issues.append(k)
    for k, expected in CANDIDATE.items():
        if expected is not None and (
            type(candidate.get(k)) is not type(expected) or candidate[k] != expected
        ):
            issues.append(k)
    return issues


def ready(candidate, *, credential_present):
    return not missing(candidate, credential_present=credential_present)


def recovery(matches, *, complete, owned, expired, independently_absent):
    if type(matches) is not int or matches < 0 or not complete or matches > 1:
        return "hold"
    if matches == 1:
        return "cleanup" if owned else "hold"
    return "release" if expired and independently_absent else "hold"


def fingerprint(candidate):
    payload = json.dumps(candidate, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def configuration(candidate, key):
    # The SDK sends the management key to proxy endpoints returned by the server.
    gateway = httpx.URL("https://" + urlsplit(candidate["endpoint"]).netloc)

    async def require_gateway(request: httpx.Request) -> None:
        if (
            request.url.scheme != "https"
            or request.url.netloc != gateway.netloc
            or request.url.userinfo
            or request.headers["host"] != gateway.netloc.decode("ascii")
        ):
            raise ValueError("unexpected OpenSandbox gateway")

    return ConnectionConfig(
        domain=urlsplit(candidate["endpoint"]).netloc,
        protocol="https",
        api_key=key,
        request_timeout=timedelta(seconds=10),
        disable_metrics=True,
        follow_redirects=False,
        use_server_proxy=True,
        event_hooks={"request": [require_gateway]},
        retry_policy=RetryPolicy(max_retries=0, wake_retry_enabled=False),
    )


async def lookup(manager, metadata, expected_id):
    """Read all pages. An unfiltered response or inconsistent pagination is inconclusive."""
    seen = set()
    total = None
    for page in range(1, 101):
        result = await manager.list_sandbox_infos(
            SandboxFilter(metadata=metadata, page=page, page_size=10)
        )
        info = result.pagination
        if info.page != page or (total is not None and total != info.total_items):
            return "unknown"
        total = info.total_items
        for item in result.sandbox_infos:
            if (item.metadata or {}).get("correlation_id") != metadata[
                "correlation_id"
            ] or item.id in seen:
                return "unknown"
            seen.add(item.id)
        if not info.has_next_page:
            if len(seen) != total or info.total_pages > page:
                return "unknown"
            if expected_id and seen == {expected_id}:
                return "owned_match"
            return "empty" if not seen else "unverified_matches"
    return "unknown"


async def trial(candidate, key, repository, record):
    metadata = {"correlation_id": record["correlation_id"]}
    image = repository + "@" + candidate["workload_digest"]
    manager = await SandboxManager.create(
        connection_config=configuration(candidate, key)
    )
    box = None
    owned = False
    started = time.monotonic()
    marks = record["elapsed_ms"]

    def mark(stage):
        marks[stage] = round((time.monotonic() - started) * 1000)

    try:
        record["cleanup"] = "unknown"
        record["stage"] = "create"
        try:
            box = await Sandbox.create(
                image=image,
                metadata=metadata,
                secure_access=False,
                resource={"cpu": candidate["cpu"], "memory": candidate["memory"]},
                timeout=timedelta(seconds=candidate["ttl_seconds"]),
                network_policy=NetworkPolicy(**candidate["policy"]),
                connection_config=configuration(candidate, key),
            )
        except Exception:
            record["create"] = "unknown"
            record["lookup"] = await lookup(manager, metadata, None)
            raise
        mark("create")
        record["stage"] = "identity"
        info = await manager.get_sandbox_info(box.id)
        owned = (
            info.id == box.id
            and (info.metadata or {}).get("correlation_id")
            == metadata["correlation_id"]
        )
        if (
            not owned
            or not info.image
            or info.image.image != image
            or not info.expires_at
        ):
            raise ValueError("identity")
        if (
            not timedelta(0)
            < info.expires_at - info.created_at
            <= timedelta(seconds=candidate["ttl_seconds"])
        ):
            raise ValueError("expiry")
        record["stage"] = "lookup"
        record["lookup"] = await lookup(manager, metadata, box.id)
        if record["lookup"] != "owned_match":
            raise ValueError("lookup")
        record["stage"] = "write"
        for path in ("input.json", "scripts/main.py"):
            await box.files.write_file(
                "/workspace/" + path, (ROOT / "fixture" / path).read_bytes(), mode=444
            )
        mark("write")
        record["stage"] = "run"
        result = await box.commands.run(
            ["python3", "-I", "scripts/main.py"],
            opts=RunCommandOpts(
                working_directory="/workspace",
                timeout=timedelta(seconds=candidate["command_seconds"]),
            ),
        )
        mark("run")
        stdout = "".join(line.text for line in result.logs.stdout)
        if (
            result.error
            or result.exit_code != 0
            or result.logs.stderr
            or len(stdout.encode()) > candidate["stream_bytes"]
            or json.loads(stdout) != {"total_cents": 2500}
        ):
            raise ValueError("fixture")
        record["calculation"] = "matched"
        record["stage"] = "cleanup"
    finally:
        try:
            if box is not None and owned:
                await box.destroy()
                mark("destroy")
                try:
                    await manager.get_sandbox_info(box.id)
                except SandboxApiException as exc:
                    if exc.status_code != 404:
                        raise
                    mark("inspect")
                    record["cleanup"] = "sdk_404_pending_observer"
            elif box is not None:
                await box.close()
        finally:
            await manager.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--run-on-dedicated-linux", action="store_true")
    parser.add_argument("--repository")
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        candidate = json.loads(args.manifest.read_text())
    except (OSError, ValueError):
        print('{"status":"invalid_manifest"}')
        return 2
    key = os.getenv("OPEN_SANDBOX_API_KEY", "").strip()
    issues = missing(candidate, credential_present=bool(key))
    if version("opensandbox") != CANDIDATE["sdk"]:
        issues.append("installed_sdk")
    if platform.system() != "Linux" or "linuxkit" in platform.release().lower():
        issues.append("dedicated_linux")
    if issues:
        print(json.dumps({"status": "pending_env", "missing": issues}))
        return 2
    record = {
        "candidate_sha256": fingerprint(candidate),
        "status": "preflight_only",
        "phase_0": "pending_env",
        "elapsed_ms": {},
        "p95": "not_measured",
        "cleanup": "not_started",
    }
    if not args.run_on_dedicated_linux:
        print(json.dumps(record))
        return 0
    if not args.record or not re.fullmatch(
        r"[a-z0-9.-]+(?::[0-9]+)?(?:/[a-z0-9._-]+)+", args.repository or ""
    ):
        parser.error("provide --record and an untagged private --repository")
    record["repository_sha256"] = fingerprint(args.repository)
    record["correlation_id"] = uuid4().hex
    record["status"] = "intent"
    record["started_unix_ms"] = time.time_ns() // 1_000_000
    # Never overwrite an existing intent. It is the operator's recovery key on client death.
    try:
        fd = os.open(args.record, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError:
        print('{"status":"cannot_reserve_record"}')
        return 2
    with os.fdopen(fd, "w") as output:
        print(json.dumps(record), file=output, flush=True)
        os.fsync(output.fileno())
        try:
            asyncio.run(
                asyncio.wait_for(
                    trial(candidate, key, args.repository, record), timeout=105
                )
            )
            record["status"] = (
                "pending_observer"
                if record["cleanup"] == "sdk_404_pending_observer"
                else "hold"
            )
        except (Exception, KeyboardInterrupt):  # noqa: BLE001 - redact SDK exceptions at the CLI boundary
            record["status"] = "hold"
        record["finished_unix_ms"] = time.time_ns() // 1_000_000
        print(json.dumps(record), file=output, flush=True)
        os.fsync(output.fileno())
    print(json.dumps({"status": record["status"], "phase_0": "pending_env"}))
    return 3


if __name__ == "__main__":
    sys.exit(main())
