"""Differences that a person must look at (FR-024). Closing one changes no money."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from erp.core import clock, paging
from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.admissions import public as admissions
from erp.modules.identity import public as identity
from erp.modules.payments import common
from erp.modules.payments import schemas as s
from erp.modules.payments.models import PaymentAccount, PaymentAttempt, PaymentProblem
from erp.modules.students import public as students


def add(
    ctx: Context, account: PaymentAccount, kind: str, number: str, amount: int | None,
    attempt: PaymentAttempt | None = None,
) -> None:  # fmt: skip
    """Once for each thing, also when a person has closed it already."""
    row = PaymentProblem
    known = select(row.id).where(
        row.account_id == account.id, row.kind == kind, row.provider_number == number
    )
    if ctx.db.scalar(known.limit(1)):
        return
    added = ctx.db.scalar(
        insert(PaymentProblem)
        .values(
            id=uuid7(),
            organization_id=ctx.organization.id,
            account_id=account.id,
            school_id=account.school_id,
            kind=kind,
            attempt_id=attempt.id if attempt else None,
            provider_number=number,
            amount=abs(amount) if amount is not None else None,
            found_at=clock.now(),
            status="open",
        )
        .on_conflict_do_nothing()  # found by two programs at once
        .returning(PaymentProblem.id)
    )
    if added:
        student_id = attempt.student_id if attempt else None
        values = {"kind": kind, "amount": amount, "provider_number": number}
        common.record(ctx, "payment_problem.found", account.school_id, student_id, **values)


def listing(ctx: Context, school_id: UUID, status: str | None, cursor: str | None) -> Any:
    common.require(ctx, school_id)
    query = select(PaymentProblem).where(PaymentProblem.school_id == school_id)
    if status:
        query = query.where(PaymentProblem.status == status)
    rows, following = paging.page(ctx.db, query, PaymentProblem.id, cursor, 50)
    return {"items": _described(ctx, school_id, rows), "next_cursor": following}


def _described(ctx: Context, school_id: UUID, rows: list[PaymentProblem]) -> list[dict[str, Any]]:
    wanted = {r.attempt_id for r in rows if r.attempt_id}
    attempt = PaymentAttempt
    of: dict[UUID, UUID] = {}
    applied: dict[UUID, UUID] = {}
    query = select(attempt.id, attempt.student_id, attempt.application_id)
    for a, student, application in ctx.db.execute(query.where(attempt.id.in_(wanted))):
        if student:
            of[a] = student
        elif application:
            applied[a] = application
    names = students.at_school(ctx, set(of.values()), school_id)
    applicants = admissions.names(ctx, school_id, set(applied.values()))
    people = identity.get_users(ctx.db, {r.done_by for r in rows if r.done_by})
    result = []
    for r in rows:
        student_id = of.get(r.attempt_id) if r.attempt_id else None
        result.append(
            {
                "id": r.id,
                "kind": r.kind,
                "student_id": student_id,
                "full_name": names[student_id].name
                if student_id in names
                else applicants.get(applied.get(r.attempt_id), (None, ""))[0],  # type: ignore[arg-type]
                "provider_number": r.provider_number,
                "amount": r.amount,
                "found_at": r.found_at,
                "status": r.status,
                "note": r.note,
                "done_by": people[r.done_by].full_name if r.done_by else None,
                "version": r.version,
            }
        )
    return result


def close(ctx: Context, problem_id: UUID, body: s.ProblemClose) -> Any:
    query = select(PaymentProblem).where(PaymentProblem.id == problem_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    common.require(ctx, row.school_id, "fee.collect")
    common.require_open(ctx, row.school_id)
    if row.status != "open":
        raise conflict("status_conflict")
    if row.version != body.version:
        raise conflict("changed")
    row.status, row.note, row.done_by, row.done_at = "done", body.note, ctx.user.id, clock.now()
    row.version += 1
    ctx.db.flush()
    values = {"kind": row.kind, "amount": row.amount, "note": body.note}
    attempt = ctx.db.get(PaymentAttempt, row.attempt_id) if row.attempt_id else None
    student_id = attempt.student_id if attempt else None
    common.record(
        ctx, "payment_problem.closed", row.school_id, student_id,
        provider_number=row.provider_number, **values,
    )  # fmt: skip
    return _described(ctx, row.school_id, [row])[0]
