"""Routes of the library. See specs/012-library/contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query, Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.library import catalogue, digital, fines, lending, own
from erp.modules.library import schemas as s
from erp.modules.students.public import download

router = secure_router("Library")
self_router = secure_router("My record")
family_router = secure_router("Library")


@router.get(
    "/library/schools/{school_id}/settings",
    operation_id="getLibrarySettings",
    openapi_extra=allow("library.manage"),
    response_model=s.LibrarySettings,
)
def get_library_settings(ctx: Ctx, school_id: UUID) -> object:
    """Settings."""
    return catalogue.get_settings(ctx, school_id)


@router.put(
    "/library/schools/{school_id}/settings",
    operation_id="saveLibrarySettings",
    openapi_extra=allow("library.manage"),
    response_model=s.LibrarySettings,
)
def save_library_settings(ctx: Ctx, school_id: UUID, body: s.LibrarySettingsBody) -> object:
    """Turn on, fee head, borrowing rules."""
    return catalogue.save_settings(ctx, school_id, body)


@router.get(
    "/library/schools/{school_id}/titles",
    operation_id="listLibraryTitles",
    openapi_extra=allow("library.view"),
    response_model=s.LibraryTitles,
)
def list_library_titles(
    ctx: Ctx, school_id: UUID, q: Annotated[str | None, Query(max_length=100)] = None
) -> object:
    """Search the catalogue."""
    return catalogue.titles(ctx, school_id, q)


@router.post(
    "/library/schools/{school_id}/titles",
    operation_id="addLibraryTitle",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryTitle,
    status_code=201,
)
def add_library_title(ctx: Ctx, school_id: UUID, body: s.LibraryTitleSave) -> object:
    """Add a title."""
    return catalogue.add_title(ctx, school_id, body)


@router.get(
    "/library/titles/{title_id}",
    operation_id="getLibraryTitle",
    openapi_extra=allow("library.view"),
    response_model=s.LibraryTitleDetail,
)
def get_library_title(ctx: Ctx, title_id: UUID) -> object:
    """A title and its copies."""
    return catalogue.title(ctx, title_id)


@router.put(
    "/library/titles/{title_id}",
    operation_id="saveLibraryTitle",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryTitle,
)
def save_library_title(ctx: Ctx, title_id: UUID, body: s.LibraryTitleSave) -> object:
    """Change a title."""
    return catalogue.save_title(ctx, title_id, body)


@router.post(
    "/library/titles/{title_id}/copies",
    operation_id="addLibraryCopies",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryTitleDetail,
    status_code=201,
)
def add_library_copies(ctx: Ctx, title_id: UUID, body: s.LibraryCopyAdd) -> object:
    """Add copies."""
    return catalogue.add_copies(ctx, title_id, body)


@router.put(
    "/library/copies/{copy_id}",
    operation_id="changeLibraryCopy",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryCopy,
)
def change_library_copy(ctx: Ctx, copy_id: UUID, body: s.LibraryCopyChange) -> object:
    """Withdraw, restore or found."""
    return catalogue.change_copy(ctx, copy_id, body)


@router.get(
    "/library/titles/{title_id}/labels",
    operation_id="getLibraryLabels",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryLabels,
)
def get_library_labels(ctx: Ctx, title_id: UUID) -> object:
    """Numbers to print."""
    return catalogue.labels(ctx, title_id)


@router.post(
    "/library/campuses/{campus_id}/imports",
    operation_id="importLibraryBooks",
    openapi_extra=allow("library.manage", large=True),
    response_model=s.LibraryImportResult,
)
def import_library_books(ctx: Ctx, campus_id: UUID, body: s.LibraryImport) -> object:
    """Check or save a file."""
    return catalogue.import_books(ctx, campus_id, body)


@router.get(
    "/library/campuses/{campus_id}/borrowers",
    operation_id="findLibraryBorrowers",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryBorrowers,
)
def find_library_borrowers(
    ctx: Ctx, campus_id: UUID, q: Annotated[str, Query(max_length=100)]
) -> object:
    """Find a student or staff member."""
    return lending.find(ctx, campus_id, q)


@router.post(
    "/library/campuses/{campus_id}/cards",
    operation_id="getLibraryCard",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryCard,
)
def get_library_card(ctx: Ctx, campus_id: UUID, body: s.LibraryWho) -> object:
    """What a borrower has."""
    return lending.card(ctx, campus_id, body)


@router.get(
    "/library/campuses/{campus_id}/loans",
    operation_id="listLibraryLoans",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryLoans,
)
def list_library_loans(
    ctx: Ctx, campus_id: UUID, show: Literal["out", "overdue", "left"] | None = None
) -> object:
    """Out, overdue or held by people who left."""
    return lending.loans(ctx, campus_id, show)


@router.post(
    "/library/campuses/{campus_id}/loans",
    operation_id="lendLibraryCopy",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryLoan,
    status_code=201,
)
def lend_library_copy(ctx: Ctx, campus_id: UUID, body: s.LibraryLend) -> object:
    """Lend."""
    return lending.lend(ctx, campus_id, body)


@router.post(
    "/library/campuses/{campus_id}/returns",
    operation_id="returnLibraryCopy",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryReturned,
)
def return_library_copy(ctx: Ctx, campus_id: UUID, body: s.LibraryReturn) -> object:
    """Return."""
    return lending.give_back(ctx, campus_id, body)


@router.post(
    "/library/loans/{loan_id}/renewals",
    operation_id="renewLibraryLoan",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryLoan,
)
def renew_library_loan(ctx: Ctx, loan_id: UUID, body: s.LibraryRenew) -> object:
    """Renew."""
    return lending.renew(ctx, loan_id, body)


@router.put(
    "/library/loans/{loan_id}",
    operation_id="correctLibraryLoan",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryLoan,
)
def correct_library_loan(ctx: Ctx, loan_id: UUID, body: s.LibraryLoanCorrection) -> object:
    """Correct the due date."""
    return lending.correct(ctx, loan_id, body)


@router.post(
    "/library/loans/{loan_id}/problem",
    operation_id="reportLibraryProblem",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryReturned,
)
def report_library_problem(ctx: Ctx, loan_id: UUID, body: s.LibraryProblem) -> object:
    """Lost or damaged."""
    return lending.problem(ctx, loan_id, body)


@router.get(
    "/library/campuses/{campus_id}/charges",
    operation_id="listLibraryCharges",
    openapi_extra=allow("library.view"),
    response_model=s.LibraryCharges,
)
def list_library_charges(ctx: Ctx, campus_id: UUID) -> object:
    """Fines and replacement charges."""
    return fines.listed(ctx, campus_id)


@router.post(
    "/library/charges/{charge_id}/actions",
    operation_id="actOnLibraryCharge",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryCharge,
)
def act_on_library_charge(ctx: Ctx, charge_id: UUID, body: s.LibraryChargeAction) -> object:
    """Mark paid or ask to waive."""
    return fines.act(ctx, charge_id, body)


@router.post(
    "/library/charges/{charge_id}/decision",
    operation_id="decideLibraryCharge",
    openapi_extra=allow("library.approve"),
    response_model=s.LibraryCharge,
)
def decide_library_charge(ctx: Ctx, charge_id: UUID, body: s.LibraryDecision) -> object:
    """Approve or refuse a waiver."""
    return fines.decide(ctx, charge_id, body)


@router.get(
    "/library/campuses/{campus_id}/reservations",
    operation_id="listLibraryReservations",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryReservations,
)
def list_library_reservations(ctx: Ctx, campus_id: UUID) -> object:
    """The queues."""
    return lending.reservations(ctx, campus_id)


@router.post(
    "/library/campuses/{campus_id}/reservations",
    operation_id="reserveLibraryTitle",
    openapi_extra=allow("library.lend"),
    response_model=s.LibraryReservation,
    status_code=201,
)
def reserve_library_title(ctx: Ctx, campus_id: UUID, body: s.LibraryReserve) -> object:
    """Reserve for a borrower."""
    return lending.reserve(ctx, campus_id, body)


@router.delete(
    "/library/reservations/{reservation_id}",
    operation_id="cancelLibraryReservation",
    openapi_extra=allow("library.lend"),
    status_code=204,
    response_class=Response,
)
def cancel_library_reservation(ctx: Ctx, reservation_id: UUID) -> Response:
    """Cancel."""
    lending.cancel(ctx, reservation_id)
    return Response(status_code=204)


@router.get(
    "/library/campuses/{campus_id}/stock-checks",
    operation_id="listLibraryStockChecks",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryStockChecks,
)
def list_library_stock_checks(ctx: Ctx, campus_id: UUID) -> object:
    """Stock checks."""
    return catalogue.checks(ctx, campus_id)


@router.post(
    "/library/campuses/{campus_id}/stock-checks",
    operation_id="startLibraryStockCheck",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryStockCheck,
    status_code=201,
)
def start_library_stock_check(ctx: Ctx, campus_id: UUID) -> object:
    """Start."""
    return catalogue.start_check(ctx, campus_id)


@router.post(
    "/library/stock-checks/{check_id}/scans",
    operation_id="scanLibraryStock",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryScanned,
)
def scan_library_stock(ctx: Ctx, check_id: UUID, body: s.LibraryScan) -> object:
    """Scan a copy."""
    return catalogue.scan(ctx, check_id, body)


@router.post(
    "/library/stock-checks/{check_id}/actions",
    operation_id="closeLibraryStockCheck",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryStockCheck,
)
def close_library_stock_check(ctx: Ctx, check_id: UUID, body: s.LibraryCheckAction) -> object:
    """Close."""
    return catalogue.close_check(ctx, check_id, body)


@router.post(
    "/library/stock-checks/{check_id}/write-off",
    operation_id="writeOffLibraryStock",
    openapi_extra=allow("library.approve"),
    response_model=s.LibraryStockCheck,
)
def write_off_library_stock(ctx: Ctx, check_id: UUID, body: s.LibraryDecision) -> object:
    """Approve the missing as lost."""
    return catalogue.write_off(ctx, check_id, body)


@router.get(
    "/library/campuses/{campus_id}/report",
    operation_id="getLibraryReport",
    openapi_extra=allow("library.view"),
    response_model=s.LibraryReport,
)
def get_library_report(
    ctx: Ctx,
    campus_id: UUID,
    first: Annotated[date, Query(alias="from")],
    last: Annotated[date, Query(alias="to")],
) -> object:
    """Figures without borrower names."""
    return digital.report(ctx, campus_id, first, last)


@router.get(
    "/library/schools/{school_id}/digital",
    operation_id="listLibraryDigital",
    openapi_extra=allow("library.manage"),
    response_model=s.LibraryDigitalItems,
)
def list_library_digital(ctx: Ctx, school_id: UUID) -> object:
    """Digital items."""
    return digital.listed(ctx, school_id)


@router.post(
    "/library/schools/{school_id}/digital",
    operation_id="addLibraryDigital",
    openapi_extra=allow("library.manage", large=True),
    response_model=s.LibraryDigital,
    status_code=201,
)
def add_library_digital(ctx: Ctx, school_id: UUID, body: s.LibraryDigitalSave) -> object:
    """Add a file or link."""
    return digital.add(ctx, school_id, body)


@router.delete(
    "/library/digital/{item_id}",
    operation_id="removeLibraryDigital",
    openapi_extra=allow("library.manage"),
    status_code=204,
    response_class=Response,
)
def remove_library_digital(ctx: Ctx, item_id: UUID) -> Response:
    """Remove."""
    digital.remove(ctx, item_id)
    return Response(status_code=204)


@self_router.get(
    "/me/library",
    operation_id="getMyLibrary",
    openapi_extra=allow("session"),
    response_model=s.LibraryMine,
)
def get_my_library(ctx: Ctx) -> object:
    """My loans and items for staff."""
    return own.mine(ctx)


@self_router.get(
    "/me/library/digital/{item_id}/file",
    operation_id="getMyLibraryFile",
    openapi_extra=allow("session"),
    response_class=Response,
)
def get_my_library_file(ctx: Ctx, item_id: UUID) -> Response:
    """Open a staff item."""
    return download(*own.my_file(ctx, item_id))


@family_router.get(
    "/family/children/{student_id}/library",
    operation_id="getChildLibrary",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyLibrary,
)
def get_child_library(ctx: Ctx, student_id: UUID) -> object:
    """Own child's library."""
    return own.family(ctx, student_id)


