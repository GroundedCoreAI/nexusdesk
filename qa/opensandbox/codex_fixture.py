"""Run only inside a disposable test instance. No provider credentials or external model."""

import json
import os
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class SyntheticModel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if not self.path.endswith("/responses") or b"fixture-input" not in body:
            self.send_error(400)
            return
        time.sleep(self.server.delay)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        message = {
            "type": "message",
            "role": "assistant",
            "id": "msg_1",
            "content": [{"type": "output_text", "text": "fixture-result"}],
        }
        self.server.first_response = time.monotonic()
        for event in [
            {"type": "response.created", "response": {"id": "resp_1"}},
            {"type": "response.output_item.done", "item": message, "output_index": 0},
            {
                "type": "response.completed",
                "response": {"id": "resp_1", "output": [message]},
            },
        ]:
            self.wfile.write(
                f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()
            )


def parse_events(chunks):
    pending = b""
    for data in chunks:
        pending += data
        if len(pending) > 65536:
            raise ValueError("oversize")
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            yield json.loads(line)
    if pending:
        raise ValueError("truncated event")


def check_cli(env, model):
    start = time.monotonic()
    result = subprocess.run(
        [
            "codex",
            "exec",
            "--json",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
            "-",
        ],
        input=b"fixture-input\n",
        env=env,
        capture_output=True,
        check=False,
        timeout=30,
    )
    events = list(parse_events([result.stdout]))
    if result.returncode or not events or events[-1]["type"] != "turn.completed":
        raise ValueError("incomplete CLI turn")
    answers = [
        e["item"]["text"]
        for e in events
        if e["type"] == "item.completed" and e["item"]["type"] == "agent_message"
    ]
    if answers != ["fixture-result"]:
        raise ValueError("invalid CLI result")
    print(
        json.dumps(
            {
                "cli": "synthetic_turn",
                "events": len(events),
                "first_response_ms": round((model.first_response - start) * 1000),
            }
        ),
        flush=True,
    )


def rpc_reply(line, expected):
    response = json.loads(line)
    if type(response.get("id")) is not int or response["id"] != expected:
        raise ValueError("unmatched reply")
    return response["result"]


def check_stdio(env):
    request = {
        "id": 1,
        "method": "initialize",
        "params": {"clientInfo": {"name": "nexusdesk_trial", "version": "1.0.0"}},
    }
    with subprocess.Popen(
        ["codex", "app-server", "--listen", "stdio://"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        timer = threading.Timer(12, proc.kill)
        timer.start()
        try:
            proc.stdin.write(json.dumps(request).encode() + b"\n")
            proc.stdin.flush()
            reply = rpc_reply(proc.stdout.readline(65536), 1)
            if "userAgent" not in reply:
                raise ValueError("missing server identity")
            print(
                json.dumps({"stdio": "initialized", "remote_duplex": "untested"}),
                flush=True,
            )
        finally:
            timer.cancel()
            proc.kill()


def main():
    with (
        tempfile.TemporaryDirectory() as root,
        HTTPServer(("127.0.0.1", 0), SyntheticModel) as model,
    ):
        model.delay = 0.5 if os.getenv("FIXTURE_DELAY") == "1" else 0
        env = {
            "PATH": os.environ.get("AGENT_CODEX_PATH_ENV", os.environ["PATH"]),
            "HOME": root,
            "CODEX_HOME": root,
        }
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
        try:
            check_stdio(env)
            check_cli(env, model)
        finally:
            model.shutdown()


if __name__ == "__main__":
    main()
