"""What other modules may use from attendance."""

from collections.abc import Collection
from datetime import date
from uuid import UUID

from erp.core.request_context import Context
from erp.modules.academics.public import YearInfo
from erp.modules.attendance.reach import school_days
from erp.modules.attendance.reports import totals

__all__ = ["days_off", "totals"]


def days_off(
    ctx: Context,
    year: YearInfo,
    campus_ids: Collection[UUID],
    dates: Collection[tuple[UUID, date]],
) -> set[tuple[UUID, date]]:
    """Those dates of a class that are not school days at one of the campuses."""
    days = school_days(ctx, year)
    return {
        (class_id, on)
        for class_id, on in dates
        if any(not days.counts(on, campus_id, class_id) for campus_id in campus_ids)
    }
