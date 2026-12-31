"""Execute fixed image checks with bounded resources, independent of the application."""

import argparse
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("image")
args = parser.parse_args()
image = subprocess.check_output(
    ["docker", "image", "inspect", "--format", "{{.Id}}", args.image], text=True
).strip()
print(image, flush=True)
command = [
    "docker",
    "run",
    "--rm",
    "--init",
    "--pull=never",
    "--network=none",
    "--memory=3g",
    "--cpus=2",
    "--pids-limit=512",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--shm-size=256m",
    "--mount",
    f"type=bind,source={root / 'skills'},target=/qa/skills,readonly",
    "--mount",
    f"type=bind,source={root / 'tests'},target=/qa/tests,readonly",
    image,
    "timeout",
    "--kill-after=10",
    "180",
    "python",
    "-I",
    "-m",
    "pytest",
    "-p",
    "no:cacheprovider",
    "-q",
    "--durations=0",
    "--basetemp=/workspace/tmp/checks",
    "/qa/tests/test_tools.py",
]
raise SystemExit(subprocess.call(command))