@family_router.get(
    "/family/children/{student_id}/library/titles",
    operation_id="searchChildLibrary",
    openapi_extra=allow("guardian"),
    response_model=s.LibraryFamilyTitles,
)
def search_child_library(
    ctx: Ctx, student_id: UUID, q: Annotated[str | None, Query(max_length=100)] = None
) -> object:
    """Search the child's library."""
    return own.search(ctx, student_id, q)


@family_router.post(
    "/family/children/{student_id}/library/reservations",
    operation_id="reserveForChild",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyLibrary,
    status_code=201,
)
def reserve_for_child(ctx: Ctx, student_id: UUID, body: s.LibraryFamilyReserve) -> object:
    """Reserve."""
    return own.reserve(ctx, student_id, body)


@family_router.delete(
    "/family/children/{student_id}/library/reservations/{reservation_id}",
    operation_id="cancelForChild",
    openapi_extra=allow("guardian"),
    status_code=204,
    response_class=Response,
)
def cancel_for_child(ctx: Ctx, student_id: UUID, reservation_id: UUID) -> Response:
    """Cancel."""
    own.cancel(ctx, student_id, reservation_id)
    return Response(status_code=204)


@family_router.get(
    "/family/children/{student_id}/library/digital/{item_id}/file",
    operation_id="getChildLibraryFile",
    openapi_extra=allow("guardian"),
    response_class=Response,
)
def get_child_library_file(ctx: Ctx, student_id: UUID, item_id: UUID) -> Response:
    """Open a family item."""
    return download(*own.family_file(ctx, student_id, item_id))
