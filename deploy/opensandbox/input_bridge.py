"""Single-purpose upload on the execution node. Only expose via the private TLS relay."""

import hashlib
import hmac
import io
import json
import os
import re
import socketserver
import subprocess
import tarfile
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from uuid import UUID

LIMIT = 50 * 1024**2


def docker(*args, data=None):
    return subprocess.run(
        ["/usr/bin/docker", *args],
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=10,
    ).stdout


def stage(headers, raw, image):
    handle = str(UUID(headers["X-Sandbox"]))
    correlation = UUID(headers["X-Correlation"]).hex
    name = headers["X-Input"]
    digest = hashlib.sha256(raw).hexdigest()
    if (
        not re.fullmatch(r"input-(?:0[1-9]|10)\.[a-z0-9]{1,12}", name)
        or digest != headers["X-Content-SHA256"]
        or not 0 < len(raw) <= LIMIT
    ):
        raise ValueError("invalid input")
    ids = docker(
        "ps",
        "--no-trunc",
        "-q",
        "--filter",
        "label=opensandbox.io/id=" + handle,
        "--filter",
        "label=correlation_id=" + correlation,
    ).split()
    if len(ids) != 1 or not re.fullmatch(b"[a-f0-9]{64}", ids[0]):
        raise ValueError("ambiguous workload")
    cid = ids[0].decode()
    info = json.loads(docker("inspect", "--type", "container", cid))[0]
    if (
        info["Config"]["Image"] != image
        or not info["State"]["Running"]
        or any(m["Destination"].startswith("/workspace") for m in info["Mounts"])
    ):
        raise ValueError("wrong workload")
    if info["HostConfig"].get("ReadonlyRootfs"):
        target = "/workspace/input"
        if (
            info["HostConfig"].get("Tmpfs", {}).get(target)
            != "nosuid,nodev,noexec,size=128m,mode=0755"
        ):
            raise ValueError("invalid input mount")
        # Docker archive extraction targets the underlying layer on some
        # engines. Use the fixed interpreter in the immutable pinned image.
        writer = """
import os,sys
root=os.open('/workspace/input',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
info=os.fstat(root)
if info.st_uid or info.st_mode & 0o022:
    raise ValueError()
fd=os.open(sys.argv[1],os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400,dir_fd=root)
with os.fdopen(fd,'wb') as out:
    out.write(sys.stdin.buffer.read())
    out.flush()
    os.fchmod(out.fileno(),0o444)
"""
        docker(
            "exec",
            "-i",
            "-u",
            "0:0",
            cid,
            "/usr/bin/python3",
            "-I",
            "-S",
            "-c",
            writer,
            name,
            data=raw,
        )
        return
    # No client-provided archive, destination, command or owner. A single server
    # serializes writes. The pinned image denies the workload directory writes.
    docker("exec", cid, "/usr/bin/test", "!", "-e", "/workspace/input/" + name)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        file = tarfile.TarInfo(name)
        file.mode = 0o444
        file.uid = file.gid = 0
        file.size = len(raw)
        archive.addfile(file, io.BytesIO(raw))
    docker("cp", "-", cid + ":/workspace/input/", data=buf.getvalue())


class InputHandler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass

    def do_PUT(self):
        try:
            if self.path != "/internal/inputs" or not hmac.compare_digest(
                self.headers.get("Authorization", ""), self.server.authorization
            ):
                self.send_response_only(403)
            else:
                size = int(self.headers["Content-Length"])
                if self.headers.get("Transfer-Encoding") or not 0 < size <= LIMIT:
                    raise ValueError("invalid length")
                data = self.rfile.read(size)
                if len(data) != size:
                    raise ValueError("truncated")
                stage(self.headers, data, self.server.image)
                self.send_response_only(204)
        except (
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            OSError,
            subprocess.SubprocessError,
        ):
            self.send_response_only(422)
        self.end_headers()


if __name__ == "__main__":
    os.umask(0o077)
    key = os.environ.pop("ND_INPUT_KEY")
    image = os.environ.pop("ND_INPUT_IMAGE")
    if not re.fullmatch("[0-9a-f]{64}", key) or not re.fullmatch(".+@sha256:[a-f0-9]{64}", image):
        raise SystemExit("invalid configuration")
    path = Path("input.sock")
    if path.is_socket():
        path.unlink()
    with socketserver.UnixStreamServer(str(path), InputHandler) as server:
        server.authorization = "Bearer " + key
        server.image = image
        server.serve_forever()
