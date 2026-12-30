"""One execution per instance. The controller authenticates via the SDK proxy."""

import json
import os
import socket
import sys
from pathlib import Path

HOME = Path("/workspace/tmp")
CHANNEL = HOME / "control.sock"
BINARY = "/opt/cli/node_modules/.bin/codex"


def take(name):
    path = HOME / name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    path.unlink()
    return os.fdopen(fd, "rb")


def send():
    with take("frame") as src, socket.socket(socket.AF_UNIX) as peer:
        data = src.read(1048577)
        if len(data) > 1048576 or b"\n" in data:
            raise ValueError("invalid frame")
        peer.settimeout(4)
        peer.connect(str(CHANNEL))
        peer.sendall(data)
        peer.shutdown(socket.SHUT_WR)
        if peer.recv(1) != b"1":
            raise OSError("control not acknowledged")


def relay():
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(CHANNEL))
        server.listen(1)
        read_fd, write_fd = os.pipe()
        if os.fork() == 0:
            os.close(read_fd)
            try:
                with os.fdopen(write_fd, "wb", buffering=0) as dst:
                    while True:
                        conn, _ = server.accept()
                        with conn:
                            conn.settimeout(4)
                            data = conn.makefile("rb").read(1048577)
                            if len(data) > 1048576:
                                break
                            if data:
                                dst.write(data + b"\n")
                            conn.sendall(b"1")
                            if not data:
                                break
            finally:
                os._exit(0)
        os.close(write_fd)
        os.dup2(read_fd, 0)
        os.close(read_fd)


def main(mode):
    os.umask(0o077)
    if mode == "send":
        send()
        return
    if mode not in {"cli_exec", "app_server"}:
        raise ValueError("invalid protocol")
    with take("tickets") as src:
        tickets = json.load(src)
    env = {
        "HOME": str(HOME),
        "CODEX_HOME": str(HOME),
        "PATH": os.environ["PATH"],
        "OPENAI_API_KEY": tickets["OPENAI_API_KEY"],
        "NEXUSDESK_MCP_TOKEN": tickets["NEXUSDESK_MCP_TOKEN"],
    }
    if mode == "cli_exec":
        with take("prompt") as prompt:
            os.dup2(prompt.fileno(), 0)
        args = [
            "exec",
            "--json",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
            "-",
        ]
    else:
        relay()
        print("NEXUSDESK_RELAY_READY", flush=True)
        args = ["app-server", "--listen", "stdio://"]
    os.execve(BINARY, [BINARY, *args], env)


if __name__ == "__main__":
    main(sys.argv[1])
