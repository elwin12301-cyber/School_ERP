"""Settings, fee heads, plans and kinds of concessions (Story 1)."""

from collections import defaultdict
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import YearInfo
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes
from erp.modules.fees import accounts
from erp.modules.fees import schemas as s
from erp.modules.fees.models import (
    ConcessionKind,
    FeeAmount,
    FeeEntry,
    FeeHead,
    FeeInstalment,
    FeePlan,
    FeeSettings,
    Receipt,
)
from erp.modules.fees.rules import raised


def _require(ctx: Context, school_id: UUID) -> None:
    accounts.require_school(ctx, school_id)
    access.require(ctx.grants, "fee.settings", access.school(school_id))
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def _record(
    ctx: Context, action: str, target: str, id_: UUID, school_id: UUID, old: Any, new: Any
) -> None:
    ctx.record(Event(action, "success", target, id_, school_id, old=old, new=new))


def number(row: FeeSettings, position: int) -> str:
    return f"{row.receipt_prefix}{position:06}"


def _described(row: FeeSettings) -> dict[str, Any]:
    rule = accounts.late_rule(row)
    return {
        "school_id": row.school_id,
        "receipt_prefix": row.receipt_prefix,
        "next_receipt": number(row, row.next_receipt),
        "cheque_return_charge": row.cheque_return_charge,
        "late_rule": {
            "days_of_grace": rule.grace,
            "per": rule.per,
            "amount": rule.amount,
            "maximum": rule.maximum,
        }
        if rule
        else None,
        "version": row.version,
    }


def view_settings(ctx: Context, school_id: UUID) -> Any:
    accounts.require_school(ctx, school_id)
    return _described(accounts.settings(ctx, school_id))


def update_settings(ctx: Context, school_id: UUID, body: s.FeeSettingsUpdate) -> Any:
    _require(ctx, school_id)
    academics.lock(ctx, school_id)
    row = accounts.settings(ctx, school_id)
    if row.version != body.version:
        raise conflict("changed")
    fields = ("receipt_prefix", "cheque_return_charge", "late_rule")
    before = {f: _described(row)[f] for f in fields}
    sent = body.model_fields_set
    if body.receipt_prefix is not None and body.receipt_prefix != row.receipt_prefix:
        if ctx.db.scalar(select(Receipt.id).where(Receipt.school_id == school_id).limit(1)):
            raise conflict("in_use")
        row.receipt_prefix = body.receipt_prefix
    if "cheque_return_charge" in sent:
        row.cheque_return_charge = body.cheque_return_charge
    if "late_rule" in sent:
        rule = body.late_rule
        row.late_grace = rule.days_of_grace if rule else None
        row.late_per = rule.per if rule else None
        row.late_amount = rule.amount if rule else None
        row.late_maximum = rule.maximum if rule else None
    row.version += 1
    ctx.db.add(row)
    ctx.db.flush()
    old, new = changes(before, {f: _described(row)[f] for f in fields})
    if new:
        _record(ctx, "fee_settings.updated", "school", school_id, school_id, old, new)
    return _described(row)


# Fee heads and kinds of concessions


def heads(ctx: Context, school_id: UUID) -> Any:
    accounts.require_school(ctx, school_id)
    query = select(FeeHead).where(FeeHead.school_id == school_id)
    return ctx.db.scalars(query.order_by(FeeHead.name)).all()


def kinds(ctx: Context, school_id: UUID) -> Any:
    accounts.require_school(ctx, school_id)
    query = select(ConcessionKind).where(ConcessionKind.school_id == school_id)
    return ctx.db.scalars(query.order_by(ConcessionKind.name)).all()


def _add(ctx: Context, table: Any, target: str, school_id: UUID, **values: Any) -> Any:
    _require(ctx, school_id)
    row = table(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        status="active",
        version=1,
        **values,
    )
    ctx.db.add(row)
    ctx.db.flush()
    new = {**values, "status": "active"}
    _record(ctx, f"{target}.created", target, row.id, school_id, None, new)
    return row


def _update(ctx: Context, table: Any, target: str, id_: UUID, body: Any) -> Any:
    row = ctx.db.scalars(select(table).where(table.id == id_).with_for_update()).one_or_none()
    if row is None:
        raise not_found()
    _require(ctx, row.school_id)
    if row.version != body.version:
        raise conflict("changed")
    before = {"name": row.name, "status": row.status}
    for key, value in s.given(body).items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, {"name": row.name, "status": row.status})
    if new:
        _record(ctx, f"{target}.updated", target, row.id, row.school_id, old, new)
    return row


