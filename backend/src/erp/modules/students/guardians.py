"""Guardians and their links to students (FR-008 to FR-010).

One guardian can have several children, so a change of phone number shows for all of them.
"""

from collections.abc import Collection, Mapping, Sequence
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, or_, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.audit.public import changes
from erp.modules.students import describe, rules, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import Admission, Guardian, GuardianLink, Student
from erp.modules.students.visibility import Seen

DETAILS = ("phone", "other_phone", "email", "address", "occupation", "language")


def _cleaned(values: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Checked values, with phone numbers in one form and the searchable name."""
    for key in ("phone", "other_phone"):
        if values.get(key):
            number = rules.phone(values[key])
            if number is None:
                raise invalid(f"{prefix}{key}", "invalid_phone")
            values[key] = number
    if values.get("full_name"):
        values["search_name"] = rules.search_form(values["full_name"])
    return values


def new_guardian(ctx: Context, values: Mapping[str, Any], prefix: str = "") -> Guardian:
    row = Guardian(
        id=uuid7(),
        organization_id=ctx.organization.id,
        version=1,
        **dict.fromkeys(DETAILS),
    )
    for key, value in _cleaned(dict(values), prefix).items():
        setattr(row, key, value)
    ctx.db.add(row)
    ctx.db.flush()
    return row


def _values(row: Guardian, link: GuardianLink | None = None) -> dict[str, Any]:
    values = {"guardian": row.full_name, **{f: getattr(row, f) for f in DETAILS}}
    if link:
        for field in ("relationship", "is_main", "is_emergency"):
            values[field] = getattr(link, field)
    return values


def _children(ctx: Context, guardian_id: UUID) -> list[UUID]:
    query = select(GuardianLink.student_id).where(GuardianLink.guardian_id == guardian_id)
    return list(ctx.db.scalars(query))


def reachable(ctx: Context, guardian_id: UUID, field: str | None = None) -> Guardian:
    """A guardian of at least one child whose contacts the person may see and change."""
    row = ctx.db.scalars(select(Guardian).where(Guardian.id == guardian_id)).one_or_none()
    seen = visibility.many(ctx, _children(ctx, guardian_id)) if row else {}
    if row is None or not any(
        x.contacts and ctx.grants.allows("student.manage", x.scope) for x in seen.values()
    ):
        raise invalid(field, "unknown") if field else not_found()
    return row


def link(
    ctx: Context, seen: Seen, guardian: Guardian, relationship: str, main: bool, emergency: bool
) -> GuardianLink:
    row = GuardianLink(
        id=uuid7(),
        organization_id=ctx.organization.id,
        student_id=seen.student.id,
        guardian_id=guardian.id,
        relationship=relationship,
        is_main=main,
        is_emergency=emergency,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    visibility.record(ctx, seen, "guardian.added", new=_values(guardian, row))
    return row


def check_wanted(wanted: Sequence[s.GuardianLinkInput]) -> int:
    """Refuse unclear requests. Returns the position of the main contact."""
    for i, item in enumerate(wanted):
        if (item.guardian_id is None) == (item.guardian is None):
            raise invalid(f"guardians.{i}.guardian", "required")
    main = [i for i, item in enumerate(wanted) if item.is_main]
    if len(main) > 1:
        raise invalid("guardians", "one_main_contact")
    known = [i.guardian_id for i in wanted if i.guardian_id]
    if len(set(known)) != len(known):
        raise invalid("guardians", "listed_twice")
    return main[0] if main else 0


def add_all(ctx: Context, seen: Seen, wanted: Sequence[s.GuardianLinkInput]) -> None:
    """The guardians of a new student."""
    main = check_wanted(wanted)
    for i, item in enumerate(wanted):
        prefix = f"guardians.{i}.guardian"
        if item.guardian_id:
            guardian = reachable(ctx, item.guardian_id, prefix)
        else:
            assert item.guardian is not None  # noqa: S101  proved by check_wanted
            guardian = new_guardian(ctx, item.guardian.model_dump(), f"{prefix}.")
        link(ctx, seen, guardian, item.relationship, i == main, bool(item.is_emergency))


def search(ctx: Context, body: s.GuardianSearch) -> Any:
    """Guardians of children in the person's scope, for a brother or sister."""
    form, digits = rules.search_form(body.text), rules.digits(body.text)
    match = [Guardian.search_name.like(rules.like(form), escape="\\")]
    if len(digits) >= 4:
        match.append(Guardian.phone.like(f"%{digits}%"))
    allowed = visibility.query(ctx).where(
        Admission.latest, visibility.covered(ctx, "student.view_contacts")
    )
    if body.school_id:
        allowed = allowed.where(Admission.school_id == body.school_id)
    children = allowed.with_only_columns(Student.id)
    rows = ctx.db.scalars(
        select(Guardian)
        .where(
            or_(*match),
            Guardian.id.in_(
                select(GuardianLink.guardian_id).where(GuardianLink.student_id.in_(children))
            ),
        )
        .order_by(Guardian.search_name, Guardian.id)
        .limit(20)
    ).all()
    links = ctx.db.execute(
        select(GuardianLink.guardian_id, GuardianLink.student_id).where(
            GuardianLink.guardian_id.in_([g.id for g in rows])
        )
    ).all()
    seen = visibility.many(ctx, {student_id for _, student_id in links})
    return [
        {
            "guardian": g,
            "students": [
                {"id": sid, "full_name": seen[sid].name}
                for gid, sid in links
                if gid == g.id and sid in seen
            ],
        }
        for g in rows
    ]


def add(ctx: Context, student_id: UUID, body: s.GuardianLinkInput) -> Any:
    seen = visibility.change(ctx, student_id, "student.manage")
    if (body.guardian_id is None) == (body.guardian is None):
        raise invalid("guardian", "required")
    if body.guardian_id:
        guardian = reachable(ctx, body.guardian_id, "guardian_id")
    else:
        assert body.guardian is not None  # noqa: S101
        guardian = new_guardian(ctx, body.guardian.model_dump(), "guardian.")
    if body.is_main:
        _unset_main(ctx, student_id)
    row = link(ctx, seen, guardian, body.relationship, bool(body.is_main), bool(body.is_emergency))
    return _described(ctx, row, guardian)


def _described(ctx: Context, row: GuardianLink, guardian: Guardian) -> dict[str, Any]:
    return describe.guardian_link(row, guardian, len(_children(ctx, guardian.id)) - 1)


def _unset_main(ctx: Context, student_id: UUID) -> None:
    earlier = ctx.db.scalars(
        select(GuardianLink).where(GuardianLink.student_id == student_id, GuardianLink.is_main)
    ).one_or_none()
    if earlier:
        earlier.is_main = False
        earlier.version += 1
        ctx.db.flush()


def update(ctx: Context, guardian_id: UUID, body: s.GuardianUpdate) -> Any:
    row = reachable(ctx, guardian_id)
    children = visibility.many(ctx, _children(ctx, guardian_id)).values()
    seen = next(x for x in children if x.latest and ctx.grants.allows("student.manage", x.scope))
    visibility.change(ctx, seen.student.id, "student.manage")
    ctx.db.refresh(row, with_for_update=True)
    if row.version != body.version:
        raise conflict("changed")
    before = _values(row)
    values = s.given(body, "other_phone", "email", "address", "occupation", "language")
    for key, value in _cleaned(values).items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, _values(row))
    if new:
        name = {"guardian": row.full_name}
        for child in children:  # in the history of every child it affects
            visibility.record(ctx, child, "guardian.updated", old=old, new={**name, **new})
    return row


