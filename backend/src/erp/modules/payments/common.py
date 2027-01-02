"""What every part of payments needs."""

from typing import Any
from uuid import UUID

from erp.adapters import payments as providers
from erp.adapters.payments.base import Keys, Provider
from erp.core.errors import conflict, not_found
from erp.core.request_context import Context, unattended_context
from erp.modules.access import public as access
from erp.modules.admissions import public as admissions
from erp.modules.audit.public import Event
from erp.modules.fees import public as fees
from erp.modules.identity import public as identity
from erp.modules.payments.models import PaymentAccount, PaymentAttempt
from erp.modules.students import public as students


def provider_of(account: PaymentAccount) -> Provider:
    return providers.by_name(account.provider)


def keys_of(account: PaymentAccount) -> Keys:
    return Keys(account.key_id, identity.cipher().decrypt(account.key_secret).decode())


def as_provider(ctx: Context) -> Context:
    """Entries caused by the provider's answer have no person, whoever made the system ask."""
    work = unattended_context(ctx.db, ctx.operation, fees.PROVIDER)
    work.request_id = ctx.request_id
    return work


def require(ctx: Context, school_id: UUID, code: str = "payment.view") -> None:
    """Payments belong to a whole school. A school that the person cannot see does not exist."""
    scope = access.school(school_id)
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.allows("payment.view", scope):
        raise not_found()
    if not ctx.grants.allows(code, scope):
        raise access.denied(code, scope)


def require_open(ctx: Context, school_id: UUID) -> None:
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def record(
    ctx: Context, action: str, school_id: UUID, student_id: UUID | None = None, **new: Any
) -> None:
    """An event about a school's payments, and about the student if there is one."""
    found = students.at_school(ctx, [student_id] if student_id else [], school_id)
    if student_id in found:
        students.record(ctx, found[student_id], action, new=new)
    else:
        ctx.record(Event(action, school_id=school_id, new=new))


def lock_payer(ctx: Context, student_id: UUID | None, application_id: UUID | None) -> None:
    """Of the student, or of the application. A confirmation at the same moment comes first."""
    if student_id:
        students.lock(ctx, [student_id])
    elif application_id:
        admissions.lock(ctx, application_id)


def record_attempt(ctx: Context, action: str, attempt: PaymentAttempt, **new: Any) -> None:
    if attempt.application_id:
        admissions.record(ctx, attempt.application_id, action, attempt.lines["kind"], **new)
    else:
        record(ctx, action, attempt.school_id, attempt.student_id, **new)
