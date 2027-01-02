"""Who a circular is for, and whether the writer may send it there (FR-001, FR-003)."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any
from uuid import UUID

from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.communication import reach
from erp.modules.identity import public as identity
from erp.modules.portal import public as portal
from erp.modules.students import public as students
from erp.modules.transport import public as transport

WIDE = ("school", "campus", "staff")  # these need a second person


@dataclass
class Target:
    campus_ids: list[UUID] | None = None  # none means the whole school
    section_ids: list[UUID] | None = None
    student_ids: list[UUID] | None = None
    families: bool = True
    staff: bool = False

    @property
    def campus_id(self) -> UUID | None:
        """The one campus reached, if there is just one."""
        found = self.campus_ids
        return found[0] if found and len(found) == 1 else None


@dataclass
class Person:
    """One person to be told, with the ways to reach them."""

    guardian_id: UUID | None = None
    user_id: UUID | None = None
    application_id: UUID | None = None
    name: str = ""
    phone: str | None = None
    email: str | None = None
    language: str | None = None
    portal: bool = False
    student_ids: list[UUID] = field(default_factory=list)


def _sections(ctx: Context, school_id: UUID, wanted: list[UUID]) -> dict[UUID, SectionInfo]:
    found = academics.sections(ctx, set(wanted))
    if len(found) != len(set(wanted)) or any(s.school_id != school_id for s in found.values()):
        raise invalid("ids", "unknown")
    return found


def _of_classes(ctx: Context, school_id: UUID, class_ids: list[UUID]) -> list[UUID]:
    year = next((y for y in academics.years_of(ctx, school_id) if y.status == "current"), None)
    found: list[UUID] = []
    for class_id in set(class_ids):
        here = academics.section_ids(ctx, year.id, class_id) if year else {}
        if not here:
            raise invalid("ids", "unknown")
        found += [i for i, s in here.items() if s.active]
    return found


def _of_routes(ctx: Context, school_id: UUID, ids: list[UUID], strict: bool) -> Target:
    """The families of whoever rides these routes today. Never a teacher's own sections."""
    found = transport.routes(ctx, ids)
    if len(found) != len(set(ids)) or any(r.school_id != school_id for r in found.values()):
        raise invalid("ids", "unknown")
    today = academics.today(ctx)
    riders = transport.students_on(ctx, ids, today)
    contacts = students.family_contacts(ctx, school_id, today, student_ids=riders)
    if strict and not contacts:
        raise invalid("ids", "nobody")
    return Target(
        campus_ids=sorted({r.campus_id for r in found.values()}),
        student_ids=sorted({c.student_id for c in contacts}),
    )


def target(
    ctx: Context, school_id: UUID, audience: dict[str, Any], *, strict: bool = True
) -> Target:
    """What the words of an audience mean today. Permissions are checked by `allowed`.

    At sending time students who have left are passed over, not refused.
    """
    to = audience["to"]
    ids = [UUID(str(i)) for i in audience.get("ids", [])]
    staff_too = bool(audience.get("staff_too"))
    if to != "school" and to != "staff" and not ids:
        raise invalid("ids", "required")
    campuses = ctx.grants.hierarchy.campus_schools
    if to in ("campus", "staff") and any(campuses.get(i) != school_id for i in ids):
        raise invalid("ids", "unknown")
    if to == "school":
        return Target(staff=staff_too)
    if to == "campus":
        return Target(campus_ids=sorted(set(ids)), staff=staff_too)
    if to == "routes":
        return _of_routes(ctx, school_id, ids, strict)
    if to == "staff":
        return Target(campus_ids=sorted(set(ids)) or None, families=False, staff=True)
    if to == "students":
        found = students.family_contacts(ctx, school_id, academics.today(ctx), student_ids=set(ids))
        sections = _sections(ctx, school_id, [c.section_id for c in found])
        if strict and (not found or {c.student_id for c in found} != set(ids)):
            raise invalid("ids", "unknown")
        return Target(
            campus_ids=sorted({s.campus_id for s in sections.values()}),
            section_ids=sorted(sections),
            student_ids=sorted({c.student_id for c in found}),
        )
    wanted = _of_classes(ctx, school_id, ids) if to == "classes" else ids
    sections = _sections(ctx, school_id, wanted)
    return Target(
        campus_ids=sorted({s.campus_id for s in sections.values()}), section_ids=sorted(sections)
    )


def allowed(ctx: Context, school_id: UUID, aim: Target, *, alert: bool) -> None:
    """Whoever sends needs the right at every place reached."""
    places = [reach.scope(school_id, c) for c in aim.campus_ids] if aim.campus_ids else None
    places = places or [access.school(school_id)]
    everywhere = all(ctx.grants.allows("circular.send", p) for p in places)
    if not everywhere:
        own = reach.own_sections(ctx)
        teaching = (
            aim.section_ids is not None
            and set(aim.section_ids) <= own
            and all(ctx.grants.allows("circular.section", p) for p in places)
        )
        if not teaching:
            raise not_found()
    if alert:
        for place in places:
            access.require(ctx.grants, "circular.alert", place)


def _families(ctx: Context, school_id: UUID, aim: Target, on: date) -> list[Person]:
    found = students.family_contacts(
        ctx,
        school_id,
        on,
        campus_ids=aim.campus_ids,
        section_ids=aim.section_ids if aim.student_ids is None else None,
        student_ids=aim.student_ids,
    )
    accounts = portal.accounts(ctx, {c.guardian_id for c in found})
    users = identity.get_users(ctx.db, {a.user_id for a in accounts.values()})
    people: dict[UUID, Person] = {}
    for contact in found:
        person = people.setdefault(
            contact.guardian_id,
            Person(
                guardian_id=contact.guardian_id,
                name=contact.name,
                phone=contact.phone,
                email=contact.email,
                language=contact.language,
            ),
        )
        person.student_ids.append(contact.student_id)
        account = accounts.get((contact.guardian_id, contact.student_id))
        if account and (user := users.get(account.user_id)) and user.status == "active":
            person.portal = True
            person.language = person.language or user.language
            # An address the person proved themselves comes before one typed by the office.
            if user.email and user.email_verified:
                person.email = user.email
    return list(people.values())


def _staff(ctx: Context, school_id: UUID, campus_ids: list[UUID] | None) -> list[Person]:
    ids = access.members(ctx.db, school_id, campus_ids)
    return [
        Person(
            user_id=user.id,
            name=user.full_name,
            email=user.email if user.email_verified else None,
            language=user.language,
            portal=True,
        )
        for user in identity.get_users(ctx.db, ids).values()
        if user.status == "active" and user.kind == "staff"
    ]


def people(ctx: Context, school_id: UUID, aim: Target) -> list[Person]:
    found = _families(ctx, school_id, aim, academics.today(ctx)) if aim.families else []
    if aim.staff:
        found += _staff(ctx, school_id, aim.campus_ids)
    return found
