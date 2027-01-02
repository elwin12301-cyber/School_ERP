"""Students and staff as borrowers. No separate list of members is kept (FR-006)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.hr import public as hr
from erp.modules.students import public as students

Key = tuple[str, UUID]  # "student" or "staff", and the identifier


@dataclass(frozen=True)
class Borrower:
    key: Key
    name: str
    detail: str  # admission or employee number
    campus_id: UUID | None
    left: bool

    def shown(self) -> dict[str, Any]:
        kind, id_ = self.key
        return {
            "student_id": id_ if kind == "student" else None,
            "staff_id": id_ if kind == "staff" else None,
            "name": self.name,
            "detail": self.detail,
            "left": self.left,
        }


def key_of(row: Any) -> Key:
    return ("student", row.student_id) if row.student_id else ("staff", row.staff_id)


def columns(key: Key) -> dict[str, UUID | None]:
    kind, id_ = key
    return {
        "student_id": id_ if kind == "student" else None,
        "staff_id": id_ if kind == "staff" else None,
    }


def asked(student_id: UUID | None, staff_id: UUID | None) -> Key:
    if (student_id is None) == (staff_id is None):
        raise invalid("student_id", "one_borrower")
    return ("student", student_id) if student_id else ("staff", staff_id)  # type: ignore[return-value]


def load(ctx: Context, school_id: UUID, keys: Iterable[Key]) -> dict[Key, Borrower]:
    wanted = set(keys)
    today: date = academics.today(ctx)
    found: dict[Key, Borrower] = {}
    pupils = {i for kind, i in wanted if kind == "student"}
    for id_, who in students.readers(ctx, school_id, today, ids=pupils).items():
        key = ("student", id_)
        found[key] = Borrower(key, who.name, who.number, who.campus_id, not who.here)
    workers = {i for kind, i in wanted if kind == "staff"}
    for member in hr.readers(ctx, school_id, ids=workers):
        key = ("staff", member.staff_id)
        found[key] = Borrower(key, member.name, member.number, member.campus_id, member.left)
    return found


def search(ctx: Context, school_id: UUID, campus_id: UUID, text: str) -> list[Borrower]:
    today = academics.today(ctx)
    form = students.search_form(text)
    if len(form) < 2:
        return []
    found = [
        Borrower(("student", id_), who.name, who.number, who.campus_id, False)
        for id_, who in students.readers(
            ctx, school_id, today, campus_id=campus_id, text=text
        ).items()
        if who.here
    ]
    found += [
        Borrower(("staff", m.staff_id), m.name, m.number, m.campus_id, False)
        for m in hr.readers(ctx, school_id, campus_id=campus_id, text=text)
        if not m.left
    ]
    return sorted(found, key=lambda b: b.name.lower())[:30]