def add_head(ctx: Context, school_id: UUID, body: s.FeeHeadCreate) -> Any:
    values = {"name": body.name, "applies_to": body.applies_to}
    return _add(ctx, FeeHead, "fee_head", school_id, **values)


def update_head(ctx: Context, fee_head_id: UUID, body: s.FeeHeadUpdate) -> Any:
    return _update(ctx, FeeHead, "fee_head", fee_head_id, body)


def add_kind(ctx: Context, school_id: UUID, body: s.ConcessionKindCreate) -> Any:
    return _add(ctx, ConcessionKind, "concession_kind", school_id, name=body.name)


def update_kind(ctx: Context, concession_kind_id: UUID, body: s.ConcessionKindUpdate) -> Any:
    return _update(ctx, ConcessionKind, "concession_kind", concession_kind_id, body)


# The plan of a year


def instalments(ctx: Context, year_id: UUID) -> list[FeeInstalment]:
    query = select(FeeInstalment).where(FeeInstalment.year_id == year_id)
    return list(ctx.db.scalars(query.order_by(FeeInstalment.due_on, FeeInstalment.name)))


def amounts(ctx: Context, year_id: UUID) -> list[FeeAmount]:
    return list(ctx.db.scalars(select(FeeAmount).where(FeeAmount.year_id == year_id)))


def view_plan(ctx: Context, year_id: UUID) -> Any:
    year = academics.find_year(ctx, year_id)
    accounts.require_school(ctx, year.school_id)
    return _plan(ctx, year)


def _plan(ctx: Context, year: YearInfo) -> dict[str, Any]:
    by_class: dict[UUID, list[FeeAmount]] = defaultdict(list)
    for row in amounts(ctx, year.id):
        by_class[row.class_id].append(row)
    entry = FeeEntry
    charged = {
        class_id: count
        for class_id, count in ctx.db.execute(
            select(entry.class_id, func.count(entry.student_id.distinct()))
            .where(entry.year_id == year.id, entry.kind == "charge")
            .group_by(entry.class_id)
        )
    }
    version = ctx.db.scalar(select(FeePlan.version).where(FeePlan.year_id == year.id))
    return {
        "year_id": year.id,
        "instalments": instalments(ctx, year.id),
        "classes": [
            {
                "class_id": class_id,
                "class_name": name,
                "amounts": by_class[class_id],
                "total": sum(a.amount for a in by_class[class_id]),
                "charged_students": charged.get(class_id, 0),
            }
            for class_id, name in academics.classes_of(ctx, year)
        ],
        "version": version or 0,
    }


def _open(ctx: Context, year_id: UUID, version: int) -> YearInfo:
    year = academics.find_year(ctx, year_id)
    _require(ctx, year.school_id)
    year = academics.change_year(ctx, year_id)
    row = ctx.db.scalars(select(FeePlan).where(FeePlan.year_id == year_id)).one_or_none()
    if (row.version if row else 0) != version:
        raise conflict("changed")
    if row:
        row.version += 1
    else:
        ctx.db.add(FeePlan(organization_id=ctx.organization.id, year_id=year_id, version=1))
    ctx.db.flush()
    return year


def set_instalments(ctx: Context, year_id: UUID, body: s.InstalmentsUpdate) -> Any:
    year = _open(ctx, year_id, body.version)
    known = {i.id: i for i in instalments(ctx, year_id)}
    kept = [i.id for i in body.instalments if i.id]
    if len(set(kept)) != len(kept) or not set(kept) <= known.keys():
        raise invalid("instalments", "unknown")
    names = [i.name.casefold() for i in body.instalments]
    if len(set(names)) != len(names):
        raise invalid("instalments", "same_name")
    charged = set(
        ctx.db.scalars(
            select(FeeEntry.instalment_id).where(FeeEntry.instalment_id.in_(known)).distinct()
        )
    )
    for id_, row in known.items():
        if id_ not in kept:
            if id_ in charged:
                raise conflict("plan_in_use", item=row.name)
            ctx.db.execute(delete(FeeAmount).where(FeeAmount.instalment_id == id_))
            ctx.db.delete(row)
    for wanted in body.instalments:
        if wanted.id:
            row = known[wanted.id]
            if row.due_on != wanted.due_on and wanted.id in charged:
                raise conflict("plan_in_use", item=row.name)
            row.name, row.due_on = wanted.name, wanted.due_on
        else:
            ctx.db.add(_instalment(ctx, year, wanted.name, wanted.due_on))
    ctx.db.flush()
    new = {"year": year.name, "instalments": [f"{i.name}: {i.due_on}" for i in body.instalments]}
    _record(ctx, "fee_plan.updated", "academic_year", year_id, year.school_id, None, new)
    return _plan(ctx, year)


