"""Answers the questions that academic setup asks before it changes."""

from datetime import date
from uuid import UUID

from sqlalchemy import delete

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees.models import FeeAmount, FeeInstalment, FeePlan, OptionalFee


class FeeAnswers:
    def students_using(self, ctx: Context, kind: str, item_id: UUID) -> int:
        return 0  # charges keep a class or year from being deleted, by their references

    def undecided(self, ctx: Context, closing: UUID, following: UUID, last_day: date) -> int:
        return 0

    def dates_changed(self, ctx: Context, year_id: UUID, old: tuple[date, date]) -> None:
        """Due dates may lie outside the year, such as fees due before it begins."""

    def became_current(self, ctx: Context, year_id: UUID) -> None:
        """Dues of an earlier year stay with the student and can still be paid."""

    def year_deleted(self, ctx: Context, year_id: UUID) -> None:
        for table in (OptionalFee, FeeAmount, FeeInstalment, FeePlan):
            ctx.db.execute(delete(table).where(table.year_id == year_id))


academics.register(FeeAnswers())
