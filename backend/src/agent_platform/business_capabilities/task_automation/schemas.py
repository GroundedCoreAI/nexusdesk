"""UTC elapsed intervals and civil-time plans with persisted UTC cursors."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from agent_platform.business_capabilities.agent_config.teams import Assignment

from .cron import local_instant, parse_cron


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Schedule(Input):
    kind: Literal["manual", "once", "daily", "weekly", "monthly", "accepted", "interval", "cron"]
    interval_minutes: int | None = Field(default=None, strict=True, ge=1, le=525600)
    cron: str | None = Field(default=None, min_length=1, max_length=128)
    timezone: str = Field(default="UTC", max_length=100)
    at: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    on: date | None = None
    weekdays: list[int] = Field(default_factory=list, max_length=7)
    day: int | None = Field(default=None, ge=1, le=31)

    @model_validator(mode="after")
    def check(self) -> Self:
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("invalid_timezone") from exc
        if (
            (self.kind in {"once", "daily", "weekly", "monthly"}) != bool(self.at)
            or (self.kind == "interval") != (self.interval_minutes is not None)
            or (self.kind == "cron") != (self.cron is not None)
            or (self.kind == "once") != bool(self.on)
            or (self.kind == "monthly") != bool(self.day)
            or (self.kind == "weekly") != bool(self.weekdays)
            or not set(self.weekdays) <= set(range(1, 8))
            or len(set(self.weekdays)) != len(self.weekdays)
        ):
            raise ValueError("invalid_schedule")
        if self.cron:
            parse_cron(self.cron)
        if self.on and (not 1970 <= self.on.year <= 9998 or not self._instant(self.on)):
            raise ValueError("invalid_local_date")
        return self

    def _instant(self, local_day: date) -> datetime | None:
        zone = ZoneInfo(self.timezone)
        wall = datetime.combine(local_day, time.fromisoformat(self.at or "00:00"))
        return local_instant(wall, zone)

    @property
    def timed(self) -> bool:
        return self.kind not in {"manual", "accepted"}

    def upcoming(
        self, after: datetime, limit: int = 3, *, anchor: datetime | None = None
    ) -> list[datetime]:
        """Return strict future instants. A stored interval slot anchors delayed polls."""
        if limit <= 0 or not self.timed:
            return []
        after = after.astimezone(UTC)
        if self.interval_minutes is not None:
            period = timedelta(minutes=self.interval_minutes)
            origin = (anchor or after).astimezone(UTC)
            first = origin + period * max(0, (after - origin) // period + 1)
            return [first + period * i for i in range(limit)]
        if self.cron:
            return parse_cron(self.cron).upcoming(after, ZoneInfo(self.timezone), limit)
        if self.on:
            value = self._instant(self.on)
            return [value] if value and value > after else []
        start = after.astimezone(ZoneInfo(self.timezone)).date()
        result = []
        for delta in range(366):
            day = start + timedelta(days=delta)
            if self.weekdays and day.isoweekday() not in self.weekdays:
                continue
            if self.day and day.day != self.day:
                continue
            value = self._instant(day)
            if value and value > after:
                result.append(value)
                if len(result) == limit:
                    break
        return result


SessionPolicy = Literal["new_session", "existing_session", "dedicated_session"]


class Guardrails(Input):
    approval_mode: Literal["inherit", "each_run"] = "inherit"
    ends_at: AwareDatetime | None = None
    max_runs: int | None = Field(default=None, strict=True, ge=1, le=1000000)
    max_consecutive_failures: int | None = Field(default=None, strict=True, ge=1, le=100)
    run_timeout_seconds: int | None = Field(default=None, strict=True, ge=1, le=86400)
    token_budget: int | None = Field(default=None, strict=True, ge=1, le=10**12)
    cost_budget_cny: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=8)
    allowed_tools: list[str] | None = Field(default=None, max_length=30)
    allowed_knowledge_base_ids: list[UUID] | None = Field(default=None, max_length=30)
    allowed_skill_ids: list[UUID] | None = Field(default=None, max_length=10)


class Plan(Input):
    guardrails: Guardrails = Field(default_factory=Guardrails)
    busy_policy: Literal["queue", "skip", "coalesce", "parallel"] | None = None
    session_policy: SessionPolicy = "new_session"
    conversation_id: UUID | None = None
    team_id: UUID | None = None
    agent_id: UUID | None = None
    mode: Literal["single", "serial", "parallel"] = "single"
    assignments: list[Assignment] = Field(default_factory=list, max_length=10)
    name: str = Field(min_length=1, max_length=120)
    instruction: str = Field(min_length=1, max_length=4000)
    schedule: Schedule
    timeout_minutes: int | None = Field(default=None, ge=1, le=1440)

    @model_validator(mode="after")
    def target(self) -> Self:
        if (self.team_id is None) == (self.agent_id is None):
            raise ValueError("exactly_one_automation_target")
        if self.busy_policy == "parallel" and (
            self.guardrails.token_budget or self.guardrails.cost_budget_cny
        ):
            raise ValueError("budget_requires_serial_admission")
        if self.busy_policy == "parallel" and self.session_policy != "new_session":
            raise ValueError("parallel_requires_new_session")
        if (self.session_policy == "existing_session") != (self.conversation_id is not None):
            raise ValueError("invalid_session_binding")
        if self.team_id and self.session_policy != "new_session":
            raise ValueError("team_requires_new_session")
        if self.agent_id and (
            self.schedule.kind == "accepted"
            or self.mode != "single"
            or self.timeout_minutes is not None
        ):
            raise ValueError("invalid_employee_plan")
        ids = {step.agent_id for step in self.assignments}
        if (self.mode == "single") != (not ids) or len(ids) != len(self.assignments):
            raise ValueError("invalid_team_assignments")
        return self


class Revision(Input):
    revision: int = Field(ge=1)


class Replace(Revision):
    plan: Plan


class Transition(Revision):
    action: Literal["enable", "pause", "archive"]


class RunNow(Revision):
    request_id: UUID


class Approval(Revision):
    decision: Literal["approve", "reject"]
