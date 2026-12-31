"""Synthetic stdio bridge for a single disposable instance. Fixed command only."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PROJECT = "/workspace/project"
MARKER = Path(PROJECT, "approved")
CHANNEL = "/workspace/tmp/approval.sock"


class ToolModel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        item = {
            "type": "function_call",
            "id": "fc_1",
            "call_id": "call_1",
            "name": "exec_command",
            "arguments": json.dumps(
                {
                    "cmd": f"touch {MARKER}",
                    "sandbox_permissions": "require_escalated",
                    "justification": "Create the fixed synthetic marker in the disposable project",
                }
            ),
        }
        if any(i["type"] == "function_call_output" for i in body["input"]):
            item = {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "done"}],
            }
        for event in [
            {"type": "response.created", "response": {"id": "resp_1"}},
            {"type": "response.output_item.done", "item": item, "output_index": 0},
            {
                "type": "response.completed",
                "response": {"id": "resp_1", "output": [item]},
            },
        ]:
            self.wfile.write(
                f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()
            )


def decide(binding):
    with socket.socket(socket.AF_UNIX) as listener:
        listener.settimeout(5)
        listener.bind(CHANNEL)
        listener.listen(1)
        print(json.dumps({"pending": binding}), flush=True)
        peer, _ = listener.accept()
        with peer:
            peer.settimeout(3)
            frame = peer.makefile("rb").readline(2048)
            if not frame:
                return "disconnect"
            reply = json.loads(frame)
            if reply["binding"] != binding or reply["decision"] not in (
                "accept",
                "decline",
                "interrupt",
            ):
                raise ValueError("mismatched control")
            return reply["decision"]


def drive(proc):
    def send(**msg):
        proc.stdin.write(json.dumps(msg).encode() + b"\n")
        proc.stdin.flush()

    thread = turn = action = request_id = None
    expected = 1
    resolved = False
    command = None
    send(
        id=1,
        method="initialize",
        params={"clientInfo": {"name": "nexusdesk_trial", "version": "1.0.0"}},
    )
    for line in iter(lambda: proc.stdout.readline(65536), b""):
        m = json.loads(line)
        method = m.get("method")
        if "error" in m:
            raise ValueError("rpc failure")
        if "result" in m:
            if type(m["id"]) is not int or m["id"] != expected or expected > 4:
                raise ValueError("unexpected response")
            expected += 1
            if m["id"] == 1:
                send(method="initialized", params={})
                send(
                    id=2,
                    method="thread/start",
                    params={
                        "approvalPolicy": "on-request",
                        "sandbox": "read-only",
                        "ephemeral": True,
                        "cwd": PROJECT,
                    },
                )
            elif m["id"] == 2:
                thread = m["result"]["thread"]["id"]
                send(
                    id=3,
                    method="turn/start",
                    params={
                        "threadId": thread,
                        "input": [{"type": "text", "text": "fixture-input"}],
                    },
                )
            elif m["id"] == 3:
                turn = m["result"]["turn"]["id"]
            continue
        params = m.get("params", {})
        if method == "item/commandExecution/requestApproval":
            if (
                action
                or not thread
                or not turn
                or params["threadId"] != thread
                or params["turnId"] != turn
                or params["itemId"] != "call_1"
                or params["command"] != f"/bin/bash -lc 'touch {MARKER}'"
                or params["cwd"] != PROJECT
                or MARKER.exists()
            ):
                raise ValueError("unexpected request")
            request_id = m["id"]
            action = decide([thread, turn, request_id, params["itemId"]])
            if action == "disconnect":
                return {"action": action, "state": "channel_closed"}
            if action == "interrupt":
                send(
                    id=4,
                    method="turn/interrupt",
                    params={"threadId": thread, "turnId": turn},
                )
            else:
                send(id=m["id"], result={"decision": action})
        elif method == "serverRequest/resolved":
            if (
                not action
                or params["threadId"] != thread
                or params["requestId"] != request_id
                or resolved
            ):
                raise ValueError("unmatched approval response")
            resolved = True
        elif (
            method == "item/completed" and params["item"]["type"] == "commandExecution"
        ):
            if (
                command is not None
                or params["item"]["id"] != "call_1"
                or params["threadId"] != thread
                or params["turnId"] != turn
            ):
                raise ValueError("mismatched command")
            command = params["item"]["status"]
        elif method == "turn/completed":
            if (
                params["turn"]["id"] != turn
                or params["threadId"] != thread
                or not action
            ):
                raise ValueError("wrong turn")
            return {
                "action": action,
                "state": params["turn"]["status"],
                "resolved": resolved,
                "command": command,
            }
    raise ValueError("lost stdio")


def main():
    with (
        tempfile.TemporaryDirectory() as root,
        HTTPServer(("127.0.0.1", 0), ToolModel) as model,
    ):
        Path(root, "config.toml").write_text(f"""model = "gpt-5"
model_provider = "trial"
[model_providers.trial]
name = "trial"
base_url = "http://127.0.0.1:{model.server_port}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
""")
        threading.Thread(target=model.serve_forever, daemon=True).start()
        with subprocess.Popen(
            ["codex", "app-server", "--listen", "stdio://"],
            env={"HOME": root, "CODEX_HOME": root, "PATH": os.environ["PATH"]},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                result = drive(proc)
            finally:
                proc.kill()
                model.shutdown()
        result["marker"] = MARKER.exists()
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.connect(CHANNEL)
            if sys.argv[1] != "disconnect":
                sock.sendall(sys.argv[1].encode() + b"\n")
