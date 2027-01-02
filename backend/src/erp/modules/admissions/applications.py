"""Applications as the office sees them: entering, checking and changing (Stories 2 and 3)."""

from collections import defaultdict
from collections.abc import Collection, Sequence
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, or_, select, text

from erp.adapters import storage
from erp.core import clock, paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.admissions import applying, checks, files, forms, reach, steps
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import (
    ApplicantDocument,
    ApplicantGuardian,
    ApplicantSession,
    Application,
    CheckOverride,
    Decision,
    DocumentRequest,
    Enquiry,
    RoundClass,
)
from erp.modules.audit.public import Event
from erp.modules.fees import public as fees
from erp.modules.identity import public as identity
from erp.modules.students import public as students

# Asks for the classes' documents that no file of the application covers.
MISSING = text(
    "EXISTS (SELECT 1 FROM round_classes c, jsonb_array_elements_text(c.documents) wanted"
    " WHERE c.id = applications.round_class_id AND NOT EXISTS (SELECT 1 FROM applicant_documents d"
    " WHERE d.application_id = applications.id AND d.kind = wanted))"
)
EDITABLE = (
    "full_name",
    "born_on",
    "gender",
    "previous_school",
    "previous_class",
    "address",
    "mother_tongue",
    "nationality",
    "social_category",
)


def record(ctx: Context, action: str, row: Application, **new: Any) -> None:
    ctx.record(
        Event(
            action, "success", "application", row.id, row.school_id, row.campus_id,
            new={"number": row.number, **new},
        )
    )  # fmt: skip


def find(ctx: Context, application_id: UUID, *, lock: bool = False) -> Application:
    """One application the person may see. Others look as if they did not exist."""
    query = select(Application).where(Application.id == application_id)
    if lock:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None or not reach.sees_campus(ctx, "admission.view", row.school_id, row.campus_id):
        raise not_found()
    reach.view(ctx, row.school_id)
    return row


def change(ctx: Context, application_id: UUID, code: str = "admission.handle") -> Application:
    row = find(ctx, application_id, lock=True)
    reach.change_campus(ctx, row.school_id, row.campus_id, code)
    if row.scrubbed_at or row.status == "admitted":
        raise conflict("already_admitted" if row.status == "admitted" else "status_conflict")
    return row


def _overrides(ctx: Context, ids: Collection[UUID]) -> dict[UUID, dict[str, str]]:
    found: dict[UUID, dict[str, str]] = defaultdict(dict)
    query = select(CheckOverride).where(CheckOverride.application_id.in_(ids))
    for row in ctx.db.scalars(query.order_by(CheckOverride.id)):
        found[row.application_id][row.check_name] = row.reason
    return found


def _kinds(ctx: Context, ids: Collection[UUID]) -> dict[UUID, set[str]]:
    found: dict[UUID, set[str]] = defaultdict(set)
    query = select(ApplicantDocument.application_id, ApplicantDocument.kind)
    for application_id, kind in ctx.db.execute(
        query.where(ApplicantDocument.application_id.in_(ids))
    ):
        found[application_id].add(kind)
    return found


def _duplicates(ctx: Context, row: Application) -> list[UUID]:
    """Other applications with this name and date of birth. Shown to staff only (FR-010)."""
    query = select(Application).where(
        Application.born_on == row.born_on,
        Application.search_name == row.search_name,
        Application.id != row.id,
    )
    return [
        other.id
        for other in ctx.db.scalars(query)
        if reach.sees_campus(ctx, "admission.view", other.school_id, other.campus_id)
    ]


def _guardians(ctx: Context, application_id: UUID) -> list[dict[str, Any]]:
    query = select(ApplicantGuardian).where(ApplicantGuardian.application_id == application_id)
    return [
        {
            "name": g.full_name,
            "relationship": "guardian" if g.relationship == "legal_guardian" else g.relationship,
            **{f: getattr(g, f) for f in ("phone", "email", "address", "occupation", "is_main")},
        }
        for g in ctx.db.scalars(query.order_by(ApplicantGuardian.position))
    ]


