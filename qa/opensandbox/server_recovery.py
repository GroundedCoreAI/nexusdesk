"""Verify relay TLS, owner loss and drain with synthetic data on an isolated ledger."""

import argparse
import asyncio
import json
import logging
import multiprocessing
import signal
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from opensandbox import Sandbox
from opensandbox.models.execd import ExecutionHandlers
from sqlalchemy import text

from agent_platform.applications.platform_runtime.sandbox_deployment import (
    configured_client,
    destinations,
    verify_listeners,
)
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_lifecycle import (
    CodexWorker,
    Limits,
    matches,
    unique_handle,
)
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import (
    Attempt,
    Claim,
    Progress,
)
from agent_platform.core_platform.platform_services.persistence.database import create_engine
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

DATABASE = "postgresql+asyncpg://postgres@/sandbox_rehearsal?host=/qa-socket"
TLS_PROBE = """
import sys,urllib.request,urllib.error
origin = "https://" + sys.argv[1]
class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("redirect")
http = urllib.request.build_opener(urllib.request.ProxyHandler({}), RejectRedirect())
with http.open(origin + "/ready", timeout=8) as result:
    print(result.status, result.headers["X-Sandbox-Deployment"])
try:
    http.open(origin + sys.argv[2], data=b"{}", timeout=8)
except urllib.error.HTTPError as error:
    print(error.code)
"""


def require(value, reason):
    if not value:
        raise ValueError(reason)


def check_target(settings):
    require(settings.database_url.get_secret_value() == DATABASE, "isolated socket required")
    require(not settings.opensandbox_codex_enabled, "dispatch must be off")
    client = configured_client(settings)
    require(client and client.deployment == settings.opensandbox_codex_qualification, "pins")
    return client


async def probe(box, client, target):
    require(await box.get_egress_policy() == client.network, "egress")
    inventory = await box.commands.run(
        [
            "python3",
            "-I",
            "-c",
            (
                "import json,shutil;print(json.dumps({k:bool(shutil.which(k)) "
                "for k in ('chromium','chromium-browser','tesseract','ffmpeg','ffprobe','pip','uv')}))"
            ),
        ]
    )
    require(not inventory.error and inventory.exit_code == 0, "inventory")
    tools = json.loads("".join(line.text for line in inventory.logs.stdout))
    print(json.dumps({"executable_presence_only": tools}), flush=True)
    for ip, path in [(target.model, "/v1/responses"), (target.mcp, "/mcp")]:
        result = await box.commands.run(["python3", "-I", "-c", TLS_PROBE, str(ip), path])
        words = "".join(line.text for line in result.logs.stdout).split()
        require(not result.error and words == ["204", client.deployment, "403"], "relay")


async def stale_owner(runs, claim):
    try:
        await runs.finish(claim, "succeeded")
    except DomainError as exc:
        require(exc.code == "codex_lease_lost", "unexpected fencing result")
    else:
        raise ValueError("stale owner published")


async def reserve(settings, owner, mode, pipe=None):
    client = owner.client
    runs = owner.runs
    async with runs.engine.connect() as conn:
        require(await conn.scalar(text("SELECT current_database()")) == "sandbox_rehearsal", "db")
        require(await conn.scalar(text("SELECT count(*) FROM codex_sandbox_runs")) == 0, "fresh db")
    await verify_listeners(settings, client)
    request = Attempt(
        tenant_id="qa",
        business_id="fixture",
        workspace_id="fixture",
        actor="fixture",
        run_id=uuid4(),
        execution_id=uuid4(),
        attempt=1,
        fingerprint=uuid4().hex * 2,
        deployment=client.deployment,
        image=client.image,
        policy=client.policy,
        deadline=datetime.now(UTC) + timedelta(seconds=120),
    )
    await runs.submit(request)
    row = await runs.dequeue(client.image, client.policy, request)
    claim = Claim.from_row(row)
    print(
        json.dumps(
            {
                "mode": mode,
                "correlation": claim.correlation_id.hex,
            }
        ),
        flush=True,
    )
    # Fixed diagnostic only. No tenant bytes, grant, arbitrary commands or CLI route.
    box = await Sandbox.create(
        image=client.image,
        metadata=client.metadata(claim.correlation_id),
        timeout=Limits().lifetime,
        network_policy=client.network,
        resource={"cpu": "2", "memory": "2Gi", "disk": "2048Mi"},
        connection_config=client.config(),
    )
    try:
        handle = box.id
        require(await unique_handle(client, claim.correlation_id) == handle, "ownership")
        info = await client.inspect(handle)
        require(info and info.healthy and matches(row, info, handle), "identity")
        await runs.bind(claim, handle)
        if mode != "transport":
            await runs.command(claim)
        await probe(box, client, destinations(settings))
        if pipe is not None:
            # Cut a live SDK stream only after the guest has emitted a marker.
            # No actor grant or model request is involved.
            async def started(event):
                if event.text.strip() == "stream-ready":
                    await runs.heartbeat(claim)
                    pipe.send((request, claim, handle))
                    await asyncio.Event().wait()

            await box.commands.run(
                [
                    "python3",
                    "-I",
                    "-c",
                    "import time;print('stream-ready',flush=True);time.sleep(60)",
                ],
                handlers=ExecutionHandlers(on_stdout=started, skip_accumulation=True),
            )
            raise ValueError("stream ended before crash")
    finally:
        await box.close()
    await runs.heartbeat(claim)
    return request, claim, handle


