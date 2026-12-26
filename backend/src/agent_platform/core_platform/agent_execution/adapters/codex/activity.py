"""Bounded projections shared by the native Codex protocols and trace readback."""

import re
from typing import Any

from ...security.redaction import SecretRedactor

_REDACTOR = SecretRedactor()
_EXECUTABLE = re.compile(r"(?:[^ \t]*/)?([A-Za-z0-9][A-Za-z0-9_.+-]{0,47})(?:\s|$)")
_SECRET = re.compile(
    r"(?i)\b(?:password|secret|token|credential|cookie|authorization|api[_-]?key)\s*[:=].*"
)


def _text(value: object, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    return _REDACTOR.redact_text(
        _SECRET.sub("[redacted]", " ".join(value.split())), max_chars=limit
    )


def _changes(values: object) -> list[dict[str, Any]]:
    changes = []
    if not isinstance(values, list):
        return changes
    for change in values[:20]:
        if not isinstance(change, dict):
            continue
        kind = change.get("kind")
        if isinstance(kind, dict):
            kind = kind.get("type")
        if kind not in ("add", "update", "delete"):
            continue
        path = change.get("path")
        if not isinstance(path, str):
            continue
        name = _text(path.replace("\\", "/").rsplit("/", 1)[-1], 100)
        if not name or name in (".", ".."):
            continue
        row = {"path": name, "kind": kind}
        diff = change.get("diff")
        if isinstance(diff, str):
            lines = diff.splitlines()
            row["added"] = sum(
                line.startswith("+") and not line.startswith("+++ ") for line in lines
            )
            row["removed"] = sum(
                line.startswith("-") and not line.startswith("--- ") for line in lines
            )
        else:
            for key in ("added", "removed"):
                count = change.get(key)
                if type(count) is int and 0 <= count <= 1_000_000:
                    row[key] = count
        changes.append(row)
    return changes


def activity_details(item: dict[str, Any]) -> dict[str, Any]:
    kind = item.get("type")
    details: dict[str, Any] = {}
    if kind == "command_execution":
        command = item.get("command")
        if isinstance(command, str) and (match := _EXECUTABLE.match(command.strip())):
            details["command"] = _text(match[1], 48)
        for key, alt in (("exit_code", "exitCode"), ("duration_ms", "durationMs")):
            number = item.get(key, item.get(alt))
            if type(number) is int and abs(number) < 2**32:
                details[key] = number
    elif kind == "file_change":
        details["changes"] = _changes(item.get("changes"))
    elif kind == "todo_list":
        steps = item.get("items")
        if isinstance(steps, list):
            plan = []
            for step in steps[:24]:
                if not isinstance(step, dict):
                    continue
                label = _text(step.get("step", step.get("text")), 120)
                if not label:
                    continue
                status = step.get("status")
                if status not in ("pending", "inProgress", "completed"):
                    status = "completed" if step.get("completed") is True else "pending"
                plan.append({"step": label, "status": status})
            details["items"] = plan
    elif kind == "reasoning":
        summary = item.get("summary")
        if isinstance(summary, list):
            summary = " ".join(x for x in summary[:5] if isinstance(x, str))
        if summary:
            details["summary"] = _text(summary, 480)
    elif kind == "mcp_tool_call":
        details["tool"] = _text(item.get("tool"), 64)
    if item.get("status") in ("failed", "declined", "inProgress", "completed"):
        details["status"] = item["status"]
    return details
