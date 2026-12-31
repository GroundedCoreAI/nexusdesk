"""Per-execution branch identity across the adapter delivery queue."""

from contextvars import ContextVar
from uuid import UUID

branches: ContextVar[dict[UUID, int] | None] = ContextVar("event_branches", default=None)
branch: ContextVar[int | None] = ContextVar("step_branch", default=None)

current_round: ContextVar[int | None] = ContextVar("step_round", default=None)
deadline: ContextVar[float] = ContextVar("execution_deadline", default=float("inf"))
