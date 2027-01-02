"""The public pages: what is open, sending an application, and coming back to it (Story 2)."""

import secrets
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select

from erp.core import clock, idempotency
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import APPLICANT_COOKIE, Context
from erp.modules.academics import public as academics
from erp.modules.admissions import checks, deciding, files, forms, reach, rounds, steps
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import (
    AdmissionRound,
    AdmissionSettings,
    ApplicantSession,
    Application,
    Decision,
    DocumentRequest,
    PublicRequest,
    RoundClass,
)
from erp.modules.admissions.online import online_open
from erp.modules.audit.public import Event
from erp.modules.fees import public as fees
from erp.modules.organizations import public as organizations
from erp.modules.students import public as students

HOUR = timedelta(hours=1)
GRACE = timedelta(minutes=30)  # for a form that was being filled when the round closed
SESSION_SECONDS = 12 * 60 * 60  # the server ends it after 30 minutes without use
PER_ADDRESS = {"application": 20, "enquiry": 10, "wrong_code": 20}
PER_SCHOOL = 300
MOST_TRIES = 5
KEPT_OPEN = timedelta(days=90)  # after a round is completed


def limit(ctx: Context, kind: str, school_id: UUID | None = None) -> None:
    """Count one request of a sender, and refuse when there were too many (FR-012)."""
    since = clock.now() - HOUR
    count = select(func.count(PublicRequest.id)).where(
        PublicRequest.kind == kind, PublicRequest.at > since
    )
    if (ctx.db.scalar(count.where(PublicRequest.ip == ctx.ip)) or 0) >= PER_ADDRESS[kind]:
        raise AppError(429, "too_many_attempts")
    if school_id and (ctx.db.scalar(count.where(PublicRequest.school_id == school_id)) or 0) >= (
        PER_SCHOOL
    ):
        raise AppError(429, "too_many_attempts")
    ctx.db.add(
        PublicRequest(
            id=uuid7(),
            organization_id=ctx.organization.id,
            kind=kind,
            ip=ctx.ip,
            school_id=school_id,
            at=clock.now(),
        )
    )


def _open_school(ctx: Context, school_id: UUID) -> AdmissionSettings:
    """A school that takes part. Any other looks as if it did not exist."""
    found = reach.settings(ctx, school_id)
    hierarchy = organizations.hierarchy(ctx.db)
    if not found.enabled or school_id not in hierarchy.active_schools:
        raise not_found()
    return found


def _accepts(ctx: Context, round_: AdmissionRound) -> bool:
    if round_.status != "open":
        return False
    return round_.opens_on <= forms.today(ctx) and (
        forms.today(ctx) <= round_.closes_on
        or (
            forms.today(ctx) == round_.closes_on + timedelta(days=1)
            and clock.now() - GRACE < _midnight(ctx, round_)
        )
    )


def _midnight(ctx: Context, round_: AdmissionRound) -> datetime:
    """When the last day of the round ended, where the school is."""
    zone = ZoneInfo(ctx.organization.time_zone)
    return datetime.combine(round_.closes_on + timedelta(days=1), time(), zone)


def schools(ctx: Context) -> list[dict[str, Any]]:
    hierarchy = organizations.hierarchy(ctx.db)
    enabled = select(AdmissionSettings).where(AdmissionSettings.enabled)
    found = []
    for settings in ctx.db.scalars(enabled):
        school_id = settings.school_id
        notice = rounds.latest_notice(ctx, school_id)
        if school_id not in hierarchy.active_schools or notice is None:
            continue
        found.append(
            {
                "school_id": school_id,
                "name": hierarchy.school_names[school_id],
                "enquiry_form": settings.enquiry_form,
                "notice": {"number": notice.number, "text": notice.text, "written_at": notice.at},
                "rounds": _open_rounds(ctx, school_id),
            }
        )
    return sorted(found, key=lambda item: item["name"])


