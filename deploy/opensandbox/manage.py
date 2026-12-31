"""Opt-in infrastructure preflight. Never dispatch a workload or grant execution."""

import argparse
import hashlib
import http.client
import ipaddress
import json
import os
import re
import ssl
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent


def project_name(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,90}", name):
        raise ValueError("invalid project")
    return name + "-opensandbox"


def pins(workload=None):
    images = json.loads((ROOT / "images.json").read_text())
    if set(images) != {"server", "execd", "egress"}:
        raise ValueError("missing component")
    if workload is not None:
        images["workload"] = workload
    for ref in images.values():
        if not re.fullmatch(
            r"[a-z0-9.-]+(?::[0-9]+)?(?:/[a-z0-9._-]+)+@sha256:[0-9a-f]{64}", ref
        ):
            raise ValueError("digest required")
    return images


def cache(images, pull):
    for name, ref in images.items():
        if pull:
            subprocess.run(
                ["docker", "pull", ref], check=True, stdout=subprocess.DEVNULL
            )
        subprocess.run(
            ["docker", "image", "inspect", ref], check=True, stdout=subprocess.DEVNULL
        )
        print(f"{name}: cached / 已缓存")


def origin(endpoint):
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?/?", endpoint):
        raise ValueError("HTTPS origin required")
    target = urlsplit(endpoint)
    if not target.port and ":" in target.netloc:
        raise ValueError("port required")
    return target


def verify(endpoint, key):
    target = origin(endpoint)
    context = ssl.create_default_context(
        cafile=os.getenv("NEXUSDESK_OPENSANDBOX_CA") or None
    )

    def status(path, authenticated=False):
        conn = http.client.HTTPSConnection(
            target.hostname, target.port, timeout=8, context=context
        )
        try:
            headers = {"OPEN-SANDBOX-API-KEY": key} if authenticated else {}
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            if authenticated and response.status == 200:
                body = response.read(65537)
                if len(body) > 65536:
                    raise ValueError("oversized response")
                payload = json.loads(body)
                if not (
                    isinstance(payload, dict)
                    and isinstance(payload.get("items"), list)
                    and isinstance(payload.get("pagination"), dict)
                ):
                    raise ValueError("incompatible lifecycle API")
            return response.status
        finally:
            conn.close()

    path = "/v1/sandboxes?page=1&pageSize=1"
    if (
        status("/health") != 200
        or status(path) not in (401, 403)
        or status(path, True) != 200
    ):
        raise ValueError("gateway authentication check failed")


def compose(project, images, key, start):
    address = ipaddress.IPv4Address(os.environ["NEXUSDESK_OPENSANDBOX_BRIDGE"])
    if not any(
        address in ipaddress.ip_network(n)
        for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("restricted Docker bridge required")
    port = int(os.environ["NEXUSDESK_OPENSANDBOX_PORT"])
    if not 1024 <= port <= 65535:
        raise ValueError("invalid port")
    env = dict(
        os.environ, ND_OSB_KEY=key, ND_OSB_PORT=str(port), ND_OSB_BRIDGE=str(address)
    )
    env.update({"ND_OSB_" + k.upper(): v for k, v in images.items()})
    revision = hashlib.sha256(
        (ROOT / "compose.yaml").read_bytes()
        + json.dumps(
            [images["server"], images["execd"], images["egress"], port, str(address)]
        ).encode()
    ).hexdigest()
    env["ND_OSB_REVISION"] = revision
    cmd = ["docker", "compose", "-p", project, "-f", str(ROOT / "compose.yaml")]
    subprocess.run([*cmd, "config", "-q"], env=env, check=True)
    if start:
        cache(images, True)
        subprocess.run(
            [
                *cmd,
                "up",
                "-d",
                "--no-build",
                "--no-recreate",
                "--pull",
                "never",
                "--wait",
                "--wait-timeout",
                "120",
            ],
            env=env,
            check=True,
        )
        ids = subprocess.check_output(
            [*cmd, "ps", "-q", "server"], env=env, text=True
        ).split()
        if (
            len(ids) != 1
            or subprocess.check_output(
                [
                    "docker",
                    "inspect",
                    "--format",
                    '{{.Config.Image}} {{index .Config.Labels "nexusdesk.opensandbox.revision"}}',
                    ids[0],
                ],
                text=True,
            ).strip()
            != images["server"] + " " + revision
        ):
            raise ValueError("server drift")


def desktop_cache(endpoint, image_id):
    # A local Docker config ID cannot stand in for a registry manifest digest.
    if origin(endpoint).hostname != "127.0.0.1" or not re.fullmatch(
        r"sha256:[0-9a-f]{64}", image_id
    ):
        raise ValueError("Desktop requires loopback and a full local image ID")
    cache(pins(), False)
    actual = subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image_id], text=True
    ).strip()
    if actual != image_id:
        raise ValueError("local workload changed")
    print("Desktop workload cached, local tests only / 本地镜像仅供测试")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["check", "prepare", "cache", "pull", "desktop-check"]
    )
    parser.add_argument("--project")
    args = parser.parse_args()
    mode = os.getenv("NEXUSDESK_OPENSANDBOX_MODE")
    if args.action in ("cache", "pull"):
        cache(pins(os.getenv("AGENT_OPENSANDBOX_CODEX_IMAGE")), args.action == "pull")
        return
    if mode not in ("bundled", "external"):
        raise ValueError("invalid mode")
    key = os.environ["AGENT_OPENSANDBOX_API_KEY"].strip()
    endpoint = os.environ["AGENT_OPENSANDBOX_ENDPOINT"]
    if len(key) < 32 or not key.isascii() or not key.isprintable():
        raise ValueError("missing key")
    origin(endpoint)
    if args.action == "desktop-check":
        if mode != "external":
            raise ValueError("Desktop requires an existing independent service")
        desktop_cache(endpoint, os.environ["NEXUSDESK_LOCAL_IMAGE_ID"])
        verify(endpoint, key)
        return
    if mode == "bundled":
        project = project_name(os.getenv("COMPOSE_PROJECT_NAME") or args.project or "")
        images = pins(os.environ["AGENT_OPENSANDBOX_CODEX_IMAGE"])
        compose(project, images, key, args.action == "prepare")
    if args.action == "prepare":
        verify(endpoint, key)
        print("Authenticated service only / 仅服务认证通过，未授权执行")
    else:
        print("Configuration checked / 配置已检查")


if __name__ == "__main__":
    try:
        main()
    except (
        KeyError,
        ValueError,
        OSError,
        http.client.HTTPException,
        subprocess.CalledProcessError,
    ):
        sys.exit(
            "OpenSandbox preflight failed / 沙箱预检失败，请检查配置、镜像和 HTTPS 网关"
        )
