"""Bound a single chat request without mutating the conversation or its replay log."""

import json
from itertools import pairwise

from agent_platform.core_platform.platform_services.persistence.store import DomainError


def fit_chat(request: dict, routes: list[dict]) -> tuple[dict, dict]:
    limit = min(route["model"]["max_input_chars"] for route in routes)
    messages = [dict(m) for m in request["messages"]]
    result = {**request, "messages": messages}

    def size() -> tuple[int, int]:
        return sum(len(m["content"]) for m in messages), len(json.dumps(result, ensure_ascii=False))

    before, wire = size()
    content = before
    stats = {
        "limit_chars": limit,
        "original_chars": before,
        "original_request_chars": wire,
        "compressed_messages": 0,
        "removed_messages": 0,
    }

    def fits() -> bool:
        return content <= limit and wire <= limit + 10000

    if not fits():
        user = max((i for i, m in enumerate(messages) if m["role"] == "user"), default=-1)
        if user < 0:
            raise DomainError("model_input_too_large", 413)
        # An assistant call and all parallel replies are one indivisible transaction.
        latest = max(
            (i for i, m in enumerate(messages) if i > user and m["role"] == "assistant"),
            default=user,
        )
        for i, m in enumerate(messages):
            if fits():
                break
            if i >= user or m["role"] not in ("user", "assistant") or m.get("tool_calls"):
                continue
            value = m["content"]
            if len(value) > 320:
                m["content"] = value[:180] + "\n[history excerpt]\n" + value[-96:]
                content -= len(value) - len(m["content"])
                wire -= len(json.dumps(value, ensure_ascii=False)) - len(
                    json.dumps(m["content"], ensure_ascii=False)
                )
                stats["compressed_messages"] += 1
        # Evict whole old user turns, then old tool transactions. Never remove
        # a system instruction or leave an orphaned tool response.
        boundaries = [
            i
            for i, m in enumerate(messages)
            if (i <= user and m["role"] == "user")
            or (user < i <= latest and m["role"] == "assistant")
        ]
        groups = [
            messages[start:end]
            for start, end in pairwise(boundaries)
            if start != user and start != latest
        ]
        for group in groups:
            if fits():
                break
            discard = {id(m) for m in group if m["role"] != "system"}
            for m in group:
                if id(m) in discard:
                    content -= len(m["content"])
                    # The pinned user message always remains, hence one separator per removal.
                    wire -= len(json.dumps(m, ensure_ascii=False)) + 2
            messages[:] = [m for m in messages if id(m) not in discard]
            stats["removed_messages"] += len(discard)
        if not fits():
            raise DomainError("model_input_too_large", 413)
    stats["input_chars"], stats["request_chars"] = size()
    # Space available on the next round after all optional turns are evicted.
    current = next((m for m in reversed(messages) if m["role"] == "user"), None)
    pinned = [m for m in messages if m["role"] == "system" or m is current]
    stats["next_content_chars"] = max(0, limit - sum(len(m["content"]) for m in pinned))
    stats["next_request_chars"] = max(
        0, limit + 10000 - len(json.dumps({**request, "messages": pinned}, ensure_ascii=False))
    )
    return result, stats