def out(ctx: Context, row: Application) -> dict[str, Any]:
    asked = ctx.db.get_one(RoundClass, row.round_class_id)
    documents = files.of(ctx, row.id)
    requests = ctx.db.scalars(
        select(DocumentRequest)
        .where(DocumentRequest.application_id == row.id)
        .order_by(DocumentRequest.id)
    )
    decisions = list(
        ctx.db.scalars(
            select(Decision).where(Decision.application_id == row.id).order_by(Decision.id)
        )
    )
    people = identity.get_users(ctx.db, {d.by for d in decisions if d.by})
    kinds = {d.kind for d in documents}
    fields = (
        "id",
        "school_id",
        "number",
        "round_class_id",
        *EDITABLE,
        "source",
        "waiting_position",
    )
    return {
        **{f: getattr(row, f) for f in fields},
        "class_name": academics.class_names(ctx, row.school_id).get(asked.class_id, ""),
        "state": row.status,
        "guardians": _guardians(ctx, row.id),
        "checked": row.checked_at is not None,
        "checks": checks.run(row, asked, kinds, _overrides(ctx, [row.id])[row.id]),
        "documents": [
            {
                "id": d.id,
                "kind": d.kind,
                "media_type": d.media_type,
                "size": d.size,
                "added_at": d.added_at,
                "checked": d.checked_at is not None,
            }
            for d in documents
        ],
        "requests": [
            {"id": r.id, "kind": r.kind, "note": r.note, "done": r.done_at is not None}
            for r in requests
        ],
        "decisions": [
            {
                "kind": d.kind,
                "last_day": d.last_day,
                "reason": d.reason,
                "by": people[d.by].full_name if d.by else None,
                "at": d.at,
            }
            for d in decisions
        ],
        "money": fees.applicants.money_of(ctx, [row.id])[row.id],
        "probable_duplicates": _duplicates(ctx, row),
        "student_id": row.student_id,
        "version": row.version,
    }


def view(ctx: Context, application_id: UUID) -> dict[str, Any]:
    row = find(ctx, application_id)
    if row.scrubbed_at:  # only its number is left
        raise not_found()
    return out(ctx, row)


def listing(
    ctx: Context,
    school_id: UUID,
    *,
    round_id: UUID | None,
    round_class_id: UUID | None,
    state: str | None,
    missing: bool | None,
    q: str | None,
    cursor: str | None,
    holding: bool = False,
) -> dict[str, Any]:
    reach.view(ctx, school_id)
    query = select(Application).where(Application.school_id == school_id)
    scopes = ctx.grants.scopes("admission.view")
    if access.ORGANIZATION not in scopes and access.school(school_id) not in scopes:
        query = query.where(Application.campus_id.in_([c.campus_id for c in scopes if c.campus_id]))
    if round_id:
        of_round = select(RoundClass.id).where(RoundClass.round_id == round_id)
        query = query.where(Application.round_class_id.in_(of_round))
    if round_class_id:
        query = query.where(Application.round_class_id == round_class_id)
    if state:
        query = query.where(Application.status == state)
    if holding:  # offers that still hold a seat, as the figures count them
        query = query.where(
            or_(
                Application.status != "offered",
                Application.offer_last_day >= forms.today(ctx),
            )
        )
    if missing is not None:
        query = query.where(MISSING if missing else text(f"NOT {MISSING.text}"))
    if q:
        wanted = students.search_form(q)
        query = query.where(
            or_(
                Application.search_name.contains(wanted, autoescape=True),
                Application.number == q.strip().upper(),
            )
        )
    rows, following = paging.page(ctx.db, query, Application.id, cursor, 50)
    return {"items": lines(ctx, school_id, rows), "next_cursor": following}