def _open_rounds(ctx: Context, school_id: UUID) -> list[dict[str, Any]]:
    query = select(AdmissionRound).where(
        AdmissionRound.school_id == school_id, AdmissionRound.status == "open"
    )
    taking = [r for r in ctx.db.scalars(query.order_by(AdmissionRound.name)) if _accepts(ctx, r)]
    names = academics.class_names(ctx, school_id)
    order = {id_: place for place, id_ in enumerate(names)}
    campuses = organizations.campus_names(ctx.db, [r.campus_id for r in taking])
    asks = students.asks_social_category(ctx, school_id)
    result = []
    for round_ in taking:
        classes = select(RoundClass).where(RoundClass.round_id == round_.id, RoundClass.seats > 0)
        offered = sorted(ctx.db.scalars(classes), key=lambda c: order.get(c.class_id, 0))
        shown = tuple(f for f in s.PublicClass.model_fields if f in RoundClass.__table__.columns)
        result.append(
            {
                "id": round_.id,
                "name": round_.name,
                "campus_name": campuses.get(round_.campus_id, ""),
                "year_name": academics.find_year(ctx, round_.year_id).name,
                "closes_on": round_.closes_on,
                "classes": [
                    {
                        **{f: getattr(c, f) for f in shown},
                        "round_class_id": c.id,
                        "class_name": names.get(c.class_id, ""),
                        "social_category": asks,
                    }
                    for c in offered
                ],
            }
        )
    return result


def _record(ctx: Context, action: str, row: Application, **new: Any) -> None:
    ctx.record(
        Event(
            action, "success", "application", row.id, row.school_id, row.campus_id,
            new={"number": row.number, **new},
        )
    )  # fmt: skip


def send(ctx: Context, school_id: UUID, body: s.ApplicationSend, key: str | None) -> dict[str, str]:
    _open_school(ctx, school_id)
    sent = body.model_dump(mode="json")
    operation = "sendApplication"
    again = idempotency.previous(ctx.db, operation, key, sent)
    if again is not None:
        # The first answer was lost. The old code cannot be read back, so a new one is given.
        row = ctx.db.get_one(Application, again)
        code, row.code_hash = forms.new_code()
        row.version += 1
        return {"number": row.number, "code": code}
    limit(ctx, "application", school_id)
    if not body.is_parent:
        raise invalid("is_parent", "required")
    place = forms.offered(ctx, school_id, body.round_class_id)
    if not _accepts(ctx, place[1]) or place[0].seats == 0:
        raise conflict("round_closed")
    row, code = forms.create(ctx, school_id, body, place, source="family")
    idempotency.remember(ctx.db, operation, key, sent, row.id)
    _record(ctx, "application.received", row)
    return {"number": row.number, "code": code}


def _wrong(ctx: Context) -> AppError:
    limit(ctx, "wrong_code")
    # Kept, so that the tries are counted although the request is refused.
    return AppError(400, "wrong_code", keep=True)


def _still_open(ctx: Context, row: Application) -> bool:
    round_ = ctx.db.execute(
        select(AdmissionRound)
        .join(RoundClass, RoundClass.round_id == AdmissionRound.id)
        .where(RoundClass.id == row.round_class_id)
    ).scalar_one()
    return not (round_.status == "closed" and forms.today(ctx) > round_.closes_on + KEPT_OPEN)


def open_(ctx: Context, body: s.Open) -> dict[str, Any]:
    """Number and code together. A wrong number and a wrong code are not told apart."""
    query = select(Application).where(Application.number == body.number.upper()).with_for_update()
    found = list(ctx.db.scalars(query))
    now = clock.now()
    if any(r.blocked_until and r.blocked_until > now for r in found):
        raise AppError(429, "too_many_attempts")
    wanted = forms.code_hash(body.code)
    match = next(
        (r for r in found if r.code_hash and secrets.compare_digest(r.code_hash, wanted)), None
    )
    if match is None or match.scrubbed_at or not _still_open(ctx, match):
        for row in found:
            row.failed_tries += 1
            if row.failed_tries >= MOST_TRIES:
                row.blocked_until, row.failed_tries = now + HOUR, 0
        raise _wrong(ctx)
    match.failed_tries = 0
    token = secrets.token_urlsafe(32)
    ctx.db.add(
        ApplicantSession(
            id=uuid7(),
            organization_id=ctx.organization.id,
            application_id=match.id,
            token_hash=reach.digest(token),
            last_used_at=now,
        )
    )
    ctx.cookies[APPLICANT_COOKIE] = (token, SESSION_SECONDS)
    return _view(ctx, match)


