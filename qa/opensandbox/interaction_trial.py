"""Desktop synthetic App Server controls and cross-instance file handoff."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import openpyxl
from codex_trial import PROJECT, TTL, validate
from desktop_trial import settings
from opensandbox import Sandbox, SandboxManager
from opensandbox.exceptions.sandbox import SandboxApiException
from opensandbox.models.execd import ExecutionHandlers, RunCommandOpts
from opensandbox.models.sandboxes import NetworkPolicy
from qualification import configuration, lookup

SCRIPT = PROJECT + "/duplex_fixture.py"
COMMAND = ["python3", "-I", SCRIPT]
OPTS = RunCommandOpts(working_directory=PROJECT, timeout=timedelta(seconds=15))


@asynccontextmanager
async def instance(out, scenario):
    endpoint, key, image = settings()

    def config():
        return configuration({"endpoint": endpoint}, key)

    meta = {"correlation_id": uuid4().hex}
    record = {
        **meta,
        "image": image,
        "scenario": scenario,
        "qualification": "desktop_only",
    }
    print(json.dumps(record), file=out, flush=True)
    os.fsync(out.fileno())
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
            raise ValueError("ownership")
        try:
            validate(await manager.get_sandbox_info(box.id), image)
            record["id"] = box.id
            yield box, record
        finally:
            await box.destroy()
            try:
                await manager.get_sandbox_info(box.id)
            except SandboxApiException as exc:
                if exc.status_code != 404:
                    raise
            else:
                raise ValueError("still present")
            record["cleanup"] = "404"
    finally:
        print(json.dumps(record), file=out, flush=True)
        await manager.close()


async def duplex(box, decision):
    await box.files.write_file(
        SCRIPT, Path(__file__).with_name("duplex_fixture.py").read_bytes(), mode=444
    )
    pending = False

    async def respond(line):
        nonlocal pending
        msg = json.loads(line.text)
        if "pending" not in msg:
            return
        binding = msg["pending"]
        if pending or len(binding) != 4 or binding[-1] != "call_1":
            raise ValueError("invalid request")
        pending = True
        frame = (
            "disconnect"
            if decision == "disconnect"
            else json.dumps({"binding": binding, "decision": decision})
        )
        ack = await box.commands.run([*COMMAND, frame], opts=OPTS)
        if ack.exit_code != 0 or ack.error:
            raise ValueError("lost control")

    res = await box.commands.run(
        COMMAND, opts=OPTS, handlers=ExecutionHandlers(on_stdout=respond)
    )
    if res.exit_code != 0 or res.error or not pending:
        raise ValueError("incomplete exchange")
    result = json.loads(res.logs.stdout[-1].text)
    if result["action"] != decision or (decision != "accept" and result["marker"]):
        raise ValueError("unexpected effect")
    if decision == "interrupt" and result["state"] != "interrupted":
        raise ValueError("missing interrupt")
    if decision == "disconnect" and result["state"] != "channel_closed":
        raise ValueError("still connected")
    if decision in ("decline", "accept") and not result["resolved"]:
        raise ValueError("unresolved approval")
    return result


async def handoff(out):
    source = b"total = 25\n"
    async with instance(out, "create") as (box, record):
        await box.files.write_file(PROJECT + "/example.py", source, mode=600)
        res = await box.commands.run(
            [
                "python3",
                "-c",
                "from example import total; import openpyxl; w=openpyxl.Workbook(); w.active['A1']=total; w.save('/workspace/output/report.xlsx')",
            ],
            opts=OPTS,
        )
        if res.exit_code != 0 or res.error:
            raise ValueError("create")
        workbook = await box.files.read_bytes("/workspace/output/report.xlsx")
        restored = await box.files.read_bytes(PROJECT + "/example.py")
        if restored != source or not 0 < len(workbook) < 65536:
            raise ValueError("invalid export")
        digest = hashlib.sha256(workbook).hexdigest()
        record["sha256"] = digest
        first = box.id
    async with instance(out, "revise") as (box, record):
        if first == box.id:
            raise ValueError("reused sandbox")
        await box.files.write_file(PROJECT + "/example.py", restored, mode=600)
        await box.files.write_file(PROJECT + "/v1.xlsx", workbook, mode=600)
        res = await box.commands.run(
            [
                "python3",
                "-c",
                """from example import total
import hashlib,sys,openpyxl
if hashlib.sha256(open('v1.xlsx','rb').read()).hexdigest()!=sys.argv[1]: raise ValueError
w=openpyxl.load_workbook('v1.xlsx')
if w.active['A1'].value!=total: raise ValueError
w.active['B1']=total+1
w.save('/workspace/output/v2.xlsx')
""",
                digest,
            ],
            opts=OPTS,
        )
        if res.exit_code != 0 or res.error:
            raise ValueError("restore")

        revised = await box.files.read_bytes("/workspace/output/v2.xlsx")
        sheet = openpyxl.load_workbook(BytesIO(revised)).active
        if (sheet["A1"].value, sheet["B1"].value) != (25, 26):
            raise ValueError("wrong output")
        record.update(parent=digest, sha256=hashlib.sha256(revised).hexdigest())


async def run(out):
    await handoff(out)
    for decision in ("decline", "interrupt", "disconnect", "accept"):
        async with instance(out, decision) as (box, record):
            record["result"] = await duplex(box, decision)
            if decision in ("accept", "decline"):
                expected = "completed" if decision == "accept" else "declined"
                if record["result"]["command"] != expected or record["result"][
                    "marker"
                ] != (decision == "accept"):
                    raise ValueError("approval effect mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    with args.record.open("x") as out:
        try:
            asyncio.run(run(out))
        except Exception as exc:  # noqa: BLE001 - never expose SDK headers or frames
            raise SystemExit(
                f"hold: {type(exc).__name__}, inspect private record"
            ) from None
