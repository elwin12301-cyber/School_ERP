"""Rules about school days, the time limit and percentages. No database access."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from uuid import UUID

# Attended days, counted in halves so that no fraction is ever rounded (research R9).
HALVES = {"present": 2, "late": 2, "half_day": 1, "absent": 0, "leave": 0}


@dataclass(frozen=True)
class Entry:
    """A holiday or an extra working day."""

    kind: str
    name: str
    starts_on: date
    ends_on: date
    campus_id: UUID | None = None
    class_ids: frozenset[UUID] = frozenset()

    def applies(self, on: date, campus_id: UUID, class_id: UUID) -> bool:
        return (
            self.starts_on <= on <= self.ends_on
            and self.campus_id in (None, campus_id)
            and (not self.class_ids or class_id in self.class_ids)
        )


@dataclass(frozen=True)
class SchoolDays:
    """What decides whether a date is a school day in one year."""

    starts_on: date
    ends_on: date
    weekly: Mapping[int, frozenset[int]] = field(default_factory=dict)  # weekday: weeks, or all
    entries: tuple[Entry, ...] = ()

    def kind(self, on: date, campus_id: UUID, class_id: UUID) -> tuple[str, str | None]:
        """school_day, weekly_off, holiday or outside_year, and the name of an entry."""
        if not self.starts_on <= on <= self.ends_on:
            return "outside_year", None
        found = [e for e in self.entries if e.applies(on, campus_id, class_id)]
        for entry in found:
            if entry.kind == "working_day":  # wins over everything else
                return "school_day", entry.name
        for entry in found:
            return "holiday", entry.name
        weeks = self.weekly.get(on.isoweekday())
        if weeks is not None and (not weeks or (on.day - 1) // 7 + 1 in weeks):
            return "weekly_off", None
        return "school_day", None

    def counts(self, on: date, campus_id: UUID, class_id: UUID) -> bool:
        return self.kind(on, campus_id, class_id)[0] == "school_day"


def in_time(on: date, today: date, edit_days: int) -> bool:
    """Whether class teachers may still change the register of a day."""
    return today <= on + timedelta(days=edit_days)


def halves(statuses: Iterable[str]) -> tuple[int, int]:
    """Attended half days, and the number of days held."""
    found = list(statuses)
    return sum(HALVES[s] for s in found), len(found)


def percentage(attended_halves: int, held: int) -> float | None:
    """One decimal, rounded down: 74.96% must not look like 75%."""
    return None if held == 0 else attended_halves * 1000 // (2 * held) / 10


def below(attended_halves: int, held: int, limit: int) -> bool:
    return held > 0 and attended_halves * 100 < limit * 2 * held


def days_between(first: date, last: date) -> list[date]:
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def month_days(month: str) -> list[date]:
    year, number = (int(p) for p in month.split("-"))
    first = date(year, number, 1)
    following = date(year + number // 12, number % 12 + 1, 1)
    return days_between(first, following - timedelta(days=1))
