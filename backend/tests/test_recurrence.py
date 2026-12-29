"""T9 schedule contract. All expected instants are UTC."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from agent_platform.business_capabilities.task_automation.schemas import Schedule


def test_interval_retains_phase_and_skips_missed_slots():
    schedule = Schedule(kind="interval", interval_minutes=30, timezone="Asia/Shanghai")
    origin = datetime(2026, 12, 29, 0, 3, 45, 100, tzinfo=UTC)
    step = timedelta(minutes=30)
    expected = [origin + i * step for i in (1, 2, 3)]
    assert schedule.upcoming(origin) == expected
    assert schedule.upcoming(origin + timedelta(seconds=17), 1, anchor=origin) == expected[:1]
    assert schedule.upcoming(expected[1], 1, anchor=origin) == expected[2:]
    late = origin + timedelta(days=800, minutes=61)
    assert schedule.upcoming(late, 1, anchor=origin) == [late + timedelta(minutes=29)]
    assert schedule.upcoming(late, 1) == [late + step]


def test_interval_is_elapsed_even_when_wall_clock_repeats():
    zone = ZoneInfo("America/New_York")
    schedule = Schedule(kind="interval", interval_minutes=60, timezone=zone.key)
    start = datetime(2026, 11, 1, 0, 30, tzinfo=zone)
    first, second, third = schedule.upcoming(start)
    assert (first.hour, second.hour, third.hour) == (5, 6, 7)
    assert first.astimezone(zone).hour == second.astimezone(zone).hour == 1


def test_workdays_and_lists():
    schedule = Schedule(kind="cron", cron="0,30 9-13/2 * jan,dec mon-fri", timezone="Asia/Shanghai")
    assert schedule.upcoming(datetime(2026, 1, 2, 5, 30, tzinfo=UTC)) == [
        datetime(2026, 1, 5, 1, 0, tzinfo=UTC),
        datetime(2026, 1, 5, 1, 30, tzinfo=UTC),
        datetime(2026, 1, 5, 3, 0, tzinfo=UTC),
    ]
    every = Schedule(kind="cron", cron="*/15 * * * *")
    start = datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC)
    assert every.upcoming(start) == [datetime(2027, 1, 1, 0, m, tzinfo=UTC) for m in (0, 15, 30)]


def test_sunday_alias_and_union():
    after = datetime(2026, 1, 1, tzinfo=UTC)
    for day in ("SUN", "0", "7"):
        rule = Schedule(kind="cron", cron=f"0 0 5 * {day}")
        assert [x.day for x in rule.upcoming(after)] == [4, 5, 11]


def test_wildcard_steps_still_respect_weekday_filter():
    start = datetime(2026, 1, 2, 10, tzinfo=UTC)
    rule = Schedule(kind="cron", cron="0 9 */1 * MON-FRI")
    assert [d.day for d in rule.upcoming(start)] == [5, 6, 7]
    weekend = Schedule(kind="cron", cron="0 9 * * SAT-SUN")
    assert [d.day for d in weekend.upcoming(start)] == [3, 4, 10]


def test_leap_days_across_century():
    rule = Schedule(kind="cron", cron="0 0 29 FEB *")
    assert [x.year for x in rule.upcoming(datetime(2096, 3, 1, tzinfo=UTC))] == [2104, 2108, 2112]


def test_cron_dst_gap_and_fold():
    zone = "America/New_York"
    gap = Schedule(kind="cron", cron="30 2 * * *", timezone=zone)
    assert gap.upcoming(datetime(2026, 3, 8, tzinfo=UTC))[0] == datetime(
        2026, 3, 9, 6, 30, tzinfo=UTC
    )
    fold = Schedule(kind="cron", cron="30 1 * * *", timezone=zone)
    first = datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    following = datetime(2026, 11, 2, 6, 30, tzinfo=UTC)
    assert fold.upcoming(datetime(2026, 11, 1, tzinfo=UTC))[:2] == [first, following]
    assert fold.upcoming(first)[0] == following
    assert fold.upcoming(first + timedelta(minutes=41))[0] == following


@pytest.mark.parametrize(
    "expression",
    [
        "",
        "@hourly",
        "* * * *",
        "0 * * * * *",
        "60 * * * *",
        "0 24 * * *",
        "0 0 0 * *",
        "0 0 * 13 *",
        "0 0 * * 8",
        "0 0 30 FEB *",
        "0 1 31 4,6 *",
        "*/0 * * * *",
        "*/-1 * * * *",
        "* 23-2 * * *",
        "* * * * FRI-MON",
        "1,,3 * * * *",
        "0 0 * * MON#1",
        "* * * * ?",
        "0 2 L * *",
        "0 0 * * *\necho",
        "1 " * 68,
    ],
)
def test_invalid_cron(expression):
    with pytest.raises(ValidationError):
        Schedule(kind="cron", cron=expression)


@pytest.mark.parametrize("value", [False, True, 0, -1, 525601, 1.5, "60", None])
def test_invalid_interval(value):
    with pytest.raises(ValidationError):
        Schedule(kind="interval", interval_minutes=value)


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "interval", "interval_minutes": 15, "at": "10:00"},
        {"kind": "cron", "interval_minutes": 60, "cron": "0 0 * * *"},
        {"kind": "manual", "cron": "0 0 * * *"},
        {"kind": "weekly", "weekdays": [1], "at": "10:00", "interval_minutes": 30},
        {"kind": "cron", "cron": "0 * * * *", "timezone": "Invalid/Timezone"},
        {"kind": "cron"},
    ],
)
def test_reject_conflicting_fields(payload):
    with pytest.raises(ValidationError):
        Schedule.model_validate(payload)
