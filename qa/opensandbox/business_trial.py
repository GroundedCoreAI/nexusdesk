"""Opt-in authenticated QA workflow. Creates persistent test data and uses real inference."""

import hashlib
import io
import json
import os
import time
from uuid import UUID, uuid4

import httpx
from openpyxl import load_workbook


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def wait_for(h, path, states, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        row = h.get(path).raise_for_status().json()
        if row["status"] in states:
            return row
        if row["status"] in ("failed", "cancelled", "expired"):
            raise RuntimeError(f"{path}: {row['status']} {row.get('error_code')}")
        time.sleep(1)
    raise TimeoutError(path)


def verify(h, file, version):
    meta = file["artifact"]
    require(file["name"] == "report.xlsx" and file["status"] == "ready", "delivery")
    require(meta["version"] == version and meta["id"] == file["id"], "version")
    raw = h.get("attachments/" + file["id"] + "/download").raise_for_status().content
    require(hashlib.sha256(raw).hexdigest() == meta["sha256"], "checksum")
    sheet = load_workbook(io.BytesIO(raw)).active
    require(list(sheet.values)[:3] == [("Item", "Amount"), ("Alpha", 10), ("Beta", 15)], "data")
    require(sheet["B4"].value == "=SUM(B2:B3)", "formula")
    require(load_workbook(io.BytesIO(raw), data_only=True).active["B4"].value == 25, "total")
    require(len(sheet._charts) == version - 1, "chart count")
    return meta["sha256"]


def run(h, agent):
    csv = (
        h.post(
            "attachments",
            params={"name": "sales-qa.csv"},
            content=b"Item,Amount\nAlpha,10\nBeta,15\n",
        )
        .raise_for_status()
        .json()["id"]
    )
    wait_for(h, "attachments/" + csv, {"ready"}, 60)
    cid = (
        h.post(
            "conversations",
            json={
                "external_id": "qa-" + uuid4().hex,
                "agent_id": str(UUID(agent)),
                "source": "business",
                "channel": "workspace",
            },
        )
        .raise_for_status()
        .json()["id"]
    )
    path = "conversations/" + cid
    source = csv
    results = []
    for version, prompt in enumerate(
        (
            "Call list_attachments and read_attachment_table, then export_workbook with column=2 and chart=false to deliver report.xlsx. No shell.",
            "Call list_attachments, then export_workbook with chart=true on the selected report.xlsx. Keep the formula. No shell.",
        ),
        1,
    ):
        rid = (
            h.post(path + "/messages", json={"content": prompt, "attachment_ids": [source]})
            .raise_for_status()
            .json()["run"]["id"]
        )
        print(json.dumps({"conversation": cid, "run": rid, "version": version}), flush=True)
        wait_for(h, "runs/" + rid, {"completed"}, 210)
        items = h.get(path + "/history").raise_for_status().json()["items"]
        files = [
            f
            for item in items
            if item.get("run_id") == rid and item["role"] == "assistant"
            for f in item.get("attachments", [])
        ]
        require(len(files) == 1, "missing or ambiguous delivery")
        file = files[0]
        digest = verify(h, file, version)
        require(file["id"] != source, "input overwritten")
        results.append((file, digest))
        source = file["id"]
    require(verify(h, results[0][0], 1) == results[0][1], "V1 changed")
    print(json.dumps({"verified": [f["id"] for f, _ in results], "total": 25, "charts": [0, 1]}))


if __name__ == "__main__":
    base = httpx.URL(os.environ["QA_API_URL"])
    require(base.scheme == "https" and not base.userinfo, "HTTPS endpoint required")
    with httpx.Client(
        base_url=base, headers={"X-Workspace-ID": "sandbox-test"}, timeout=20
    ) as client:
        auth = (
            client.post(
                "auth/local/login",
                json={"username": "sandbox_runner", "password": os.environ["QA_RUNNER_PASSWORD"]},
            )
            .raise_for_status()
            .json()
        )
        client.headers["Authorization"] = "Bearer " + auth["access_token"]
        try:
            run(client, os.environ["QA_CODEX_AGENT"])
        finally:
            client.post("auth/local/logout").raise_for_status()
