"""What a guardian sees and may do (Stories 2, 3 and 6)."""

from collections.abc import Collection
from typing import Any
from uuid import UUID

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.attendance import public as attendance
from erp.modules.exams import public as exams
from erp.modules.fees import public as fees
from erp.modules.portal import notices, reach
from erp.modules.portal import schemas as s
from erp.modules.students import public as students
from erp.modules.students.public import Child


def _described(ctx: Context, found: Collection[Child]) -> list[dict[str, Any]]:
    places = students.place_of(ctx, [c.seen for c in found])
    return [
        {
            "student_id": c.student_id,
            "full_name": c.name,
            "school_name": ctx.grants.hierarchy.school_names[c.school_id],
            "class_name": place.class_name if (place := places.get(c.student_id)) else None,
            "section_name": place.name if place else None,
            "photo": bool(c.photo),
            "fees": c.fees,
            "access_until": reach.until(c.last_day),
        }
        for c in found
    ]


def home(ctx: Context) -> Any:
    found = reach.children(ctx)
    unread = notices.unread(ctx, {c.school_id for c in found})
    return {
        "full_name": ctx.user.full_name,
        "children": _described(ctx, found),
        "notices": [notices.described(n.school_id, n) for n in unread],
    }


def read_notice(ctx: Context, body: s.NoticeReading) -> None:
    notices.record_reading(ctx, {c.school_id for c in reach.children(ctx)}, body)


def overview(ctx: Context, student_id: UUID) -> Any:
    child, now = reach.child(ctx, student_id), academics.today(ctx)
    results, papers = exams.cards(ctx, child), exams.papers(ctx, child)
    account = fees.account_of(ctx, child) if child.fees else None
    return {
        "child": _described(ctx, [child])[0],
        "today": attendance.on_day(ctx, child, now),
        "attendance_percent": attendance.of_year(ctx, child, now)["percent"],
        "newest_result": results[0] if results else None,
        "next_paper": papers[0] if papers else None,
        "due": account["open"] if account else None,
        "overdue": sum(d["open"] for d in account["dues"] if d["overdue"]) if account else None,
        "leave_waiting": attendance.waiting(ctx, child),
    }


def photo(ctx: Context, student_id: UUID) -> bytes:
    return students.photograph(ctx, reach.child(ctx, student_id))


def month(ctx: Context, student_id: UUID, wanted: str | None) -> Any:
    return attendance.of_month(ctx, reach.child(ctx, student_id), wanted)


def results(ctx: Context, student_id: UUID) -> Any:
    return exams.cards(ctx, reach.child(ctx, student_id))


def card(ctx: Context, student_id: UUID, report_card_id: UUID) -> Any:
    return exams.card(ctx, reach.child(ctx, student_id), report_card_id)


def card_file(ctx: Context, student_id: UUID, report_card_id: UUID) -> bytes:
    return exams.card_as_file(ctx, reach.child(ctx, student_id), report_card_id)


def papers(ctx: Context, student_id: UUID) -> Any:
    return exams.papers(ctx, reach.child(ctx, student_id))


def leave(ctx: Context, student_id: UUID) -> Any:
    return attendance.of_child(ctx, reach.child(ctx, student_id))


def ask_leave(ctx: Context, student_id: UUID, key: str, body: s.FamilyLeaveCreate) -> Any:
    child = reach.child(ctx, student_id)
    return attendance.ask(ctx, child, key, body.first_day, body.last_day, body.kind, body.note)


def withdraw_leave(ctx: Context, student_id: UUID, leave_request_id: UUID) -> Any:
    return attendance.withdraw(ctx, reach.child(ctx, student_id), leave_request_id)
