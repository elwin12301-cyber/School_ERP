"""Salaries and salary slips. See contracts/openapi.yaml."""

from uuid import UUID

from fastapi import Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import pay_setup, payroll
from erp.modules.hr import schemas as s
from erp.modules.hr.routes_records import _attachment

router = secure_router("Payroll")
PARTS = "/hr/schools/{school_id}/salary-parts"
RATES = "/hr/schools/{school_id}/rates"
SALARIES = "/hr/staff/{staff_id}/salaries"
IDENTITY = "/hr/staff/{staff_id}/identity"
ADVANCES = "/hr/staff/{staff_id}/advances"
MONTHS = "/hr/schools/{school_id}/payroll"
SPREADSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get(
    "/hr/schools/{school_id}/payroll-staff",
    operation_id="listPayrollStaff",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.PayStaff,
)
def list_staff(ctx: Ctx, school_id: UUID) -> object:
    """People to pay."""
    return pay_setup.staff(ctx, school_id)


@router.get(
    PARTS,
    operation_id="listSalaryParts",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Parts,
)
def list_parts(ctx: Ctx, school_id: UUID) -> object:
    """Parts of a salary."""
    return pay_setup.parts(ctx, school_id)


@router.put(
    PARTS,
    operation_id="saveSalaryPart",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Part,
)
def save_part(ctx: Ctx, school_id: UUID, body: s.PartSave) -> object:
    """Add or change a part."""
    return pay_setup.save_part(ctx, school_id, body)


@router.get(
    RATES,
    operation_id="listRates",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.RateSets,
)
def list_rates(ctx: Ctx, school_id: UUID) -> object:
    """Rates the school confirmed."""
    return pay_setup.rates(ctx, school_id)


@router.post(
    RATES, operation_id="addRates", openapi_extra=allow("payroll.prepare"), response_model=s.RateSet
)
def add_rates(ctx: Ctx, school_id: UUID, body: s.RateSave) -> object:
    """Confirm rates from a date."""
    return pay_setup.add_rates(ctx, school_id, body)


@router.get(
    SALARIES,
    operation_id="listSalaries",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Salaries,
)
def list_salaries(ctx: Ctx, staff_id: UUID) -> object:
    """Salary history of a person."""
    return pay_setup.salaries(ctx, staff_id)


@router.post(
    SALARIES,
    operation_id="setSalary",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Salary,
)
def set_salary(ctx: Ctx, staff_id: UUID, body: s.SalarySave) -> object:
    """A salary from a date."""
    return pay_setup.set_salary(ctx, staff_id, body)


@router.get(
    IDENTITY,
    operation_id="getStaffIdentity",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Private,
)
def get_identity(ctx: Ctx, staff_id: UUID) -> object:
    """Identity and bank numbers."""
    return pay_setup.identity_numbers(ctx, staff_id)


@router.put(
    IDENTITY,
    operation_id="saveStaffIdentity",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Private,
)
def save_identity(ctx: Ctx, staff_id: UUID, body: s.PrivateSave) -> object:
    """Change them."""
    return pay_setup.save_identity(ctx, staff_id, body)


@router.get(
    ADVANCES,
    operation_id="listAdvances",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Advances,
)
def list_advances(ctx: Ctx, staff_id: UUID) -> object:
    """Advances of a person."""
    return pay_setup.advances(ctx, staff_id)


@router.post(
    ADVANCES,
    operation_id="addAdvance",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Advance,
)
def add_advance(ctx: Ctx, staff_id: UUID, body: s.AdvanceSave) -> object:
    """Lend money."""
    return pay_setup.add_advance(ctx, staff_id, body)


@router.patch(
    "/hr/advances/{advance_id}",
    operation_id="updateAdvance",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Advance,
)
def update_advance(ctx: Ctx, advance_id: UUID, body: s.AdvanceUpdate) -> object:
    """Change the monthly part, or close it."""
    return pay_setup.update_advance(ctx, advance_id, body)


@router.get(
    MONTHS,
    operation_id="listPayrollMonths",
    openapi_extra=allow("session"),
    response_model=s.PayMonths,
)
def list_months(ctx: Ctx, school_id: UUID) -> object:
    """Months of salaries, for those who prepare or approve."""
    return payroll.months(ctx, school_id)


@router.post(
    MONTHS,
    operation_id="preparePayroll",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.PayMonthDetail,
)
def prepare(ctx: Ctx, school_id: UUID, body: s.Prepare) -> object:
    """Work out a month, again if it is still a draft."""
    return payroll.prepare(ctx, school_id, body)


@router.get(
    "/hr/payroll/{month_id}",
    operation_id="getPayrollMonth",
    openapi_extra=allow("session"),
    response_model=s.PayMonthDetail,
)
def get_month(ctx: Ctx, month_id: UUID) -> object:
    """One month with its slips, for those who prepare or approve."""
    return payroll.view(ctx, month_id)


@router.put(
    "/hr/payroll/{month_id}/staff/{staff_id}",
    operation_id="savePayrollInput",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.Slip,
)
def save_input(ctx: Ctx, month_id: UUID, staff_id: UUID, body: s.InputSave) -> object:
    """Typed amounts of one person."""
    return payroll.save_input(ctx, month_id, staff_id, body)


@router.post(
    "/hr/payroll/{month_id}/approve",
    operation_id="approvePayroll",
    openapi_extra=allow("payroll.approve"),
    response_model=s.PayMonth,
)
def approve(ctx: Ctx, month_id: UUID, body: s.VersionOnly) -> object:
    """Approve the month."""
    return payroll.approve(ctx, month_id, body)


@router.post(
    "/hr/payroll/{month_id}/paid",
    operation_id="markPayrollPaid",
    openapi_extra=allow("payroll.prepare"),
    response_model=s.PayMonth,
)
def mark_paid(ctx: Ctx, month_id: UUID, body: s.Paid) -> object:
    """Mark it as paid."""
    return payroll.paid(ctx, month_id, body)


@router.get(
    "/hr/payroll/{month_id}/bank-file",
    operation_id="downloadBankFile",
    openapi_extra=allow("payroll.prepare"),
    response_class=Response,
    responses={200: {"content": {SPREADSHEET: {}}}},
)
def bank_file(ctx: Ctx, month_id: UUID) -> Response:
    """Accounts and amounts, as a spreadsheet."""
    data, name = payroll.bank_file(ctx, month_id)
    return _attachment(data, SPREADSHEET, name)


@router.get(
    "/me/staff/slips",
    operation_id="listMySlips",
    openapi_extra=allow("session"),
    response_model=s.SlipList,
)
def my_slips(ctx: Ctx) -> object:
    """My salary slips."""
    return payroll.my_slips(ctx)


@router.get(
    "/me/staff/slips/{slip_id}",
    operation_id="getMySlip",
    openapi_extra=allow("session"),
    response_model=s.Slip,
)
def my_slip(ctx: Ctx, slip_id: UUID) -> object:
    """One of my slips."""
    return payroll.my_slip(ctx, slip_id)


@router.get(
    "/me/staff/slips/{slip_id}/file",
    operation_id="downloadMySlip",
    openapi_extra=allow("session"),
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def my_slip_file(ctx: Ctx, slip_id: UUID) -> Response:
    """The slip as a file."""
    data, name = payroll.my_slip_file(ctx, slip_id)
    return _attachment(data, "application/pdf", name)
