"""Bounded five-field cron in local civil time. No shell, commands or seconds."""

from bisect import bisect_left
from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from functools import lru_cache
from zoneinfo import ZoneInfo

_MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_WEEKDAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]


def _field(text: str, low: int, high: int, names: list[str] | None = None) -> list[int]:
    def number(token: str) -> int:
        if names and token in names:
            return names.index(token) + low
        if not token.isdigit() or len(token) > 2 or not low <= int(token) <= high:
            raise ValueError("invalid_cron_value")
        return int(token)

    values: set[int] = set()
    for item in text.split(","):
        span, slash, step = item.partition("/")
        if slash and (not step.isdigit() or len(step) > 2 or not 1 <= int(step) <= high - low + 1):
            raise ValueError("invalid_cron_step")
        if span == "*":
            start, end = low, high
        else:
            first, dash, last = span.partition("-")
            start = number(first)
            end = number(last) if dash else (high if slash else start)
            if names is _WEEKDAYS and last == "SUN" and start > 0:
                end = 7
            if start > end:
                raise ValueError("invalid_cron_range")
        values.update(range(start, end + 1, int(step) if slash else 1))
    return sorted(values)


def local_instant(wall: datetime, zone: ZoneInfo) -> datetime | None:
    """Skip nonexistent local times and keep only the first occurrence of a fold."""
    instant = wall.replace(tzinfo=zone, fold=0).astimezone(UTC)
    if instant.astimezone(zone).replace(tzinfo=None) == wall:
        return instant
    return None


@dataclass(frozen=True)
class Cron:
    months: tuple[int, ...]
    days: frozenset[int]
    weekdays: frozenset[int]
    either_day: bool
    times: tuple[time, ...]

    def _matches(self, day: date) -> bool:
        dom = day.day in self.days
        dow = day.isoweekday() % 7 in self.weekdays
        return (dom or dow) if self.either_day else (dom and dow)

    def upcoming(self, after: datetime, zone: ZoneInfo, limit: int) -> list[datetime]:
        local = after.astimezone(zone)
        start = local.date()
        result = []
        # Even across a skipped century leap year three Feb 29 slots fit in 32 years.
        for year in range(start.year, min(start.year + 33, 10000)):
            for month in self.months:
                if year == start.year and month < start.month:
                    continue
                for n in range(1, monthrange(year, month)[1] + 1):
                    day = date(year, month, n)
                    if day < start or not self._matches(day):
                        continue
                    index = bisect_left(self.times, local.time()) if day == start else 0
                    for i in range(index, len(self.times)):
                        instant = local_instant(datetime.combine(day, self.times[i]), zone)
                        if instant and instant > after:
                            result.append(instant)
                            if len(result) == limit:
                                return result
        return result


@lru_cache(maxsize=128)
def parse_cron(expression: str) -> Cron:
    fields = expression.upper().split()
    if not expression.isascii() or len(fields) != 5 or "\n" in expression or "\r" in expression:
        raise ValueError("invalid_cron_expression")
    minute, hour, dom, month, dow = fields
    minutes = _field(minute, 0, 59)
    hours = _field(hour, 0, 23)
    days = _field(dom, 1, 31)
    months = _field(month, 1, 12, _MONTHS)
    weekdays = _field(dow, 0, 7, _WEEKDAYS)
    # Vixie cron intersects day fields starting with a wildcard (including */n).
    # A literal day list plus a literal weekday list instead matches either.
    either_day = not dom.startswith("*") and not dow.startswith("*")
    if not either_day and not any(days[0] <= monthrange(2000, m)[1] for m in months):
        raise ValueError("impossible_cron_date")
    return Cron(
        tuple(months),
        frozenset(days),
        frozenset(d % 7 for d in weekdays),
        either_day,
        tuple(time(h, m) for h in hours for m in minutes),
    )
