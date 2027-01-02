"""Turning the feature on for a school, and how it counts."""

from typing import Any
from uuid import UUID

from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.audit.public import Event, changes
from erp.modules.hr import reach
from erp.modules.hr import schemas as s

FIELDS = (
    "enabled",
    "leave_year_month",
    "number_prefix",
    "next_number",
    "teaching_offs",
    "other_offs",
    "day_basis",
)


def check_version(row: Any, version: int) -> None:
    if row.version != version:
        raise conflict("changed")
    row.version += 1


def view(ctx: Context, school_id: UUID) -> object:
    reach.view_school(ctx, school_id)
    return reach.settings(ctx, school_id)


def save(ctx: Context, school_id: UUID, body: s.SettingsSave) -> object:
    reach.change_school(ctx, school_id, "hr.setup")
    reach.lock(ctx, school_id)
    row = reach.settings(ctx, school_id)
    before = {f: getattr(row, f) for f in FIELDS}
    check_version(row, body.version)
    for key, value in s.given(body).items():
        setattr(row, key, value)
    ctx.db.add(row)
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in FIELDS})
    if new:
        ctx.record(
            Event(
                "hr_settings.updated", "success", "school", school_id, school_id,
                old=old, new=new,
            )
        )  # fmt: skip
    return row