def lines(ctx: Context, school_id: UUID, rows: Sequence[Application]) -> list[dict[str, Any]]:
    """Applications of one school, each on one line."""
    ids = [r.id for r in rows]
    asked = {
        c.id: c
        for c in ctx.db.scalars(
            select(RoundClass).where(RoundClass.id.in_([r.round_class_id for r in rows]))
        )
    }
    names = academics.class_names(ctx, school_id)
    kinds, overrides = _kinds(ctx, ids), _overrides(ctx, ids)
    money = fees.applicants.money_of(ctx, ids)
    results = steps.summary(ctx, ids)
    items = []
    for row in rows:
        wanted_by = asked[row.round_class_id]
        gone = row.scrubbed_at is not None
        found = [] if gone else checks.run(row, wanted_by, kinds[row.id], overrides[row.id])
        items.append(
            {
                "id": row.id,
                "number": row.number,
                "full_name": row.full_name or "",
                "class_name": names.get(wanted_by.class_id, ""),
                "state": row.status,
                "missing": 0 if gone else len(checks.missing_documents(wanted_by, kinds[row.id])),
                "checked": gone or row.checked_at is not None,
                "unmet": sum(
                    c["outcome"] == "not_met"
                    and c["check"] != "documents"
                    and not c["override_reason"]
                    for c in found
                ),
                "fee_due": not gone
                and wanted_by.application_fee_required
                and not any(
                    m["kind"] == "application" and m["amount"] > m["refunded"]
                    for m in money[row.id]
                ),
                "result": results.get(row.id)
                if reach.sees_campus(ctx, "admission.result", row.school_id, row.campus_id)
                else None,
            }
        )
    return items


def enter(ctx: Context, school_id: UUID, body: s.ApplicationCreate) -> dict[str, Any]:
    """An application the office enters for a family, also late with a reason (FR-006)."""
    reach.view(ctx, school_id)
    offered_class, round_ = forms.offered(ctx, school_id, body.round_class_id)
    reach.change_campus(ctx, school_id, round_.campus_id, "admission.handle")
    today = forms.today(ctx)
    if round_.status == "draft" or today < round_.opens_on:
        raise conflict("round_closed")
    late = round_.status == "closed" or today > round_.closes_on
    if late and not body.late_reason:
        raise invalid("late_reason", "required")
    if not body.confirm_duplicate:
        same = select(Application.id).where(
            Application.born_on == body.born_on,
            Application.search_name == students.search_form(body.full_name),
        )
        if ctx.db.scalars(same.limit(1)).first():
            raise conflict("possible_duplicate")
    enquiry = None
    if body.enquiry_id:
        query = select(Enquiry).where(
            Enquiry.id == body.enquiry_id, Enquiry.school_id == school_id, Enquiry.status == "open"
        )
        enquiry = ctx.db.scalars(query).one_or_none()
        if enquiry is None:
            raise invalid("enquiry_id", "unknown")
    row, _ = forms.create(
        ctx,
        school_id,
        body,
        (offered_class, round_),
        source=body.source,
        entered_by=ctx.user.id,
        late_reason=body.late_reason if late else None,
    )
    if enquiry:
        enquiry.status, enquiry.application_id = "applied", row.id
        enquiry.version += 1
    record(ctx, "application.entered", row, reason=row.late_reason)
    return out(ctx, row)


def update(ctx: Context, application_id: UUID, body: s.ApplicationUpdate) -> dict[str, Any]:
    row = change(ctx, application_id)
    if row.version != body.version:
        raise conflict("changed")
    if body.withdraw:
        applying.mark_withdrawn(ctx, row, ctx.user.id, body.reason)
        record(ctx, "application.withdrawn", row, reason=body.reason)
        return out(ctx, row)
    row.version += 1
    sent = body.model_fields_set
    changed = []
    born_on = body.born_on or row.born_on
    if born_on is None:  # only a scrubbed application has none
        raise conflict("status_conflict")
    social = body.social_category if "social_category" in sent else None
    forms.check_child(ctx, row.school_id, born_on, social)
    for field in EDITABLE:
        if field not in sent:
            continue
        value = getattr(body, field) or None
        if value is None and field in ("full_name", "born_on", "gender"):
            raise invalid(field, "required")
        if value != getattr(row, field):
            setattr(row, field, value)
            changed.append(field)
    if "full_name" in changed and row.full_name:
        row.search_name = students.search_form(row.full_name)
    if body.guardians is not None:
        forms.save_guardians(ctx, row.id, forms.guardians(ctx, body.guardians))
        changed.append("guardians")
    ctx.db.flush()
    if changed:
        record(ctx, "application.updated", row, changed=changed, reason=body.reason)
    if body.checked is not None and body.checked != (row.checked_at is not None):
        row.checked_at = clock.now() if body.checked else None
        record(ctx, "application.checked", row, status="checked" if body.checked else "unchecked")
    ctx.db.flush()
    return out(ctx, row)


