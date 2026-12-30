"""Build a private, version-locked Docker adapter overlay for the QA server."""

import hashlib
import re
import sys
from pathlib import Path

PIN = "08ac24f944bbbd175a230429c4e59d167d15cc1761e13a5ce57e42f06a2d8ec6"
ANCHOR = "        host_config = self.docker_client.api.create_host_config(**host_config_kwargs)"
PROFILE = """
        if image_uri == IMAGE_PIN:
            opts = dict(host_config_kwargs)
            binds = opts.get("binds", [])
            if (unconfine_system_paths or opts.get("privileged") or opts.get("mounts")
                    or opts.get("tmpfs") or opts.get("cap_add")
                    or binds != [f"opensandbox-runtime-{sandbox_id}:/opt/opensandbox:rw"]):
                raise ValueError("unexpected QA workload configuration")
            disk = opts.pop("storage_opt", None)
            if disk is not None and disk != {"size": "2147483648"}:
                raise ValueError("unsupported writable budget")
            owned = ",mode=0700,uid=1000,gid=1000"
            opts.update(read_only=True, tmpfs={
                "/workspace/input": "nosuid,nodev,noexec,size=128m,mode=0755",
                "/workspace/project": "nosuid,nodev,size=512m" + owned,
                "/workspace/output": "nosuid,nodev,noexec,size=128m" + owned,
                "/workspace/tmp": "nosuid,nodev,size=192m" + owned,
                "/tmp": "nosuid,nodev,size=128m,mode=1777",
                "/home/ubuntu": "nosuid,nodev,size=64m" + owned,
            })
            host_config_kwargs = opts
"""


def render(source: bytes, image: str) -> str:
    if hashlib.sha256(source).hexdigest() == (
        "2b1022f0e662cec74349c9f6c8bd3a48ef0221be7a1d8273371c88d14603f9ae"
    ):
        # Docker already created this volume before execd injection. An extra
        # directory archive targeted at / would write to the immutable root.
        return source.decode().replace(
            '        if not path or path == "/":',
            """        if (path == OPENSANDBOX_DIR and container.attrs["HostConfig"]["ReadonlyRootfs"]
                and any(m["Destination"] == path and m.get("Name") == f"opensandbox-runtime-{sandbox_id}"
                        for m in container.attrs["Mounts"])):
            return
        if not path or path == "/":""",
        )
    if hashlib.sha256(source).hexdigest() != PIN:
        raise ValueError("OpenSandbox server revision mismatch")
    if not re.fullmatch(r"[a-z0-9.-]+(:[0-9]+)?/[a-z0-9._/-]+@sha256:[0-9a-f]{64}", image):
        raise ValueError("pinned QA image required")
    code = source.decode()
    if code.count(ANCHOR) != 1:
        raise ValueError("unexpected Docker adapter")
    result = code.replace(ANCHOR, PROFILE.replace("IMAGE_PIN", repr(image)) + ANCHOR)
    compile(result, "container_ops.py", "exec")
    return result


if __name__ == "__main__":
    print(render(Path(sys.argv[1]).read_bytes(), sys.argv[2]))
