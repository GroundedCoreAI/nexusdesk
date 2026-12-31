"""Collect local availability only. Never resolve or issue task grants."""

import argparse
import importlib
import importlib.metadata
import json
import platform
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = json.loads((ROOT / "toolchain.json").read_text())


def run(*args):
    return subprocess.check_output(
        args, text=True, stderr=subprocess.STDOUT, timeout=20
    ).strip()


def measure(name):
    if name in SPEC["commands"]:
        line = run(*SPEC["commands"][name]).splitlines()[0]
        if name == "cjk" and "Noto Sans CJK SC" not in line:
            raise ValueError("unexpected fallback")
        return re.sub(r"\x1b\[[0-9;]*m", "", line)
    if name == "ocr-languages":
        languages = set(run("tesseract", "--list-langs").splitlines()[1:])
        if not {"eng", "chi_sim"} <= languages:
            raise ValueError("missing language")
        return sorted(languages)
    if name == "chromium":
        from playwright.sync_api import sync_playwright

        with sync_playwright() as api:
            browser = api.chromium.launch(timeout=15000)
            try:
                return browser.version
            finally:
                browser.close()
    importlib.import_module(SPEC["modules"][name])
    return importlib.metadata.version(name)


def inventory():
    tools = {}
    for name in [*SPEC["commands"], *SPEC["modules"], "ocr-languages", "chromium"]:
        try:
            tools[name] = measure(name)
        except Exception:  # noqa: BLE001 - third-party import and browser errors vary
            # Keep unrelated tools usable and exclude subprocess output from diagnostics.
            tools[name] = None
    return {
        "schema": SPEC["schema"],
        "arch": platform.machine(),
        "tools": tools,
        "skills": {
            skill: all(tools[key] for key in required)
            for skill, required in SPEC["skills"].items()
        },
    }


def sbom(report):
    packages = []

    def add(kind, name, version):
        packages.append({"type": kind, "name": name, "version": version})

    for line in run(
        "dpkg-query", "-W", "-f=${db:Status-Status} ${Package} ${Version}\\n"
    ).splitlines():
        status, name, version = line.split()
        if status == "installed":
            add("library", name, version)
    for dist in importlib.metadata.distributions():
        add("library", dist.name, dist.version)
    for name in ("node", "npm", "codex", "chromium"):
        add("application", name, report["tools"][name])
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "components": sorted(packages, key=lambda item: item["name"]),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    report = inventory()
    print(json.dumps(report, sort_keys=True, indent=2))
    if not all(report["tools"].values()) or not all(report["skills"].values()):
        raise SystemExit("Incomplete toolchain")
    pins = (ROOT / "ubuntu.lock").read_text().splitlines()
    installed = run("dpkg-query", "-W", "-f=${Package}=${Version}\\n").splitlines()
    drift = sorted(set(pins) - set(installed))
    if drift:
        raise SystemExit(f"Unmatched Ubuntu pins: {drift}")
    if args.record:
        args.record.mkdir()
        for name, data in (("versions", report), ("sbom", sbom(report))):
            (args.record / f"{name}.json").write_text(
                json.dumps(data, sort_keys=True, indent=2) + "\n"
            )
    elif report != json.loads((ROOT / "inventory/versions.json").read_text()):
        raise SystemExit("Toolchain drift")


if __name__ == "__main__":
    main()
