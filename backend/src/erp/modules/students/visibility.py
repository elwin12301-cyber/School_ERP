"""Which students a person may see, and which of their details (FR-017 to FR-019, R1, R6).

Every list, search, record, photograph, document and download goes through this file.

A person reaches a student either because `student.view_all` covers the campus of the student's
latest admission there, or because they teach the student today. Holding neither shows nothing.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, false, or_, select, true
from sqlalchemy.orm import aliased

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.students.models import (
    Admission,
    ChosenSubject,
    Enrolment,
    Student,
    SubjectChoice,
)


@dataclass(frozen=True)
class Seen:
    """A student as one person may see them."""

    student: Student
    admission: Admission  # the latest one that this person reaches
    everyone: bool  # through student.view_all, not only through teaching
    birthday: bool
    personal: bool
    contacts: bool
    restricted: bool

    @property
    def latest(self) -> bool:
        """False when the student has since joined another school."""
        return self.admission.latest

    @property
    def name(self) -> str:
        kept = None if self.latest else self.admission.kept_name
        return kept or self.student.full_name

    @property
    def born_on(self) -> Any:
        return self.student.born_on if self.latest else self.admission.kept_born_on

    @property
    def gender(self) -> str:
        return self.student.gender if self.latest else self.admission.kept_gender or "not_stated"

    @property
    def scope(self) -> access.Scope:
        return access.campus(self.admission.school_id, self.admission.campus_id)


def covered(ctx: Context, code: str, row: Any = Admission) -> ColumnElement[bool]:
    """Admissions at the places where the person holds a permission."""
    scopes = ctx.grants.scopes(code)
    if access.ORGANIZATION in scopes:
        return true()
    schools = [s.school_id for s in scopes if s.type == "school"]
    campuses = [s.campus_id for s in scopes if s.type == "campus"]
    if not scopes:
        return false()
    return or_(row.school_id.in_(schools), row.campus_id.in_(campuses))


def _attending(ctx: Context, work: Iterable[academics.Work], column: Any) -> Any:
    """Enrolments today in the sections a person teaches, limited to those taking the subject."""
    now = academics.today(ctx)
    whole = {w.section_id for w in work if w.optional_subject is None}
    parts: list[ColumnElement[bool]] = [Enrolment.section_id.in_(whole)] if whole else []
    for item in work:
        if item.optional_subject is None or item.section_id in whole:
            continue
        combined = academics.combinations_with(ctx, item.optional_subject)
        takes = (
            select(SubjectChoice.student_id)
            .outerjoin(
                ChosenSubject,
                and_(
                    ChosenSubject.choice_id == SubjectChoice.id,
                    ChosenSubject.class_subject_id == item.optional_subject,
                ),
            )
            .where(
                SubjectChoice.year_class_id == Enrolment.year_class_id,
                or_(
                    ChosenSubject.choice_id.is_not(None),
                    SubjectChoice.combination_id.in_(combined),
                ),
            )
        )
        parts.append(and_(Enrolment.section_id == item.section_id, Enrolment.student_id.in_(takes)))
    if not parts:
        return None
    return column.in_(
        select(Enrolment.admission_id).where(
            Enrolment.starts_on <= now, Enrolment.ends_on >= now, or_(*parts)
        )
    )


def _reached(ctx: Context) -> ColumnElement[bool]:
    """Picks at most one admission of each student: the latest one that the person reaches."""
    scopes = ctx.grants.scopes("student.view_all")
    if access.ORGANIZATION in scopes:
        return Admission.latest.is_(True)
    work = academics.own_work(ctx)
    if not scopes:
        taught = _attending(ctx, work, Admission.id)
        return false() if taught is None else taught
    if len(scopes) == 1 and not work:
        return and_(Admission.latest_in_school.is_(True), covered(ctx, "student.view_all"))
    other = aliased(Admission)
    here = and_(other.latest_in_school, covered(ctx, "student.view_all", other))
    taught = _attending(ctx, work, other.id)
    best = (
        select(other.id)
        .where(
            other.student_id == Admission.student_id,
            here if taught is None else or_(here, taught),
        )
        .order_by(other.joined_on.desc())
        .limit(1)
        .correlate(Admission)
        .scalar_subquery()
    )
    return Admission.id == best


def query(ctx: Context) -> Any:
    """Students this person may see, each with the admission that they reach."""
    return (
        select(Student, Admission)
        .join(Admission, Admission.student_id == Student.id)
        .where(_reached(ctx))
    )


def rights(ctx: Context, rows: Collection[tuple[Student, Admission]]) -> list[Seen]:
    """What may be shown of each student."""
    now = academics.today(ctx)
    own = {w.section_id for w in academics.own_work(ctx) if w.class_teacher}
    in_own_class: set[UUID] = set()
    if own:
        in_own_class = set(
            ctx.db.scalars(
                select(Enrolment.admission_id).where(
                    Enrolment.section_id.in_(own),
                    Enrolment.starts_on <= now,
                    Enrolment.ends_on >= now,
                )
            )
        )
    result = []
    for student, admission in rows:
        scope = access.campus(admission.school_id, admission.campus_id)

        def may(code: str, scope: access.Scope = scope) -> bool:
            return ctx.grants.allows(code, scope)

        everyone = may("student.view_all")
        result.append(
            Seen(
                student=student,
                admission=admission,
                everyone=everyone,
                birthday=may("student.view_personal") or not everyone,
                personal=may("student.view_personal"),
                contacts=admission.latest
                and (may("student.view_contacts") or admission.id in in_own_class),
                restricted=may("student.view_restricted"),
            )
        )
    return result


def many(ctx: Context, student_ids: Collection[UUID]) -> dict[UUID, Seen]:
    """Those of the students that the person may see."""
    if not student_ids:
        return {}
    rows = ctx.db.execute(query(ctx).where(Student.id.in_(student_ids))).all()
    return {seen.student.id: seen for seen in rights(ctx, rows)}


def see(ctx: Context, student_id: UUID) -> Seen:
    found = many(ctx, [student_id]).get(student_id)
    if found is None:
        raise not_found()
    return found


def require_open(ctx: Context, school_id: UUID, campus_id: UUID) -> None:
    """Nothing changes at a suspended or inactive place."""
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    if campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")


def change(
    ctx: Context, student_id: UUID, code: str, *, own_history: bool = False, closed: bool = False
) -> Seen:
    """Before any change to a student. Two changes to one student wait for each other.

    A school the student has left for another one may correct only its own history. `closed`: also
    at a suspended school, for what protects the child.
    """
    seen = see(ctx, student_id)
    access.require(ctx.grants, code, seen.scope)
    if not closed:
        require_open(ctx, seen.admission.school_id, seen.admission.campus_id)
    ctx.db.flush()
    ctx.db.execute(select(Student.id).where(Student.id == student_id).with_for_update())
    ctx.db.expire_all()  # read again whatever was read before waiting
    seen = see(ctx, student_id)
    if not seen.latest and not own_history:
        raise conflict("status_conflict")
    return seen


def by_admission(ctx: Context, admission_id: UUID, code: str) -> tuple[Seen, Admission]:
    """An admission named in an address, at a place where the person may change it."""
    find = select(Admission).where(Admission.id == admission_id)
    row = ctx.db.scalars(find).one_or_none()
    if row is None:
        raise not_found()
    seen = see(ctx, row.student_id)
    scope = access.campus(row.school_id, row.campus_id)
    if not ctx.grants.allows("student.view_all", scope):
        raise not_found()
    access.require(ctx.grants, code, scope)
    require_open(ctx, row.school_id, row.campus_id)
    seen = change(ctx, row.student_id, code, own_history=True)
    return seen, ctx.db.scalars(find).one()


def campus_scope(ctx: Context, campus_id: UUID, code: str, field: str | None = None) -> UUID:
    """The school of a campus where the person may use `code`. Named in a request if `field`."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    scope = access.campus(school_id, campus_id) if school_id else None
    if school_id is None or scope is None or not ctx.grants.allows(code, scope):
        if scope and ctx.grants.allows("school.view", scope):
            raise access.denied(code, scope)
        raise invalid(field, "unknown") if field else not_found()
    require_open(ctx, school_id, campus_id)
    return school_id


def record(
    ctx: Context,
    seen: Seen,
    action: str,
    *,
    old: Any = None,
    new: Any = None,
    admission: Admission | None = None,
) -> None:
    """Every event about a student names the student, the school and the campus."""
    place = admission or seen.admission
    ctx.record(
        Event(
            action,
            "success",
            "student",
            seen.student.id,
            place.school_id,
            place.campus_id,
            old=old,
            new=new,
            person=seen.name,
        )
    )
