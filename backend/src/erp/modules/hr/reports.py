"""Who works where, what runs out soon, and the staff list as a spreadsheet (Story 6)."""

from collections import Counter
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select

from erp.adapters import spreadsheet
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.hr import leave, reach, records
from erp.modules.hr import schemas as s
from erp.modules.hr.models import Staff, StaffDocument
from erp.modules.organizations import public as organizations

SOON = timedelta(days=60)


def _working(ctx: Context, school_id: UUID, code: str) -> list[Staff]:
    """Those who have not left, at the campuses the permission reaches."""
    day = records.today(ctx)
    query = (
        select(Staff)
        .where(
            Staff.school_id == school_id,
            Staff.campus_id.in_(reach.campuses(ctx, school_id, code)),
            Staff.left_on.is_(None) | (Staff.left_on >= day),
        )
        .order_by(Staff.search_name, Staff.id)
    )
    return list(ctx.db.scalars(query))


def view(ctx: Context, school_id: UUID) -> s.Report:
    reach.view(ctx, school_id)
    staff = _working(ctx, school_id, "hr.view")
    names = organizations.campus_names(ctx.db, {p.campus_id for p in staff})
    seen = {
        p.id: p
        for p in staff
        if ctx.grants.allows("hr.document", access.campus(school_id, p.campus_id))
    }
    query = (
        select(StaffDocument)
        .where(
            StaffDocument.staff_id.in_(seen),
            StaffDocument.expires_on <= records.today(ctx) + SOON,
        )
        .order_by(StaffDocument.expires_on, StaffDocument.id)
    )
    return s.Report(
        by_type=_counts(p.employment_type for p in staff),
        by_campus=_counts(names[p.campus_id] for p in staff),
        expiring=[
            s.Expiring(
                staff_id=d.staff_id,
                full_name=seen[d.staff_id].full_name,
                kind=d.kind,
                expires_on=d.expires_on,
            )
            for d in ctx.db.scalars(query)
            if d.expires_on is not None
        ],
    )


def _counts(values: object) -> list[s.Count]:
    found = Counter(values)  # type: ignore[call-overload]
    return [s.Count(name=name, count=found[name]) for name in sorted(found)]


def download(ctx: Context, school_id: UUID) -> bytes:
    """The staff list with the leave each person has left. No salaries or identity numbers."""
    reach.view(ctx, school_id, "hr.export")
    staff = _working(ctx, school_id, "hr.export")
    names = organizations.campus_names(ctx.db, {p.campus_id for p in staff})
    balances = [{b.name: b.remaining / 100 for b in leave.balances(ctx, p).items} for p in staff]
    kinds = sorted({name for found in balances for name in found})
    headings = [
        "Employee number", "Name", "Campus", "Designation", "Department", "Employment",
        "Joined on", "Phone", *[f"{name}: days left" for name in kinds],
    ]  # fmt: skip
    rows = [
        [
            p.employee_number, p.full_name, names[p.campus_id], p.designation, p.department,
            p.employment_type, p.joined_on, p.phone, *[found.get(name) for name in kinds],
        ]
        for p, found in zip(staff, balances, strict=True)
    ]  # fmt: skip
    data = spreadsheet.write("Staff", headings, rows)
    ctx.record(
        Event(
            "hr_list.downloaded", "success", "school", school_id, school_id,
            new={"rows": len(rows)},
        )
    )  # fmt: skip
    return data
