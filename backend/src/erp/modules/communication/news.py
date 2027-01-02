"""What a signed-in person is told: staff by their account, guardians through the portal.

Every answer is read from the access as it is now, so that withdrawn access ends at once.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.dialects.postgresql import array

from erp.core import clock, paging
from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.audit.public import Event
from erp.modules.communication import circulars, delivery
from erp.modules.communication.models import (
    WAYS,
    Circular,
    Preference,
    Recipient,
    Settings,
)
from erp.modules.organizations import public as organizations
from erp.modules.portal import public as portal

MONEY = ("fee_due", "fee_overdue")


def _mine(ctx: Context) -> ColumnElement[bool]:
    return Recipient.user_id == ctx.user.id


def _not_money(money: list[str]) -> list[ColumnElement[bool]]:
    """News about money is only for those who see the fees of that child."""
    found: list[ColumnElement[bool]] = [Circular.event.is_(None), Circular.event.not_in(MONEY)]
    if money:
        found.append(Recipient.student_ids.has_any(array(money)))
    return found


def _family(ctx: Context) -> ColumnElement[bool]:
    """Notices about children the guardian may be told about, and no others."""
    found: dict[UUID, tuple[list[str], list[str]]] = {}
    for child in portal.children(ctx):
        every, money = found.setdefault(child.guardian_id, ([], []))
        every.append(str(child.student_id))
        if child.fees:
            money.append(str(child.student_id))
    parts = [
        and_(
            Recipient.guardian_id == guardian,
            Recipient.student_ids.has_any(array(every)),
            or_(*_not_money(money)),
        )
        for guardian, (every, money) in found.items()
    ]
    return or_(False, *parts)


def _query(who: ColumnElement[bool]) -> Any:
    return (
        select(Circular, Recipient)
        .join(Recipient, Recipient.circular_id == Circular.id)
        .join(Settings, Settings.school_id == Circular.school_id)
        .where(who, Settings.enabled, Circular.status == "sent")
    )


def _views(ctx: Context, rows: list[tuple[Circular, Recipient]]) -> list[dict[str, Any]]:
    said = circulars.texts(ctx, [c.id for c, _ in rows])
    schools = organizations.hierarchy(ctx.db).school_names
    items = []
    for row, person in rows:
        text = delivery.pick(said[row.id], ctx.user.language, ctx.organization.default_language)
        items.append(
            {
                "id": row.id,
                "kind": row.kind,
                "title": text.title,
                "body": text.body,
                "at": row.sent_at,
                "from_school": schools.get(row.school_id, ""),
                "has_file": bool(row.file_key),
                "answer_wanted": row.answer_wanted,
                "answer": person.answer,
                "seen": person.seen_at is not None,
            }
        )
    return items


def _listing(ctx: Context, who: ColumnElement[bool], cursor: str | None) -> dict[str, Any]:
    query = _query(who).with_only_columns(Circular)
    rows, cursor = paging.page(ctx.db, query, Circular.id, cursor, 20)
    people = {
        r.circular_id: r
        for r in ctx.db.scalars(
            select(Recipient)
            .join(Circular, Circular.id == Recipient.circular_id)
            .where(who, Circular.id.in_([c.id for c in rows]))
        )
    }
    return {"items": _views(ctx, [(c, people[c.id]) for c in rows]), "next_cursor": cursor}


def _one(ctx: Context, who: ColumnElement[bool], circular_id: UUID) -> tuple[Circular, Recipient]:
    found = ctx.db.execute(_query(who).where(Circular.id == circular_id)).first()
    if found is None:
        raise not_found()
    return found[0], found[1]


def _seen(ctx: Context, who: ColumnElement[bool], circular_id: UUID) -> dict[str, Any]:
    row, person = _one(ctx, who, circular_id)
    person.seen_at = person.seen_at or clock.now()
    ctx.db.flush()
    return _views(ctx, [(row, person)])[0]


def _answer(
    ctx: Context, who: ColumnElement[bool], circular_id: UUID, answer: bool
) -> dict[str, Any]:
    row, person = _one(ctx, who, circular_id)
    if not row.answer_wanted:
        raise invalid("answer", "not_asked")
    person.answer, person.answered_at = answer, clock.now()
    person.seen_at = person.seen_at or clock.now()
    ctx.db.flush()
    return _views(ctx, [(row, person)])[0]


def mine(ctx: Context, cursor: str | None) -> dict[str, Any]:
    return _listing(ctx, _mine(ctx), cursor)


def see_mine(ctx: Context, circular_id: UUID) -> dict[str, Any]:
    return _seen(ctx, _mine(ctx), circular_id)


def answer_mine(ctx: Context, circular_id: UUID, answer: bool) -> dict[str, Any]:
    return _answer(ctx, _mine(ctx), circular_id, answer)


def my_file(ctx: Context, circular_id: UUID) -> tuple[bytes, str, str]:
    return circulars.file(ctx, _one(ctx, _mine(ctx), circular_id)[0])


def family(ctx: Context, cursor: str | None) -> dict[str, Any]:
    return _listing(ctx, _family(ctx), cursor)


def see_family(ctx: Context, circular_id: UUID) -> dict[str, Any]:
    return _seen(ctx, _family(ctx), circular_id)


def answer_family(ctx: Context, circular_id: UUID, answer: bool) -> dict[str, Any]:
    return _answer(ctx, _family(ctx), circular_id, answer)


def family_file(ctx: Context, circular_id: UUID) -> tuple[bytes, str, str]:
    return circulars.file(ctx, _one(ctx, _family(ctx), circular_id)[0])


# What a person receives (FR-014). Email is allowed until refused, phone ways until agreed.


def shown(ctx: Context, guardians: set[UUID], users: set[UUID]) -> dict[str, Any]:
    said = delivery.preferences(ctx.db, guardians, users)
    items = []
    for way in WAYS:
        answers = [v for (_, w), v in said.items() if w == way]
        items.append({"way": way, "allowed": all(answers) if answers else way == "email"})
    return {"items": items}


def set_preference(
    ctx: Context, way: str, allowed: bool, *, guardian: UUID | None, user: UUID | None
) -> None:
    column, value = (Preference.guardian_id, guardian) if guardian else (Preference.user_id, user)
    query = select(Preference).where(column == value, Preference.way == way)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        row = Preference(
            organization_id=ctx.organization.id, guardian_id=guardian, user_id=user, way=way
        )
        ctx.db.add(row)
    row.allowed, row.agreed_at, row.set_by = allowed, clock.now(), ctx.user.id
    ctx.db.flush()
    ctx.record(
        Event(
            "comm_preference.set",
            target_type="guardian" if guardian else "user",
            target_id=guardian or user,
            new={"way": way, "allowed": allowed},
        )
    )


def my_preferences(ctx: Context) -> dict[str, Any]:
    return shown(ctx, set(), {ctx.user.id})


def save_mine(ctx: Context, way: str, allowed: bool) -> dict[str, Any]:
    set_preference(ctx, way, allowed, guardian=None, user=ctx.user.id)
    return my_preferences(ctx)


def _guardians(ctx: Context) -> set[UUID]:
    found = {c.guardian_id for c in portal.children(ctx)}
    if not found:
        raise not_found()
    return found


def family_preferences(ctx: Context) -> dict[str, Any]:
    return shown(ctx, _guardians(ctx), set())


def save_family(ctx: Context, way: str, allowed: bool) -> dict[str, Any]:
    for guardian in _guardians(ctx):
        set_preference(ctx, way, allowed, guardian=guardian, user=None)
    return family_preferences(ctx)
