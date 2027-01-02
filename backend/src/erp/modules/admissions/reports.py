"""How admissions are going: figures by class and source, and the list as a spreadsheet."""

from collections import Counter
from datetime import timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select

from erp.adapters import spreadsheet
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.admissions import deciding
from erp.modules.admissions.models import (
    AdmissionRound,
    ApplicantGuardian,
    Application,
    Enquiry,
    RoundClass,
)
from erp.modules.audit.public import Event
from erp.modules.organizations import public as organizations

SOURCES = ("phone", "visit", "website", "referral", "advertisement", "other")
BEFORE_OPENING = timedelta(days=183)
HEADINGS = (
    "Number",
    "Name",
    "Class",
    "State",
    "Date of birth",
    "Gender",
    "Parent or guardian",
    "Phone",
    "Applied on",
)


def report(ctx: Context, round_id: UUID) -> dict[str, Any]:
    classes = deciding.seats(ctx, round_id)  # also refuses a round that is not the person's
    return {"classes": classes, "sources": _sources(ctx, ctx.db.get_one(AdmissionRound, round_id))}


def _sources(ctx: Context, round_: AdmissionRound) -> list[dict[str, Any]]:
    """An enquiry counts for a round when it became one of its applications, or, if it has not
    become one, when it asked for a class of the round (or none) while the round was coming."""
    of_round = dict(
        ctx.db.execute(
            select(Application.id, Application.status)
            .join(RoundClass, RoundClass.id == Application.round_class_id)
            .where(RoundClass.round_id == round_.id)
        ).all()
    )
    offered = set(
        ctx.db.scalars(select(RoundClass.class_id).where(RoundClass.round_id == round_.id))
    )
    zone = ZoneInfo(organizations.current(ctx.db).time_zone)
    first = round_.opens_on - BEFORE_OPENING
    enquiries, applications, admitted = Counter[str](), Counter[str](), Counter[str]()
    query = select(Enquiry).where(Enquiry.school_id == round_.school_id)
    for row in ctx.db.scalars(query):
        if row.application_id is not None:
            if row.application_id not in of_round:
                continue
            applications[row.source] += 1
            admitted[row.source] += of_round[row.application_id] == "admitted"
        elif not (
            (row.class_id is None or row.class_id in offered)
            and first <= row.created_at.astimezone(zone).date() <= round_.closes_on
        ):
            continue
        enquiries[row.source] += 1
    return [
        {
            "source": source,
            "enquiries": enquiries[source],
            "applications": applications[source],
            "admitted": admitted[source],
        }
        for source in SOURCES
    ]


def export(ctx: Context, round_id: UUID) -> bytes:
    classes = deciding.seats(ctx, round_id)
    round_ = ctx.db.get_one(AdmissionRound, round_id)
    access.require(
        ctx.grants, "admission.export", access.campus(round_.school_id, round_.campus_id)
    )
    ctx.require_confirmation()
    names = {c["round_class_id"]: c["class_name"] for c in classes}
    query = select(Application).where(
        Application.round_class_id.in_(names), Application.scrubbed_at.is_(None)
    )
    rows = ctx.db.scalars(query.order_by(Application.number)).all()
    main = {
        g.application_id: g
        for g in ctx.db.scalars(
            select(ApplicantGuardian).where(
                ApplicantGuardian.application_id.in_([r.id for r in rows]),
                ApplicantGuardian.is_main,
            )
        )
    }
    zone = ZoneInfo(organizations.current(ctx.db).time_zone)
    table: list[list[Any]] = []
    for row in rows:
        parent = main.get(row.id)
        table.append(
            [
                row.number,
                row.full_name,
                names[row.round_class_id],
                row.status.replace("_", " ").capitalize(),
                row.born_on,
                (row.gender or "").replace("_", " ").capitalize(),
                parent.full_name if parent else None,
                parent.phone if parent else None,
                row.created_at.astimezone(zone).date(),
            ]
        )
    ctx.record(
        Event(
            "admission_list.downloaded",
            "success",
            "admission_round",
            round_.id,
            round_.school_id,
            round_.campus_id,
            new={"round": round_.name, "rows": len(table)},
        )
    )
    return spreadsheet.write("Applications", list(HEADINGS), table)