def _link(ctx: Context, link_id: UUID) -> tuple[Seen, GuardianLink, Guardian]:
    query = select(GuardianLink).where(GuardianLink.id == link_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    seen = visibility.change(ctx, row.student_id, "student.manage")
    if not seen.contacts:
        raise not_found()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return seen, row, ctx.db.get_one(Guardian, row.guardian_id)


def update_link(ctx: Context, link_id: UUID, body: s.GuardianLinkUpdate) -> Any:
    seen, row, guardian = _link(ctx, link_id)
    if row.version != body.version:
        raise conflict("changed")
    if body.is_main is False:
        raise invalid("is_main", "one_main_contact")
    before = _values(guardian, row)
    if body.is_main and not row.is_main:
        _unset_main(ctx, row.student_id)
    for key, value in s.given(body).items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, _values(guardian, row))
    if new:
        name = {"guardian": guardian.full_name}
        visibility.record(ctx, seen, "guardian.updated", old=old, new={**name, **new})
    return _described(ctx, row, guardian)


def remove(ctx: Context, link_id: UUID) -> None:
    seen, row, guardian = _link(ctx, link_id)
    if row.is_main:
        raise conflict("status_conflict")  # another main contact must be chosen first
    old = _values(guardian, row)
    ctx.db.delete(row)
    ctx.db.flush()
    delete_unused(ctx, [guardian.id])
    visibility.record(ctx, seen, "guardian.removed", old=old)


def delete_unused(ctx: Context, guardian_ids: Collection[UUID]) -> None:
    """Nobody's guardian any more, so there is no reason to keep the details."""
    used = select(func.count()).where(GuardianLink.guardian_id == Guardian.id).scalar_subquery()
    ctx.db.execute(delete(Guardian).where(Guardian.id.in_(guardian_ids), used == 0))
