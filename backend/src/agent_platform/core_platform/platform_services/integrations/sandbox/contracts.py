"""Portable boundary for the approved offline calculation."""

from collections.abc import Awaitable, Callable
from typing import Protocol
from uuid import UUID

Stage = Callable[[str, str | None], Awaitable[None]]


class CalculationClient(Protocol):
    deployment: str
    image: str

    async def execute(
        self, correlation: UUID, script: bytes, items: list[int], deadline: float, stage: Stage
    ) -> int: ...
    async def cancel(self, handle: str, correlation: UUID) -> None: ...
    async def inspect(self, handle: str | None, correlation: UUID) -> str: ...