def require_crash(exitcode: int | None) -> None:
    require(exitcode == -signal.SIGKILL, "owner crash not confirmed")


async def hold_claim(pipe):
    settings = Settings()
    client = check_target(settings)
    worker = CodexWorker(create_engine(settings), settings, client, admissions=False)
    await reserve(settings, worker, "crash", pipe)


def owner_process(pipe):
    logging.disable(logging.CRITICAL)
    asyncio.run(hold_claim(pipe))


def crash_fixture_owner():
    # Spawn a private fixture process. No externally supplied PID or worker name.
    ctx = multiprocessing.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    child = ctx.Process(target=owner_process, args=(writer,))
    child.start()
    writer.close()
    try:
        require(reader.poll(75), "owner startup timeout")
        receipt = reader.recv()
    finally:
        reader.close()
        if child.is_alive():
            child.kill()
        child.join(10)
    require_crash(child.exitcode)
    return receipt


async def reclaim():
    settings = Settings()
    client = check_target(settings)
    worker = CodexWorker(create_engine(settings), settings, client, admissions=False)
    try:
        await worker.reconcile()
    finally:
        await worker.runs.engine.dispose()


def recovery_process():
    logging.disable(logging.CRITICAL)
    asyncio.run(reclaim())


def competing_recovery():
    ctx = multiprocessing.get_context("spawn")
    children = []
    try:
        for _ in range(2):
            child = ctx.Process(target=recovery_process)
            child.start()
            children.append(child)
        for child in children:
            child.join(75)
            require(child.exitcode == 0, "recovery worker failed or timed out")
    finally:
        for child in children:
            if child.is_alive():
                child.kill()
            child.join(10)


async def cut_transport(settings, runs, client, claim, handle):
    # Only this fixed command may run in the isolated, dispatch-disabled fixture.
    owner = CodexWorker(runs.engine, settings, client, admissions=True)
    cuts = []

    async def command(instance, bound, deadline, limit):
        require(instance == handle and bound == claim, "wrong command")
        async with client.connect(handle) as box:

            async def init(event):
                client.commands[handle] = event.id

            async def marker(event):
                if event.text.strip() == "stream-ready":
                    require(handle in client.commands, "missing command binding")
                    await box.close()
                    cuts.append("closed")

            result = await box.commands.run(
                [
                    "python3",
                    "-I",
                    "-c",
                    "import time;print('stream-ready',flush=True);time.sleep(20);print('finished')",
                ],
                handlers=ExecutionHandlers(on_init=init, on_stdout=marker, skip_accumulation=True),
            )
            if result.error or result.exit_code != 0:
                raise OSError("transport failed")
            return []

    try:
        result = await owner.execute(claim, command)
        require(cuts == ["closed"] and result is None, "stream loss not observed")
    finally:
        client.commands.pop(handle, None)


async def exercise(settings, workers, mode):
    client = workers[0].client
    runs = workers[0].runs
    if mode == "crash":
        request, claim, handle = await asyncio.to_thread(crash_fixture_owner)
    else:
        request, claim, handle = await reserve(settings, workers[0], mode)
        await runs.engine.dispose()
    if mode == "transport":
        await cut_transport(settings, runs, client, claim, handle)
        expected = "uncertain"
    elif mode in ("loss", "crash"):
        await asyncio.sleep(runs.lease.total_seconds() + 1)
        if mode == "crash":
            await asyncio.to_thread(competing_recovery)
        else:
            await asyncio.gather(*(worker.reconcile() for worker in workers[1:]))
        expected = "uncertain"
    else:
        queued = request.model_copy(update={"execution_id": uuid4()})
        await runs.submit(queued)
        await asyncio.gather(*(worker.drain() for worker in workers[1:]))
        require(await runs.progress(queued) == Progress("cancelled", "verified"), "queue")
        expected = "cancelled"
    await stale_owner(runs, claim)
    require(await runs.progress(request) == Progress(expected, "verified"), "terminal")
    require(await runs.outstanding() == 0 and await client.inspect(handle) is None, "cleanup")
    require(await unique_handle(client, claim.correlation_id) is None, "residual instance")
    async with runs.engine.connect() as conn:
        outcomes = list(await conn.scalars(text("SELECT outcome FROM codex_sandbox_terminals")))
    require(outcomes == [expected] * (2 if mode == "drain" else 1), "receipts")
    print(
        json.dumps(
            {
                "mode": mode,
                "spawned_reconcilers": 2 if mode == "crash" else 0,
                "live_sdk_stream_cut": mode in ("crash", "transport"),
                "owner_survived_stream_cut": mode == "transport",
                "instance": handle,
                "outcomes": outcomes,
                "outstanding": 0,
                "cleanup": "404_and_empty",
                "tls": [204, 403],
                "stale_owner": "fenced",
                "qualification": "server_synthetic_only",
            }
        ),
        flush=True,
    )


async def main(mode):
    settings = Settings()
    workers = [
        CodexWorker(create_engine(settings), settings, check_target(settings), admissions=False)
        for _ in range(5)
    ]
    try:
        await exercise(settings, workers, mode)
    finally:
        for worker in workers:
            await worker.runs.engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["loss", "crash", "drain", "transport"])
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(main(parser.parse_args().mode))
    except Exception as exc:  # noqa: BLE001 - redact remote diagnostics
        raise SystemExit(f"hold: {type(exc).__name__}, reconcile recorded correlation") from None
