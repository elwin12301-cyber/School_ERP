"""Lets later modules answer questions about academic setup, which knows nothing of them (R5).

`academics` must not depend on the modules that use it, but a change here can affect their records.
"""

from datetime import date
from typing import Protocol
from uuid import UUID

from erp.core.request_context import Context


class Answers(Protocol):
    def students_using(self, ctx: Context, kind: str, item_id: UUID) -> int:
        """How many students use a `class_subject`, `combination` or `section`."""

    def undecided(self, ctx: Context, closing: UUID, following: UUID, last_day: date) -> int:
        """Students of the closing year who neither continue nor leave."""

    def dates_changed(self, ctx: Context, year_id: UUID, old: tuple[date, date]) -> None:
        """Adjust to new dates of a year, or refuse them."""

    def became_current(self, ctx: Context, year_id: UUID) -> None: ...

    def year_deleted(self, ctx: Context, year_id: UUID) -> None:
        """Delete what only prepared a planned year."""


_registered: list[Answers] = []


def register(answers: Answers) -> None:
    _registered.append(answers)


def students_using(ctx: Context, kind: str, item_id: UUID) -> int:
    return sum(a.students_using(ctx, kind, item_id) for a in _registered)


def undecided(ctx: Context, closing: UUID, following: UUID, last_day: date) -> int:
    return sum(a.undecided(ctx, closing, following, last_day) for a in _registered)


def dates_changed(ctx: Context, year_id: UUID, old: tuple[date, date]) -> None:
    for answers in _registered:
        answers.dates_changed(ctx, year_id, old)


def became_current(ctx: Context, year_id: UUID) -> None:
    for answers in _registered:
        answers.became_current(ctx, year_id)


def year_deleted(ctx: Context, year_id: UUID) -> None:
    for answers in _registered:
        answers.year_deleted(ctx, year_id)
