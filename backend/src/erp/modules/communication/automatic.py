"""Notices made from what other modules recorded (story 3, research R2 and R3).

Each kind is off until the school turns it on. One event makes one notice, and whether it is still
so is asked again when it is sent.
"""

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from erp.core import clock, events, jobs
from erp.core.errors import conflict, messages, not_found
from erp.core.request_context import Context, unattended_context
from erp.modules.academics import public as academics
from erp.modules.admissions import public as admissions
from erp.modules.attendance import public as attendance
from erp.modules.audit.public import Event
from erp.modules.communication import audience, delivery, reach
from erp.modules.communication import schemas as s
from erp.modules.communication.models import EVENTS, Circular, CircularText, Rule, Settings
from erp.modules.exams import public as exams
from erp.modules.fees import public as fees
from erp.modules.library import public as library
from erp.modules.portal import public as portal
from erp.modules.students import public as students
from erp.modules.transport import public as transport

FEES_KIND = "comm_fees"
DUE_AHEAD = timedelta(days=3)
MONEY = ("fee_due", "fee_overdue")
BOOKS = ("book_due", "book_overdue", "book_ready")


def _rule(db: Session, school_id: UUID, event: str) -> Rule | None:
    query = select(Rule).where(Rule.school_id == school_id, Rule.event == event)
    return db.scalars(query).one_or_none()


def _on(db: Session, school_id: UUID, event: str) -> Rule | None:
    """The rule, if the school uses the feature and turned this kind on."""
    enabled = db.scalar(select(Settings.enabled).where(Settings.school_id == school_id))
    rule = _rule(db, school_id, event) if enabled else None
    return rule if rule and rule.on else None


def _shown(event: str, row: Rule | None) -> dict[str, Any]:
    return {
        "event": event,
        "on": bool(row and row.on),
        "send_at": row.send_at if row else None,
        "text": row.text if row else None,
        "version": row.version if row else 0,
    }


def rules(ctx: Context, school_id: UUID) -> dict[str, Any]:
    reach.setup(ctx, school_id)
    reach.enabled(ctx, school_id)
    return {"items": [_shown(e, _rule(ctx.db, school_id, e)) for e in EVENTS]}


def save_rule(ctx: Context, school_id: UUID, event: str, body: s.RuleSave) -> dict[str, Any]:
    reach.setup(ctx, school_id, change=True)
    reach.enabled(ctx, school_id)
    if event not in EVENTS:
        raise not_found()
    row = _rule(ctx.db, school_id, event)
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    if row is None:
        row = Rule(
            organization_id=ctx.organization.id,
            school_id=school_id,
            event=event,
            on=body.on,
            version=1,
        )
        ctx.db.add(row)
    else:
        row.version += 1
    row.on, row.send_at, row.text = body.on, body.send_at, body.text or None
    ctx.db.flush()
    ctx.record(
        Event(
            "comm_rule.saved",
            target_type="school",
            target_id=school_id,
            school_id=school_id,
            new={"event": event, "on": body.on, "send_at": body.send_at},
        )
    )
    if body.on and event in MONEY:
        _plan_fees(ctx.db, ctx.organization.time_zone, school_id, clock.now())
    return _shown(event, row)


def _at(zone: str, on: date, send_at: str | None) -> datetime | None:
    return datetime.combine(on, time.fromisoformat(send_at), ZoneInfo(zone)) if send_at else None


