"""Single-turn, fenced App Server control loop. Never grant a policy amendment."""

import asyncio
from typing import Any, Protocol
from uuid import UUID

from ...security.redaction import SecretRedactor
from .app_server import AppServerProtocolError
from .app_server_transport import AppServerConnection
from .app_server_turn import AppServerTurn

_METHODS = {
    "item/commandExecution/requestApproval": "command",
    "item/fileChange/requestApproval": "file",
    "item/tool/requestUserInput": "input",
}
# Exact, argument-free inspection operations only. Never execute supplied shell text here.
_INSPECTION = {"pwd", "ls"}
_REDACTOR = SecretRedactor()


def _denied_inspection() -> dict[str, Any]:
    # A dynamic tool failure still needs a text part for the next Responses turn.
    return {
        "success": False,
        "contentItems": [
            {
                "type": "inputText",
                "text": "Approval denied or expired. No command ran. Do not retry.",
            }
        ],
    }


class TurnMailbox(Protocol):
    """Worker-owned channel bound to one execution."""

    run_id: UUID

    async def create(self, kind: str, display: dict, seconds: int) -> UUID: ...
    async def claim(self) -> dict | None: ...
    async def settle(self, key: UUID, state: str) -> None: ...
    async def close(self) -> None: ...


class TurnControls:
    def __init__(
        self,
        mailbox: TurnMailbox,
        rpc: AppServerConnection,
        turn: AppServerTurn,
        flags: dict[str, bool],
        approval: bool,
        timeout: int,
        cwd: str,
    ) -> None:
        self.mailbox = mailbox
        self.rpc = rpc
        self.turn = turn
        self.flags = flags
        self.approval = approval
        self.timeout = timeout
        self.cwd = cwd
        self.pending: dict[UUID, tuple[str | int, str, str | None, float]] = {}
        self.seen: set[str | int] = set()

    async def _request(self, msg: dict[str, Any]) -> None:
        params = msg.get("params")
        key = msg["id"]
        if key in self.seen or len(self.seen) >= 32:
            raise AppServerProtocolError("invalid request sequence")
        self.seen.add(key)
        if msg["method"] == "item/tool/call":
            host = self.rpc.host
            if (
                not isinstance(params, dict)
                or not self.turn.turn
                or params.get("threadId") != self.turn.thread
                or params.get("turnId") != self.turn.turn
                or params.get("namespace") is not None
                or not getattr(host, "artifact_tools", None)
                or not isinstance(params.get("arguments"), dict)
                or params.get("tool") not in {spec["name"] for spec in host.artifact_tools}
            ):
                await self.rpc.reply(key, None)
                return
            if params["tool"] == "inspect_project_directory":
                if (
                    params["arguments"]
                    or not self.approval
                    or not self.flags.get("terminal_execution")
                ):
                    await self.rpc.reply(key, _denied_inspection())
                    return
                token = await self.mailbox.create(
                    "command", {"allow": True, "command": "pwd"}, self.timeout
                )
                self.pending[token] = (
                    key,
                    "inspection",
                    None,
                    asyncio.get_running_loop().time() + self.timeout,
                )
                return
            answer = await host.stage_artifact(params["tool"], params["arguments"])
            await self.rpc.reply(
                key, {"success": True, "contentItems": [{"type": "inputText", "text": answer}]}
            )
            return
        kind = _METHODS.get(msg["method"])
        if (
            not kind
            or not isinstance(params, dict)
            or params.get("threadId") != self.turn.thread
            or params.get("turnId") != self.turn.turn
        ):
            await self.rpc.reply(key, None)
            return
        display: dict[str, Any] = {}
        question_id = None
        if kind == "input":
            questions = params.get("questions")
            if (
                not self.flags.get("interactive_input")
                or not isinstance(questions, list)
                or len(questions) != 1
            ):
                await self.rpc.reply(key, {"answers": {}})
                return
            q = questions[0]
            if (
                not isinstance(q, dict)
                or q.get("isSecret") is not False
                or not isinstance(q.get("id"), str)
                or not isinstance(q.get("question"), str)
                or not q["question"].strip()
                or len(q["question"]) > 400
            ):
                await self.rpc.reply(key, {"answers": {}})
                return
            question_id = q["id"]
            display["question"] = _REDACTOR.redact_text(q["question"], max_chars=400)
            options = q.get("options")
            if isinstance(options, list):
                display["options"] = [
                    _REDACTOR.redact_text(opt["label"], max_chars=100)
                    for opt in options[:10]
                    if isinstance(opt, dict) and isinstance(opt.get("label"), str)
                ]
        else:
            if not self.approval:
                await self.rpc.reply(key, {"decision": "decline"})
                return
            command = params.get("command")
            # A read-only workspace never allows a write, network grant, or shell escalation.
            allowed = (
                kind == "command"
                and self.flags.get("terminal_execution", False)
                and params.get("kind") == "command"
                and isinstance(command, str)
                and command in _INSPECTION
                and params.get("cwd") == self.cwd
                and not any(
                    params.get(k)
                    for k in (
                        "networkApprovalContext",
                        "proposedExecpolicyAmendment",
                        "proposedNetworkPolicyAmendments",
                        "grantRoot",
                        "approvalId",
                        "environmentId",
                    )
                )
            )
            display["allow"] = allowed
            if allowed:
                display["command"] = command
        token = await self.mailbox.create(kind, display, self.timeout)
        self.pending[token] = (
            key,
            kind,
            question_id,
            asyncio.get_running_loop().time() + self.timeout,
        )

    async def _deliver(self, row: dict) -> None:
        key = row["id"]
        if row["kind"] == "steer":
            result = await self.rpc.call(
                "turn/steer",
                {
                    "threadId": self.turn.thread,
                    "expectedTurnId": self.turn.turn,
                    "clientUserMessageId": str(key),
                    "input": [{"type": "text", "text": row["answer"]}],
                },
            )
            if result.get("turnId") != self.turn.turn:
                raise AppServerProtocolError("steer acknowledged by different turn")
        else:
            pending = self.pending.pop(key, None)
            if pending is None:
                await self.mailbox.settle(key, "expired")
                return
            request, kind, qid, deadline = pending
            expired = asyncio.get_running_loop().time() >= deadline
            if kind == "inspection":
                accepted = not expired and row["decision"] == "approve_once"
                result = _denied_inspection()
                if accepted:
                    path = await self.rpc.host.stage_artifact("inspect_project_directory", {})
                    result = {
                        "success": True,
                        "contentItems": [{"type": "inputText", "text": path}],
                    }
                await self.rpc.reply(request, result)
            elif kind == "input":
                accepted = not expired and row["decision"] == "answer"
                await self.rpc.reply(
                    request, {"answers": {qid: {"answers": [row["answer"]]}} if accepted else {}}
                )
            else:
                accepted = not expired and row["decision"] == "approve_once"
                await self.rpc.reply(request, {"decision": "accept" if accepted else "decline"})
            if expired:
                await self.mailbox.settle(key, "expired")
                return
        await self.mailbox.settle(key, "delivered")

    async def serve(self) -> None:
        await self.mailbox.create(
            "channel", {"steer": self.flags.get("interactive_input", False)}, 600
        )
        while not self.turn.finished.is_set():
            while not self.rpc.requests.empty():
                await self._request(self.rpc.requests.get_nowait())
            for key, (request, kind, _, until) in list(self.pending.items()):
                if asyncio.get_running_loop().time() >= until:
                    await self.rpc.reply(
                        request,
                        _denied_inspection()
                        if kind == "inspection"
                        else {"answers": {}}
                        if kind == "input"
                        else {"decision": "decline"},
                    )
                    await self.mailbox.settle(key, "expired")
                    del self.pending[key]
            row = await self.mailbox.claim()
            if row:
                try:
                    await self._deliver(row)
                except AppServerProtocolError:
                    await self.mailbox.settle(row["id"], "failed")
                    if row["kind"] != "steer":
                        raise
            else:
                await asyncio.sleep(0.35)