def _instalment(ctx: Context, year: YearInfo, name: str, due_on: date) -> FeeInstalment:
    return FeeInstalment(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=year.school_id,
        year_id=year.id,
        name=name,
        due_on=due_on,
    )


def set_class(ctx: Context, year_id: UUID, class_id: UUID, body: s.ClassPlanUpdate) -> Any:
    """Changing a plan never changes what families already owe (research R8)."""
    year = academics.find_year(ctx, year_id)
    accounts.require_school(ctx, year.school_id)
    names = dict(academics.classes_of(ctx, year))
    if class_id not in names:
        raise not_found()
    year = _open(ctx, year_id, body.version)
    parts = {i.id for i in instalments(ctx, year_id)}
    known = {h.id for h in heads(ctx, year.school_id) if not h.managed_by}
    keys = [(a.fee_head_id, a.instalment_id) for a in body.amounts]
    if len(set(keys)) != len(keys):
        raise invalid("amounts", "listed_twice")
    if any(head not in known or part not in parts for head, part in keys):
        raise invalid("amounts", "unknown")
    ctx.db.execute(
        delete(FeeAmount).where(FeeAmount.year_id == year_id, FeeAmount.class_id == class_id)
    )
    _amounts(
        ctx, year, [(class_id, a.fee_head_id, a.instalment_id, a.amount) for a in body.amounts]
    )
    new = {
        "year": year.name,
        "class": names[class_id],
        "total": sum(a.amount for a in body.amounts),
    }
    _record(ctx, "fee_plan.updated", "academic_year", year_id, year.school_id, None, new)
    return _plan(ctx, year)


def _amounts(ctx: Context, year: YearInfo, rows: list[tuple[UUID, UUID, UUID, int]]) -> None:
    ctx.db.add_all(
        FeeAmount(
            organization_id=ctx.organization.id,
            school_id=year.school_id,
            year_id=year.id,
            class_id=class_id,
            fee_head_id=head,
            instalment_id=part,
            amount=amount,
        )
        for class_id, head, part, amount in rows
    )
    ctx.db.flush()


def _later(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:  # 29 February
        return day.replace(year=day.year + years, day=28)


def copy(ctx: Context, year_id: UUID, body: s.PlanCopy) -> Any:
    source = academics.find_year(ctx, year_id)
    accounts.require_school(ctx, source.school_id)
    target = academics.find_year(ctx, body.to_year_id)
    if target.school_id != source.school_id or target.id == source.id:
        raise invalid("to_year_id", "unknown")
    if amounts(ctx, target.id) or instalments(ctx, target.id):
        raise conflict("in_use")
    version = ctx.db.scalar(select(FeePlan.version).where(FeePlan.year_id == target.id)) or 0
    target = _open(ctx, target.id, version)
    active = {h.id for h in heads(ctx, source.school_id) if h.status == "active"}
    offered = {class_id for class_id, _ in academics.classes_of(ctx, target)}
    years = target.starts_on.year - source.starts_on.year
    new_parts = {
        i.id: _instalment(ctx, target, i.name, _later(i.due_on, years))
        for i in instalments(ctx, source.id)
    }
    ctx.db.add_all(new_parts.values())
    ctx.db.flush()
    rows = [
        (
            a.class_id,
            a.fee_head_id,
            new_parts[a.instalment_id].id,
            raised(a.amount, body.increase_percent, body.round_to),
        )
        for a in amounts(ctx, source.id)
        if a.fee_head_id in active and a.class_id in offered
    ]
    _amounts(ctx, target, rows)
    new = {
        "year": target.name,
        "from": source.name,
        "increase_percent": body.increase_percent,
        "classes": len({r[0] for r in rows}),
    }
    _record(ctx, "fee_plan.copied", "academic_year", target.id, target.school_id, None, new)
    result = s.FeePlanOut.model_validate(_plan(ctx, target), from_attributes=True)
    if body.preview:
        ctx.db.rollback()
    return result