def _notice(
    ctx: Context,
    school_id: UUID,
    event: str,
    key: str,
    about: dict[str, Any],
    *,
    student: str,
    on: date | None = None,
    not_before: datetime | None = None,
) -> None:
    """One notice for an event, unless there is one already."""
    rule = _on(ctx.db, school_id, event)
    event_key = f"{event}:{key}"
    taken = select(Circular.id).where(Circular.event_key == event_key)
    if rule is None or ctx.db.scalar(taken) is not None:
        return
    language = ctx.organization.default_language
    words = messages(language, "emails")
    values = {"{student}": student, "{date}": on.strftime("%d-%m-%Y") if on else ""}
    body = rule.text or words[f"auto.{event}.body"]
    for mark, value in values.items():
        body = body.replace(mark, value)
    when = _at(ctx.organization.time_zone, academics.today(ctx), rule.send_at)
    if not_before and (when is None or not_before > when):
        when = not_before
    row = Circular(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        kind="automatic",
        event=event,
        event_key=event_key,
        audience={"to": "students", "ids": [], **about},
        send_at=when if when and when > clock.now() else None,
        status="draft",
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.add(
        CircularText(
            organization_id=ctx.organization.id,
            circular_id=row.id,
            language=language,
            title=words[f"auto.{event}.title"],
            body=body,
        )
    )
    ctx.db.flush()
    delivery.release(ctx.db, row)


def _name(ctx: Context, school_id: UUID, student_id: UUID) -> str:
    found = students.at_school(ctx, [student_id], school_id).get(student_id)
    return found.name if found else ""


@jobs.handler(events.KIND)
def happened(db: Session, payload: dict[str, Any]) -> None:
    ctx = unattended_context(db, "comm.event", "Messaging")
    event = payload["event"]
    if event == "absence":
        school, student = UUID(payload["school_id"]), UUID(payload["student_id"])
        on = date.fromisoformat(payload["on"])
        about = {"ids": [str(student)], "on": on.isoformat()}
        _notice(
            ctx, school, event, f"{student}:{on}", about,
            student=_name(ctx, school, student), on=on,
        )  # fmt: skip
    elif event == "leave":
        request = UUID(payload["leave_request_id"])
        if found := attendance.answered(ctx, request):
            school, student, first = found
            about = {"ids": [str(student)], "source": str(request)}
            _notice(
                ctx, school, event, str(request), about,
                student=_name(ctx, school, student), on=first,
            )  # fmt: skip
    elif event == "result":
        publication = UUID(payload["publication_id"])
        if published := exams.published(ctx, publication):
            school, children, release_at = published
            for student in children:
                about = {"ids": [str(student)], "source": str(publication)}
                _notice(
                    ctx, school, event, f"{publication}:{student}", about,
                    student=_name(ctx, school, student), not_before=release_at,
                )  # fmt: skip
    elif event == "missed_bus":
        school, student = UUID(payload["school_id"]), UUID(payload["student_id"])
        trip = UUID(payload["trip_id"])
        if found_trip := transport.trip(ctx, trip):
            about = {"ids": [str(student)], "source": str(trip)}
            _notice(
                ctx, school, event, f"{trip}:{student}", about,
                student=_name(ctx, school, student), on=found_trip.on,
            )  # fmt: skip
    elif event in BOOKS:
        source = UUID(payload["reservation_id" if event == "book_ready" else "loan_id"])
        if found_book := library.notice(ctx, event, source):
            book: dict[str, Any] = {"ids": [], "source": str(source)}
            if found_book.student_id:
                book["ids"] = [str(found_book.student_id)]
                name = _name(ctx, found_book.school_id, found_book.student_id)
            else:
                book["to"] = "staff_member"
                name = found_book.name
            _notice(
                ctx, found_book.school_id, event, f"{source}:{found_book.on}", book,
                student=name, on=found_book.on,
            )  # fmt: skip
    elif event == "admission":
        application = UUID(payload["application_id"])
        if news := admissions.applicant_news(ctx, application):
            about = {"to": "applicant", "ids": [], "source": str(application),
                     "status": news.status}  # fmt: skip
            _notice(
                ctx, news.school_id, event, f"{application}:{news.status}", about,
                student=news.child,
            )  # fmt: skip


def _plan_fees(db: Session, zone: str, school_id: UUID, now: datetime) -> None:
    """The next morning. One job for each school and day, however often it is asked for."""
    day = now.astimezone(ZoneInfo(zone)).date() + timedelta(days=1)
    at = datetime.combine(day, time(9), ZoneInfo(zone))
    key = f"{FEES_KIND}:{school_id}:{day}"
    payload = {"school_id": str(school_id), "day": day.isoformat()}
    jobs.enqueue(db, FEES_KIND, payload, key, at)


@jobs.handler(FEES_KIND)
def fee_notices(db: Session, payload: dict[str, Any]) -> None:
    ctx = unattended_context(db, "comm.fees", "Messaging")
    school = UUID(payload["school_id"])
    on = date.fromisoformat(payload["day"])
    wanted = [e for e in MONEY if _on(db, school, e)]
    if not wanted:
        return
    for event in wanted:
        due = on + DUE_AHEAD if event == "fee_due" else on - timedelta(days=1)
        for student in fees.due_students(ctx, school, due):
            about = {"ids": [str(student)], "due": due.isoformat()}
            _notice(
                ctx, school, event, f"{student}:{due}", about,
                student=_name(ctx, school, student), on=due,
            )  # fmt: skip
    _plan_fees(db, ctx.organization.time_zone, school, clock.now())


def _still_so(ctx: Context, row: Circular) -> bool:
    about = row.audience
    if row.event == "absence":
        on = date.fromisoformat(about["on"])
        return attendance.absent(ctx, UUID(about["ids"][0]), on)
    if row.event == "missed_bus":
        return transport.still_missed(ctx, UUID(about["source"]), UUID(about["ids"][0]))
    if row.event == "leave":
        return attendance.answered(ctx, UUID(about["source"])) is not None
    if row.event in BOOKS:
        return library.notice(ctx, row.event, UUID(about["source"])) is not None
    if row.event in MONEY:
        due = date.fromisoformat(about["due"])
        return UUID(about["ids"][0]) in fees.due_students(ctx, row.school_id, due)
    return True


def _people(ctx: Context, row: Circular) -> list[audience.Person] | None:
    """Who is told now. None when the school turned it off or it is no longer so."""
    if row.event is None or _on(ctx.db, row.school_id, row.event) is None:
        return None
    if row.event == "admission":
        application = UUID(row.audience["source"])
        news = admissions.applicant_news(ctx, application)
        if news is None or news.status != row.audience["status"]:
            return None
        return [
            audience.Person(
                application_id=application, name=news.name, phone=news.phone, email=news.email
            )
        ]
    if not _still_so(ctx, row):
        return None
    if row.audience.get("to") == "staff_member":
        found_book = library.notice(ctx, str(row.event), UUID(row.audience["source"]))
        if found_book is None or found_book.user_id is None:
            return []
        return [
            audience.Person(
                user_id=found_book.user_id, name=found_book.name, email=found_book.email,
                portal=True,
            )
        ]  # fmt: skip
    found = students.family_contacts(
        ctx,
        row.school_id,
        academics.today(ctx),
        student_ids=[UUID(i) for i in row.audience["ids"]],
    )
    accounts = portal.accounts(ctx, {c.guardian_id for c in found})
    if row.event in MONEY:
        # Only guardians who see fees are told anything about money (story 3, scenario 4).
        chosen = {g for (g, _), account in accounts.items() if account.fees}
    else:
        chosen = {c.guardian_id for c in found if c.is_main} | {g for g, _ in accounts}
    aim = audience.Target(student_ids=[UUID(i) for i in row.audience["ids"]])
    return [p for p in audience.people(ctx, row.school_id, aim) if p.guardian_id in chosen]


delivery.automatic_people.append(_people)
