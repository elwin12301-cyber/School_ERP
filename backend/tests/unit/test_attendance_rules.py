"""School days, the time limit and percentages (FR-006, FR-010, FR-020, SC-005)."""

from datetime import date
from uuid import uuid4

from erp.modules.attendance.rules import (
    Entry,
    SchoolDays,
    below,
    halves,
    in_time,
    month_days,
    percentage,
)

HERE, THERE, EIGHT, NINE = (uuid4() for _ in range(4))
FIRST, LAST = date(2026, 6, 1), date(2027, 3, 31)


def test_weekly_days_off_and_second_saturday():
    days = SchoolDays(FIRST, LAST, {7: frozenset(), 6: frozenset({2, 4})})
    expected = {
        date(2026, 6, 7): "weekly_off",
        date(2026, 6, 6): "school_day",
        date(2026, 6, 13): "weekly_off",
        date(2026, 6, 20): "school_day",
        date(2026, 6, 27): "weekly_off",
        date(2026, 6, 1): "school_day",
        date(2026, 5, 31): "outside_year",
        date(2027, 4, 1): "outside_year",
    }
    assert {d: days.kind(d, HERE, EIGHT)[0] for d in expected} == expected


def test_holidays_by_campus_and_class_and_working_days_win():
    day = date(2026, 8, 15)
    entries = (
        Entry("holiday", "Festival", day, day, HERE),
        Entry("holiday", "Trip", date(2026, 9, 1), date(2026, 9, 3), None, frozenset({EIGHT})),
        Entry("working_day", "Sports day", date(2026, 6, 7), date(2026, 6, 7)),
        Entry("working_day", "Rehearsal", day, day, HERE, frozenset({NINE})),
    )
    days = SchoolDays(FIRST, LAST, {7: frozenset()}, entries)
    assert days.kind(day, HERE, EIGHT) == ("holiday", "Festival")
    assert days.kind(day, THERE, EIGHT)[0] == "school_day"
    assert days.kind(day, HERE, NINE) == ("school_day", "Rehearsal")
    assert days.kind(date(2026, 9, 2), THERE, EIGHT)[0] == "holiday"
    assert days.kind(date(2026, 9, 2), THERE, NINE)[0] == "school_day"
    assert days.kind(date(2026, 6, 7), HERE, EIGHT) == ("school_day", "Sports day")


def test_the_time_limit_counts_calendar_days():
    day = date(2026, 6, 30)
    assert in_time(day, day, 0) and not in_time(day, date(2026, 7, 1), 0)
    assert in_time(day, date(2026, 7, 2), 2) and not in_time(day, date(2026, 7, 3), 2)


def test_percentages():
    assert halves(["present", "late", "half_day", "absent", "leave"]) == (5, 5)
    assert percentage(5, 5) == 50.0
    assert percentage(0, 0) is None
    assert percentage(2, 3) == 33.3
    # 1874 of 2500 days are 74.96%: below 75, and never shown as 75.0.
    assert percentage(2 * 1874, 2500) == 74.9 and below(2 * 1874, 2500, 75)
    assert percentage(2 * 3, 4) == 75.0 and not below(2 * 3, 4, 75)
    assert not below(0, 0, 75)


def test_months():
    assert len(month_days("2028-02")) == 29
    assert month_days("2026-12")[-1] == date(2026, 12, 31)