def override(ctx: Context, application_id: UUID, body: s.Override) -> dict[str, Any]:
    row = change(ctx, application_id)
    asked = ctx.db.get_one(RoundClass, row.round_class_id)
    kinds = {d.kind for d in files.of(ctx, row.id)}
    failed = {c["check"] for c in checks.run(row, asked, kinds, {}) if c["outcome"] != "met"}
    if body.check not in failed:
        raise invalid("check", "unknown")
    ctx.db.add(
        CheckOverride(
            id=uuid7(),
            organization_id=ctx.organization.id,
            application_id=row.id,
            check_name=body.check,
            reason=body.reason,
            by=ctx.user.id,
        )
    )
    row.version += 1
    ctx.db.flush()
    record(ctx, "application.check_overridden", row, kind=body.check, reason=body.reason)
    return out(ctx, row)


def request_document(ctx: Context, application_id: UUID, body: s.DocumentRequest) -> dict[str, Any]:
    row = change(ctx, application_id)
    if row.status in files.OVER:
        raise conflict("status_conflict")
    ctx.db.add(
        DocumentRequest(
            id=uuid7(),
            organization_id=ctx.organization.id,
            application_id=row.id,
            kind=body.kind,
            note=body.note,
            asked_by=ctx.user.id,
        )
    )
    ctx.db.flush()
    record(ctx, "application_document.requested", row, kind=body.kind)
    return out(ctx, row)


def new_code(ctx: Context, application_id: UUID) -> dict[str, str]:
    """A family lost its code. The old one and its sessions stop working."""
    row = change(ctx, application_id)
    code, row.code_hash = forms.new_code()
    row.failed_tries, row.blocked_until = 0, None
    row.version += 1
    ctx.db.execute(delete(ApplicantSession).where(ApplicantSession.application_id == row.id))
    record(ctx, "application.code_replaced", row)
    return {"code": code}


def add_document(ctx: Context, application_id: UUID, kind: str, data: bytes) -> dict[str, Any]:
    row = change(ctx, application_id)
    files.add(ctx, row, kind, data, ctx.user.id)
    record(ctx, "application_document.added", row, kind=kind)
    return out(ctx, row)


def _document(ctx: Context, document_id: UUID) -> tuple[ApplicantDocument, Application]:
    query = select(ApplicantDocument).where(ApplicantDocument.id == document_id)
    document = ctx.db.scalars(query).one_or_none()
    if document is None:
        raise not_found()
    return document, find(ctx, document.application_id)


def download(ctx: Context, document_id: UUID) -> tuple[bytes, str, str]:
    document, row = _document(ctx, document_id)
    data = storage.read(ctx.organization.id, document.file_key)
    record(ctx, "application_document.viewed", row, kind=document.kind)
    return data, document.media_type, f"document.{document.file_key.rsplit('.', 1)[1]}"


def check_document(ctx: Context, document_id: UUID) -> dict[str, Any]:
    document, found = _document(ctx, document_id)
    row = change(ctx, found.id)
    if document.checked_at is None:
        document.checked_at, document.checked_by = clock.now(), ctx.user.id
        ctx.db.flush()
        record(ctx, "application_document.checked", row, kind=document.kind)
    return out(ctx, row)
