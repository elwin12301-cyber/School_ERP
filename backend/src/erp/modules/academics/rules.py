"""Rules about dates, terms and the status of a year. No database access."""

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from erp.core.errors import AppError, conflict, invalid

MAX_MONTHS = 18

# Which statuses allow each change (data-model.md, "Status of a year").
ALLOWED = {
    "make_current": {"planned", "reopened"},
    "reopen": {"closed"},
    "close": {"reopened"},
    "delete": {"planned"},
    "edit": {"planned", "current", "reopened"},
}
# Renamed classes, subjects and boards reach only these years. Other years keep the earlier names.
FOLLOWS_NAMES = ("planned", "current")


@dataclass(frozen=True)
class Period:
    name: str
    starts_on: date
    ends_on: date

    def overlaps(self, other: Period) -> bool:
        return self.starts_on <= other.ends_on and other.starts_on <= self.ends_on


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def check_year(starts_on: date, ends_on: date) -> None:
    if ends_on <= starts_on:
        raise invalid("ends_on", "before_start")
    if ends_on >= add_months(starts_on, MAX_MONTHS):
        raise invalid("ends_on", "too_long")


def check_no_overlap(period: Period, others: Iterable[Period]) -> None:
    for other in others:
        if period.overlaps(other):
            raise conflict("dates_overlap", item=other.name)


def check_terms(starts_on: date, ends_on: date, terms: Iterable[Period]) -> None:
    earlier: list[Period] = []
    for term in terms:
        problem = None
        if term.ends_on <= term.starts_on:
            problem = "before_start"
        elif term.starts_on < starts_on or term.ends_on > ends_on:
            problem = "outside_year"
        elif any(term.name.lower() == other.name.lower() for other in earlier):
            problem = "same_name"
        if problem:
            raise AppError(422, "invalid", fields={"terms": problem, "item": term.name})
        check_no_overlap(term, earlier)
        earlier.append(term)


def term_on(terms: Iterable[tuple[UUID, date, date]], day: date) -> UUID | None:
    """The term on a day. Between terms there is none, and the system does not guess."""
    return next((id_ for id_, start, end in terms if start <= day <= end), None)


def check_status(change: str, status: str) -> None:
    if status not in ALLOWED[change]:
        raise conflict("year_closed" if change == "edit" else "status_conflict")
