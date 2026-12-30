"""Single-use remote protocol smoke test on an approved disposable Linux deployment."""

import argparse
import asyncio
import json
import logging
import os
import platform
import re
import time
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

from opensandbox import Sandbox, SandboxManager
from opensandbox.exceptions.sandbox import SandboxApiException
from opensandbox.models.execd import ExecutionHandlers, RunCommandOpts
from opensandbox.models.sandboxes import NetworkPolicy
from qualification import _endpoint, configuration, lookup

TTL = timedelta(seconds=180)
PROJECT = "/workspace/project"
TRIAL = f"{PROJECT}/trial.py"


def validate(info, image):
    if not info.image or info.image.image != image:
        raise ValueError("image")
    if (
        not info.expires_at
        or not timedelta(0) < info.expires_at - info.created_at <= TTL
    ):
        raise ValueError("expiry")


async def probe(endpoint, key, image, record, *, input_bytes=0, delayed=False):
    candidate = {"endpoint": endpoint}
    manager = await SandboxManager.create(
        connection_config=configuration(candidate, key)
    )
    meta = {"correlation_id": record["correlation_id"]}
    box = None
    owned = False
    start = time.monotonic()

    def mark(stage):
        record["stage"] = stage
        record["elapsed_ms"][stage] = round((time.monotonic() - start) * 1000)

    try:
        mark("create")
        record["cleanup"] = "unknown"
        box = await Sandbox.create(
            image=image,
            metadata=meta,
            timeout=TTL,
            network_policy=NetworkPolicy(defaultAction="deny", egress=[]),
            resource={"cpu": "2", "memory": "2Gi"},
            connection_config=configuration(candidate, key),
        )
        mark("inspect")
        info = await manager.get_sandbox_info(box.id)
        if (
            info.id != box.id
            or (info.metadata or {}).get("correlation_id") != meta["correlation_id"]
        ):
            raise ValueError("ownership")
        owned = True
        validate(info, image)
        if await lookup(manager, meta, box.id) != "owned_match":
            raise ValueError("ambiguous")
        mark("stage")
        await box.files.write_file(
            TRIAL,
            Path(__file__).with_name("codex_fixture.py").read_bytes(),
            mode=444,
        )
        if input_bytes:
            await box.files.write_file(
                f"{PROJECT}/sample.dat", b"x" * input_bytes, mode=444
            )
        mark("execute")

        async def stdout(line):
            if "ready" not in record["elapsed_ms"] and '"initialized"' in line.text:
                mark("ready")

        result = await box.commands.run(
            ["python3", "-I", TRIAL],
            opts=RunCommandOpts(
                working_directory=PROJECT,
                timeout=timedelta(seconds=55),
                envs={"FIXTURE_DELAY": "1" if delayed else "0"},
            ),
            handlers=ExecutionHandlers(on_stdout=stdout),
        )
        raw = "".join(line.text for line in result.logs.stdout)
        if (
            result.error
            or result.exit_code != 0
            or result.logs.stderr
            or len(raw) > 2048
        ):
            raise ValueError("command")
        init, turn = map(json.loads, raw.splitlines())
        if init.get("stdio") != "initialized" or turn.get("cli") != "synthetic_turn":
            raise ValueError("output")
        record["first_response_ms"] = turn["first_response_ms"]
        record.update(cli="synthetic_turn", stdio="initialized")
        mark("completed")
    finally:
        try:
            if owned:
                await box.destroy()
                try:
                    await manager.get_sandbox_info(box.id)
                except SandboxApiException as exc:
                    if exc.status_code != 404:
                        raise
                    record["cleanup"] = "sdk_404_pending_observer"
                else:
                    raise ValueError("cleanup unknown")
            elif box:
                await box.close()
        finally:
            await manager.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-on-dedicated-linux", action="store_true", required=True)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    endpoint = os.getenv("AGENT_OPENSANDBOX_ENDPOINT", "")
    key = os.getenv("AGENT_OPENSANDBOX_API_KEY", "")
    image = os.getenv("AGENT_OPENSANDBOX_CODEX_IMAGE", "")
    if (
        platform.system() != "Linux"
        or version("opensandbox") != "1.3.1"
        or not _endpoint(endpoint)
        or len(key.strip()) < 32
        or not re.fullmatch(
            r"[a-z0-9.-]+(?::[0-9]+)?(?:/[a-z0-9._-]+)+@sha256:[a-f0-9]{64}", image
        )
    ):
        parser.error(
            "dedicated Linux, pinned SDK and image, HTTPS endpoint and key required"
        )
    record = {
        "correlation_id": uuid4().hex,
        "digest": image.split("@")[1],
        "elapsed_ms": {},
        "remote_duplex": "untested",
        "qualification": "pending",
        "cleanup": "not_started",
    }
    # Persist intent before the first SDK request. A lost response is never retried.
    with args.record.open("x") as f:
        f.write(json.dumps(record) + "\n")
        f.flush()
        os.fsync(f.fileno())
        try:
            asyncio.run(probe(endpoint, key, image, record))
        except Exception:  # noqa: BLE001 - never expose SDK response bodies or headers
            record["outcome"] = "hold"
            return 3
        finally:
            f.write(json.dumps(record) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
