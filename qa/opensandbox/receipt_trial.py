"""Single-use synthetic recovery test. Drop actual HTTP receipts after server commitment."""

import argparse
import asyncio
import json
import logging
import os
import time
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import httpx
from codex_trial import PROJECT, TTL, validate
from desktop_trial import settings
from opensandbox import Sandbox, SandboxManager
from opensandbox.exceptions.sandbox import SandboxApiException, SandboxException
from opensandbox.models.execd import RunCommandOpts
from opensandbox.models.sandboxes import NetworkPolicy, SandboxFilter
from qualification import configuration, lookup


class DropReceipt:
    def __init__(self, method, path):
        self.method = method
        self.path = path
        self.requests = 0
        self.status = None

    async def __call__(self, response):
        req = response.request
        if req.method == self.method and req.url.path == self.path:
            self.requests += 1
            if response.is_success and self.status is None:
                self.status = response.status_code
                await response.aclose()
                raise httpx.ReadTimeout("synthetic lost receipt", request=req)


async def lost(operation, hook):
    try:
        await operation
    except (SandboxException, httpx.ReadTimeout):
        if hook.status and hook.requests == 1:
            return
        raise
    raise ValueError("receipt was not dropped")


async def interrupt(box):
    opts = RunCommandOpts(
        background=True, working_directory=PROJECT, timeout=timedelta(seconds=30)
    )
    job = await box.commands.run(["sleep", "25"], opts=opts)
    if not job.id or not (await box.commands.get_command_status(job.id)).running:
        raise ValueError("not running")
    start = time.monotonic()
    await box.commands.interrupt(job.id)
    async with asyncio.timeout(5):
        while (status := await box.commands.get_command_status(job.id)).running:
            await asyncio.sleep(0.05)
    if status.exit_code in (0, None):
        raise ValueError("missing cancellation")
    receipt = await box.commands.run(["true"])
    if receipt.error or receipt.exit_code != 0:
        raise ValueError("sandbox did not survive cancellation")
    return round((time.monotonic() - start) * 1000)


async def exercise(endpoint, key, image, record):
    def config(hook=None):
        c = configuration({"endpoint": endpoint}, key)
        if hook:
            c.event_hooks["response"] = [hook]
        return c

    meta = {"correlation_id": record["correlation_id"]}
    create = DropReceipt("POST", "/v1/sandboxes")
    await lost(
        Sandbox.create(
            image=image,
            metadata=meta,
            timeout=TTL,
            network_policy=NetworkPolicy(defaultAction="deny", egress=[]),
            resource={"cpu": "2", "memory": "2Gi"},
            connection_config=config(create),
        ),
        create,
    )
    record["post_dropped"] = create.status
    manager = await SandboxManager.create(connection_config=config())
    try:
        result = await manager.list_sandbox_infos(
            SandboxFilter(metadata=meta, page=1, page_size=10)
        )
        if len(result.sandbox_infos) != 1:
            raise ValueError("ambiguous create")
        handle = result.sandbox_infos[0].id
        if await lookup(manager, meta, handle) != "owned_match":
            raise ValueError("unverified owner")
        info = await manager.get_sandbox_info(handle)
        if (
            info.id != handle
            or (info.metadata or {}).get("correlation_id") != meta["correlation_id"]
        ):
            raise ValueError("foreign instance")
        validate(info, image)
        record["instance"] = handle
        # Never launch business work on a recovered instance.
        delete = DropReceipt("DELETE", f"/v1/sandboxes/{handle}")
        cleaner = await SandboxManager.create(connection_config=config(delete))
        try:
            await lost(cleaner.kill_sandbox(handle), delete)
            record["delete_dropped"] = delete.status
        finally:
            await cleaner.close()
        try:
            await manager.get_sandbox_info(handle)
        except SandboxApiException as exc:
            if exc.status_code != 404:
                raise
        else:
            raise ValueError("still present")
        if await lookup(manager, meta, handle) != "empty":
            raise ValueError("stale inventory")
        record["cleanup"] = "404_and_empty"
    finally:
        await manager.close()


async def run(out):
    endpoint, key, image = settings()
    record = {
        "correlation_id": uuid4().hex,
        "sentinel_id": uuid4().hex,
        "image": image,
        "qualification": "desktop_only",
    }
    print(json.dumps(record), file=out, flush=True)
    os.fsync(out.fileno())
    meta = {"correlation_id": record["sentinel_id"]}

    def config():
        return configuration({"endpoint": endpoint}, key)

    manager = await SandboxManager.create(connection_config=config())
    try:
        box = await Sandbox.create(
            image=image,
            metadata=meta,
            timeout=TTL,
            network_policy=NetworkPolicy(defaultAction="deny", egress=[]),
            resource={"cpu": "2", "memory": "2Gi"},
            connection_config=config(),
        )
        if await lookup(manager, meta, box.id) != "owned_match":
            await box.close()
            raise ValueError("unknown sentinel")
        try:
            validate(await manager.get_sandbox_info(box.id), image)
            record["interrupt_ms"] = await interrupt(box)
            await exercise(endpoint, key, image, record)
            if (
                await lookup(manager, meta, box.id) != "owned_match"
                or not await box.is_healthy()
            ):
                raise ValueError("sentinel not healthy")
            record["sentinel"] = "survived"
        finally:
            await box.destroy()
        if await lookup(manager, meta, box.id) != "empty":
            raise ValueError("sentinel cleanup")
        record["outcome"] = "local_pass"
    finally:
        print(json.dumps(record), file=out, flush=True)
        await manager.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    with args.record.open("x") as out:
        try:
            asyncio.run(run(out))
        except Exception as exc:  # noqa: BLE001 - redact all transport failures
            raise SystemExit(
                f"hold: {type(exc).__name__}, reconcile recorded IDs"
            ) from None
