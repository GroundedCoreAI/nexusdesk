"""Constrained streaming Responses transport for private Codex workloads."""

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_platform.core_platform.agent_execution.credentials.broker import (
    ExecutionCredentialBroker,
)
from agent_platform.core_platform.agent_execution.credentials.sandbox import (
    SandboxAuthority,
    remaining,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError

from .codex_route import CodexProviderPlan, CodexProviderResolver


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Text(Strict):
    type: Literal["input_text", "output_text"]
    text: str


class Message(Strict):
    status: Literal["completed", "in_progress", "incomplete"] | None = Field(
        default=None, exclude=True
    )
    id: str | None = Field(default=None, exclude=True)
    type: Literal["message"] = "message"
    role: Literal["user", "developer", "system", "assistant"]
    content: str | list[Text]


class Function(Strict):
    type: Literal["function"]
    name: str
    description: str = ""
    parameters: dict
    strict: bool = False


class Namespace(Strict):
    type: Literal["namespace"]
    name: str
    description: str
    tools: list[Function] = Field(max_length=128)


class FunctionCall(Strict):
    status: Literal["completed", "in_progress", "incomplete"] | None = Field(
        default=None, exclude=True
    )
    id: str | None = Field(default=None, exclude=True)
    namespace: str | None = None
    type: Literal["function_call"]
    call_id: str
    arguments: str
    name: str


class FunctionOutput(Strict):
    status: Literal["completed", "in_progress", "incomplete"] | None = Field(
        default=None, exclude=True
    )
    id: str | None = Field(default=None, exclude=True)
    type: Literal["function_call_output"]
    call_id: str
    output: str

    @field_validator("output", mode="before")
    @classmethod
    def normalize_text_parts(cls, value: object) -> object:
        if isinstance(value, list) and 0 < len(value) <= 128:
            parts = [Text.model_validate(part) for part in value]
            return "\n".join(item.text for item in parts)
        return value


class Inference(Strict):
    model: str
    instructions: str = ""
    input: str | list[Message | FunctionCall | FunctionOutput]
    stream: Literal[True]
    store: Literal[False] = False
    tools: list[Function | Namespace] = Field(default_factory=list, max_length=128)
    # Client-side routing and telemetry must never reach a shared upstream.
    client_metadata: dict | None = Field(default=None, exclude=True)
    prompt_cache_key: str | None = Field(default=None, exclude=True)
    include: list[Literal["reasoning.encrypted_content"]] = Field(
        default_factory=list, exclude=True
    )
    reasoning: dict[Literal["effort", "summary"], str] | None = Field(default=None, exclude=True)
    tool_choice: Literal["auto", "none"] = "auto"
    parallel_tool_calls: bool = False
    max_output_tokens: int = Field(default=4096, gt=0, le=32768)


def _visible_event(event: dict, hidden: set[int]) -> bool:
    """Omit provider reasoning and keep streamed indices aligned with final output."""
    kind = event["type"]
    index = event.get("output_index")
    if kind in {"response.output_item.added", "response.output_item.done"}:
        private = event.get("item", {}).get("type") == "reasoning"
    elif kind in {"response.content_part.added", "response.content_part.done"}:
        private = event.get("part", {}).get("type") == "reasoning_text"
    else:
        private = kind in {"response.reasoning_text.delta", "response.reasoning_text.done"}
    if private:
        if type(index) is not int or index < 0:
            raise DomainError("provider_failed", 502)
        hidden.add(index)
        return False
    if index is not None:
        if type(index) is not int or index < 0 or index in hidden:
            raise DomainError("provider_failed", 502)
        event["output_index"] = index - sum(i < index for i in hidden)
    response = event.get("response")
    if isinstance(response, dict) and isinstance(response.get("output"), list):
        response["output"] = [
            item for item in response["output"] if item.get("type") != "reasoning"
        ]
    return True


class SandboxInference:
    def __init__(
        self,
        authority: SandboxAuthority,
        resolver: CodexProviderResolver,
        broker: ExecutionCredentialBroker,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.authority = authority
        self.resolver = resolver
        self.broker = broker
        self.transport = transport

    async def prepare(self, token: str, body: Inference) -> tuple[dict, CodexProviderPlan]:
        row = await self.authority.check(token, "model")
        async with asyncio.timeout(remaining(row)):
            plan = await self.resolver.resolve(
                row["tenant_id"], row["profile_id"], row["profile_version"], row["workspace_id"]
            )
            if not plan.credential_ref or body.model != plan.home_config.model:
                raise DomainError("model_denied", 403)
            row = await self.authority.check(token, "model", reserve=body.max_output_tokens)
            return row, plan

    async def stream(
        self, token: str, body: Inference, row: dict, plan: CodexProviderPlan
    ) -> AsyncIterator[bytes]:
        binding = {
            "run_id": row["run_id"],
            "tenant_id": row["tenant_id"],
            "engine_id": "codex",
            "protocol_id": "cli_exec",
            "workspace_id": row["workspace_id"],
        }
        scopes = ("inference",)
        async with asyncio.timeout(remaining(row)):
            issued = await self.broker.issue(
                credential_ref=plan.credential_ref,
                scopes=scopes,
                lease_epoch=row["runtime_epoch"],
                **binding,
            )
            credential = await self.broker.consume(
                token=issued.token, required_scopes=scopes, **binding
            )
            await self.authority.check(token, "model")
            started = time.monotonic()
            seen: set[str] = set()
            async with (
                httpx.AsyncClient(
                    transport=self.transport, trust_env=False, follow_redirects=False
                ) as client,
                client.stream(
                    "POST",
                    plan.home_config.base_url.rstrip("/") + "/responses",
                    json=body.model_dump(exclude_none=True),
                    headers={
                        "Authorization": "Bearer " + credential.secret,
                        "Accept": "text/event-stream",
                    },
                ) as response,
            ):
                if (
                    response.status_code != 200
                    or response.headers.get("content-type", "").split(";")[0] != "text/event-stream"
                ):
                    raise DomainError("provider_failed", 502)
                hidden: set[int] = set()
                size = 0
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    size += len(line)
                    if size > 8_000_000:
                        raise DomainError("stream_limit", 502)
                    event = json.loads(line[5:])
                    elapsed = round((time.monotonic() - started) * 1000)
                    if not _visible_event(event, hidden):
                        continue
                    kind = event["type"]
                    if kind not in {
                        "response.created",
                        "response.in_progress",
                        "response.output_item.added",
                        "response.content_part.added",
                        "response.output_text.delta",
                        "response.output_text.done",
                        "response.content_part.done",
                        "response.output_item.done",
                        "response.function_call_arguments.delta",
                        "response.function_call_arguments.done",
                        "response.completed",
                    }:
                        raise DomainError("provider_failed", 502)
                    if "response" in event:
                        data = event["response"]
                        if data.get("error"):
                            raise DomainError("provider_failed", 502)
                        event["response"] = {
                            k: data[k] for k in ("id", "status", "output", "usage") if k in data
                        }
                    encoded = json.dumps(event, ensure_ascii=False, allow_nan=False)
                    if credential.secret in encoded or token in encoded:
                        raise DomainError("unsafe_response", 502)
                    if kind == "response.completed":
                        usage = event["response"]["usage"]
                        counts = (usage["input_tokens"], usage["output_tokens"])
                        if any(type(n) is not int or n < 0 for n in counts):
                            raise DomainError("invalid_usage", 502)
                        await self.authority.meter(row, *counts)
                    await self.authority.check(token, "model")
                    if (
                        kind
                        in {"response.output_text.delta", "response.function_call_arguments.delta"}
                        and isinstance(event.get("delta"), str)
                        and event["delta"]
                    ):
                        keys = {"first_delta_ms"}
                        if kind == "response.output_text.delta":
                            keys.add("first_text_ms")
                        if missing := keys - seen:
                            await self.authority.timing(row, dict.fromkeys(missing, elapsed))
                            seen.update(missing)
                    yield f"event: {kind}\ndata: {encoded}\n\n".encode()
                    if kind == "response.completed":
                        return
                raise DomainError("incomplete_stream", 502)
