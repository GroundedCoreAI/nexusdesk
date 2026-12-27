"""Redact credentials before returning previews to the workspace owner."""

import re

from agent_platform.core_platform.agent_execution.security.redaction import SecretRedactor

REDACTOR = SecretRedactor()
SECRET = re.compile(
    r"""(?i)((?:password|passwd|secret(?:[_-]?key)?|access[_-]?key|credential|private[_-]?key|api[_-]?key|token|authorization|cookie|密码)["']?\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\n,;]+)"""
)


def safe(value, limit=16000):
    if not isinstance(value, str):
        return None
    return REDACTOR.redact_text(SECRET.sub(r"\1[redacted]", value), max_chars=limit)