def close(ctx: Context) -> None:
    query = delete(ApplicantSession).where(ApplicantSession.application_id == ctx.applicant_id)
    ctx.db.execute(query)
    ctx.cookies[APPLICANT_COOKIE] = ("", 0)


def _mine(ctx: Context, *, lock: bool = False) -> Application:
    query = select(Application).where(Application.id == ctx.applicant_id)
    if lock:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None or row.scrubbed_at:
        raise not_found()
    return row


def _family_state(ctx: Context, row: Application, missing: bool) -> str:
    if row.status == "offered":
        late = row.offer_last_day is not None and row.offer_last_day < forms.today(ctx)
        return "offer_expired" if late else "offer"
    if row.status != "received":
        return row.status
    if missing:
        return "missing"
    return "checking" if row.checked_at else "received"


def _view(ctx: Context, row: Application) -> dict[str, Any]:
    asked = ctx.db.get_one(RoundClass, row.round_class_id)
    documents = files.of(ctx, row.id)
    missing = checks.missing_documents(asked, {d.kind for d in documents})
    waiting = select(DocumentRequest).where(
        DocumentRequest.application_id == row.id, DocumentRequest.done_at.is_(None)
    )
    requests = list(ctx.db.scalars(waiting.order_by(DocumentRequest.id)))
    paid = {
        m["kind"]: m
        for m in fees.applicants.money_of(ctx, [row.id])[row.id]
        if m["amount"] > m["refunded"]
    }
    asked_fees = [
        {
            "kind": kind,
            "name": name,
            "amount": amount,
            "paid": paid[kind]["amount"] - paid[kind]["refunded"] if kind in paid else 0,
            "receipt_number": paid[kind]["receipt_number"] if kind in paid else None,
        }
        for kind, name, amount in (
            ("application", asked.application_fee_name, asked.application_fee),
            ("admission", asked.admission_fee_name, asked.admission_fee),
        )
        # The admission fee is asked only of a child who has a place. Nothing of a state's child.
        if amount
        and row.source != "state"
        and (kind == "application" or row.status in ("offered", "accepted"))
    ]
    unpaid = asked.application_fee_required and "application" not in paid
    return {
        "number": row.number,
        "full_name": row.full_name,
        "school_name": organizations.hierarchy(ctx.db).school_names[row.school_id],
        "class_name": academics.class_names(ctx, row.school_id).get(asked.class_id, ""),
        "state": _family_state(ctx, row, bool(missing or requests or unpaid)),
        "documents": [
            {"id": d.id, "kind": d.kind, "checked": d.checked_at is not None} for d in documents
        ],
        "missing": missing,
        "requests": [{"kind": r.kind, "note": r.note} for r in requests],
        "steps": steps.of_family(ctx, row.id),
        "offer_last_day": row.offer_last_day,
        "fees": asked_fees,
        "online": online_open(ctx, row.school_id),
    }


def view(ctx: Context) -> dict[str, Any]:
    return _view(ctx, _mine(ctx))


def add_document(ctx: Context, kind: str, data: bytes) -> dict[str, Any]:
    row = _mine(ctx, lock=True)
    files.add(ctx, row, kind, data, None)
    _record(ctx, "application_document.added", row, kind=kind)
    return _view(ctx, row)


def answer_offer(ctx: Context, accept: bool) -> dict[str, Any]:
    row = _mine(ctx, lock=True)
    deciding.answer(ctx, row, accept, None)
    return _view(ctx, row)


def withdraw(ctx: Context) -> dict[str, Any]:
    row = _mine(ctx, lock=True)
    mark_withdrawn(ctx, row, None, None)
    _record(ctx, "application.withdrawn", row)
    return _view(ctx, row)


def mark_withdrawn(ctx: Context, row: Application, by: UUID | None, reason: str | None) -> None:
    if row.status not in ("received", "waiting_list", "offered", "accepted"):
        raise conflict("status_conflict")
    row.status, row.waiting_position = "withdrawn", None
    row.closed_at = clock.now()
    row.version += 1
    ctx.db.add(
        Decision(
            id=uuid7(),
            organization_id=ctx.organization.id,
            application_id=row.id,
            kind="withdrawn",
            reason=reason,
            by=by,
        )
    )
    ctx.db.flush()
