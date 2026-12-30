"""Local synthetic checks only. Never issue deployment qualification or enable routing."""

import argparse
import asyncio
import json
import logging
import math
import os
import re
import subprocess
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

from codex_trial import probe

PROFILES = {
    "small": (1024, False),
    "large": (2 * 1024**2, False),
    "delay": (1024, True),
}


def settings():
    endpoint = os.environ["AGENT_OPENSANDBOX_ENDPOINT"]
    key = os.environ["AGENT_OPENSANDBOX_API_KEY"]
    image = os.environ["NEXUSDESK_LOCAL_IMAGE_ID"]
    if (
        version("opensandbox") != "1.3.1"
        or not re.fullmatch(r"https://127\.0\.0\.1:[0-9]{1,5}", endpoint)
        or len(key.strip()) < 32
        or not re.fullmatch(r"sha256:[a-f0-9]{64}", image)
    ):
        raise ValueError(
            "local endpoint, SDK 1.3.1, key and immutable image ID required"
        )
    actual = subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image], text=True
    ).strip()
    if actual != image:
        raise ValueError("local image mismatch")
    return endpoint, key, image


def summarize(samples):
    if len(samples) < 20:
        raise ValueError("at least 20 samples per profile required")
    return {
        name: [
            sorted(s[name] for s in samples)[math.ceil(q * len(samples)) - 1]
            for q in (0.5, 0.95)
        ]
        for name in samples[0]
    }


async def benchmark(out, count):
    endpoint, key, image = settings()
    groups = {k: [] for k in PROFILES}
    for _ in range(count):
        for profile, (size, delay) in PROFILES.items():
            record = {
                "correlation_id": uuid4().hex,
                "image_id": image,
                "profile": profile,
                "input_bytes": size,
                "elapsed_ms": {},
                "qualification": "desktop_only",
            }
            print(json.dumps(record), file=out, flush=True)
            os.fsync(out.fileno())
            try:
                await probe(
                    endpoint, key, image, record, input_bytes=size, delayed=delay
                )
                t = record["elapsed_ms"]
                groups[profile].append(
                    {
                        "allocate": t["inspect"],
                        "stage": t["execute"] - t["stage"],
                        "ready": t["ready"],
                        "synthetic_first_response": record["first_response_ms"],
                        "total": t["completed"],
                    }
                )
            finally:
                print(json.dumps(record), file=out, flush=True)
    if count >= 20:
        print(json.dumps({k: summarize(v) for k, v in groups.items()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--samples", type=int, choices=range(1, 31), default=1)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    with args.record.open("x") as out:
        try:
            asyncio.run(benchmark(out, args.samples))
        except Exception as exc:  # noqa: BLE001 - redact all transport failures
            raise SystemExit(
                f"hold: {type(exc).__name__}, inspect last intent"
            ) from None
