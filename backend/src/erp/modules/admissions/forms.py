"""What the office and families share when an application is made."""

import secrets
from datetime import date
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from erp.core import clock
from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.admissions import reach, rounds
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import (
    AdmissionRound,
    ApplicantGuardian,
    Application,
    RoundClass,
)
from erp.modules.students import public as students

# Without 0, O, 1, I and L, which people confuse.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 12
PLAIN = (
    "previous_school",
    "previous_class",
    "address",
    "mother_tongue",
    "nationality",
)


def today(ctx: Context) -> date:
    return clock.now().astimezone(ZoneInfo(ctx.organization.time_zone)).date()


def new_code() -> tuple[str, bytes]:
    """The code as the family reads it, and what is kept of it."""
    code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
    return "-".join(code[i : i + 4] for i in range(0, CODE_LENGTH, 4)), code_hash(code)


def code_hash(code: str) -> bytes:
    plain = "".join(c for c in code.upper() if c.isalnum())
    return reach.digest(plain)


def offered(
    ctx: Context, school_id: UUID, round_class_id: UUID
) -> tuple[RoundClass, AdmissionRound]:
    row = ctx.db.execute(
        select(RoundClass, AdmissionRound)
        .join(AdmissionRound, AdmissionRound.id == RoundClass.round_id)
        .where(RoundClass.id == round_class_id, RoundClass.school_id == school_id)
    ).one_or_none()
    if row is None:
        raise invalid("round_class_id", "unknown")
    return row[0], row[1]


def guardians(ctx: Context, given: list[s.Guardian]) -> list[dict[str, Any]]:
    """Checked, with phone numbers in one form and exactly one main contact."""
    mains = [i for i, g in enumerate(given) if g.is_main]
    if len(mains) > 1:
        raise invalid("guardians", "one_main_contact")
    main = mains[0] if mains else 0
    found = []
    for position, guardian in enumerate(given):
        number = students.phone(guardian.phone)
        if number is None:
            raise invalid("guardians", "invalid_phone")
        relationship = guardian.relationship
        found.append(
            {
                "position": position,
                "full_name": guardian.name,
                "relationship": "legal_guardian" if relationship == "guardian" else relationship,
                "phone": number,
                "email": guardian.email or None,
                "address": guardian.address or None,
                "occupation": guardian.occupation or None,
                "is_main": position == main,
            }
        )
    return found


def save_guardians(ctx: Context, application_id: UUID, values: list[dict[str, Any]]) -> None:
    ctx.db.execute(
        delete(ApplicantGuardian).where(ApplicantGuardian.application_id == application_id)
    )
    for value in values:
        ctx.db.add(
            ApplicantGuardian(
                id=uuid7(),
                organization_id=ctx.organization.id,
                application_id=application_id,
                **value,
            )
        )


def check_child(ctx: Context, school_id: UUID, born_on: date, social_category: str | None) -> None:
    students.check_birth(born_on, today(ctx))
    if social_category and not students.asks_social_category(ctx, school_id):
        raise invalid("social_category", "not_offered")


def create(
    ctx: Context,
    school_id: UUID,
    body: s.Child,
    place: tuple[RoundClass, AdmissionRound],
    **how: Any,
) -> tuple[Application, str]:
    """Save a checked application with its number. Returns the code, which is not kept."""
    offered_class, round_ = place
    check_child(ctx, school_id, body.born_on, body.social_category)
    family = guardians(ctx, body.guardians)
    reach.lock(ctx, school_id)
    notice = rounds.latest_notice(ctx, school_id)
    if notice is None:
        raise conflict("notice_missing")
    if body.notice_number != notice.number:
        raise conflict("changed")  # the family has not read the text now in force
    settings = reach.settings(ctx, school_id)
    number = f"{settings.number_prefix}-{today(ctx).year}-{settings.next_number:04d}"
    settings.next_number += 1
    ctx.db.add(settings)
    code, hashed = new_code()
    row = Application(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=round_.campus_id,
        round_class_id=offered_class.id,
        number=number,
        full_name=body.full_name,
        search_name=students.search_form(body.full_name),
        born_on=body.born_on,
        gender=body.gender,
        social_category=body.social_category or None,
        notice_id=notice.id,
        consented_at=clock.now(),
        code_hash=hashed,
        **{f: getattr(body, f) or None for f in PLAIN},
        **how,
    )
    ctx.db.add(row)
    ctx.db.flush()
    save_guardians(ctx, row.id, family)
    ctx.db.flush()
    return row, code
