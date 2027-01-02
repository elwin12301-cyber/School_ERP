"""Request and response shapes. See specs/012-library/contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from erp.core.schemas import Input, Output, Reason

Version = Annotated[int, Field(ge=0)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Number = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9./-]{1,30}$")]
Money = Annotated[int, Field(ge=0, le=100_000_000)]
Link = Annotated[str, StringConstraints(max_length=500, pattern=r"^https://\S+$")]


class LibraryRule(Input):
    books: Annotated[int, Field(ge=0, le=50)]
    days: Annotated[int, Field(ge=1, le=365)]
    renewals: Annotated[int, Field(ge=0, le=10)]
    fine_per_day: Money
    highest_fine: Money | None = None


class LibrarySettings(Output):
    enabled: bool
    fee_head_id: UUID | None = None
    students: LibraryRule
    staff: LibraryRule
    skip_holidays: bool
    hold_days: int
    version: int


class LibrarySettingsBody(Input):
    enabled: bool
    fee_head_id: UUID | None = None
    students: LibraryRule
    staff: LibraryRule
    skip_holidays: bool
    hold_days: Annotated[int, Field(ge=1, le=30)]
    version: Version


class LibraryTitle(Output):
    id: UUID
    name: str
    authors: str
    subject: str
    language: str
    isbn: str | None = None
    publisher: str | None = None
    copies: int
    free: int
    version: int


class LibraryTitles(Output):
    items: list[LibraryTitle]


class LibraryTitleSave(Input):
    name: Name
    authors: Name
    subject: Name
    language: Name
    isbn: Name | None = None
    publisher: Name | None = None
    version: Version = 0


class LibraryCopy(Output):
    id: UUID
    campus_id: UUID
    number: str
    state: str
    price: int | None = None
    reason: str | None = None
    version: int


class LibraryTitleDetail(Output):
    title: LibraryTitle
    items: list[LibraryCopy]


class LibraryCopyAdd(Input):
    """Either the numbers, or how many to number by the system."""

    campus_id: UUID
    numbers: list[Number] = Field(max_length=200)
    count: Annotated[int, Field(ge=1, le=200)] | None = None
    price: Money | None = None


class LibraryCopyChange(Input):
    action: Literal["withdraw", "restore", "found"]
    reason: Reason
    version: Version


class LibraryLabel(Output):
    number: str
    title: str


class LibraryLabels(Output):
    items: list[LibraryLabel]


class LibraryImport(Input):
    file_name: Name
    file_base64: Annotated[str, Field(max_length=14_000_000)]
    save: bool


class LibraryImportFault(Output):
    row: int
    column: str
    code: str


class LibraryImportResult(Output):
    saved: bool
    titles: int
    copies: int
    faults: list[LibraryImportFault]


class LibraryBorrower(Output):
    student_id: UUID | None = None
    staff_id: UUID | None = None
    name: str
    detail: str
    left: bool


class LibraryBorrowers(Output):
    items: list[LibraryBorrower]


class LibraryWho(Input):
    student_id: UUID | None = None
    staff_id: UUID | None = None


class LibraryLoan(Output):
    id: UUID
    copy_id: UUID
    number: str
    title: str
    borrower: LibraryBorrower
    lent_on: date
    due_on: date
    renewals: int
    returned_on: date | None = None
    overdue: bool
    version: int


class LibraryLoans(Output):
    items: list[LibraryLoan]


class LibraryCharge(Output):
    id: UUID
    loan_id: UUID
    title: str
    borrower: LibraryBorrower
    kind: str
    amount: int
    state: str
    on: date
    version: int


class LibraryCharges(Output):
    items: list[LibraryCharge]


class LibraryReservation(Output):
    id: UUID
    title_id: UUID
    title: str
    borrower: LibraryBorrower
    asked_on: date
    state: str
    held_until: date | None = None
    number: str | None = None


class LibraryReservations(Output):
    items: list[LibraryReservation]


class LibraryCard(Output):
    borrower: LibraryBorrower
    limit: int
    loans: list[LibraryLoan]
    charges: list[LibraryCharge]
    reservations: list[LibraryReservation]


class LibraryLend(Input):
    number: Number
    student_id: UUID | None = None
    staff_id: UUID | None = None
    reason: Reason | None = None


class LibraryReturn(Input):
    number: Number


class LibraryReturned(Output):
    loan: LibraryLoan
    charge: LibraryCharge | None = None
    held_for: LibraryBorrower | None = None


class LibraryRenew(Input):
    version: Version


class LibraryLoanCorrection(Input):
    due_on: date
    reason: Reason
    version: Version


class LibraryProblem(Input):
    kind: Literal["lost", "damaged"]
    amount: Money | None = None
    reason: Reason
    version: Version


class LibraryChargeAction(Input):
    action: Literal["charge", "paid", "waive"]
    reason: Reason | None = None
    version: Version


class LibraryDecision(Input):
    approve: bool
    version: Version


class LibraryReserve(Input):
    title_id: UUID
    student_id: UUID | None = None
    staff_id: UUID | None = None


class LibraryStockCheck(Output):
    id: UUID
    campus_id: UUID
    started_on: date
    closed: bool
    expected: int
    seen: int
    missing: list[LibraryCopy]
    approved: bool
    version: int


class LibraryStockChecks(Output):
    items: list[LibraryStockCheck]


class LibraryScan(Input):
    number: Number


class LibraryScanned(Output):
    number: str
    title: str
    note: str | None = None


class LibraryCheckAction(Input):
    action: Literal["close"]
    version: Version


class LibraryCount(Output):
    name: str
    count: int


class LibraryReport(Output):
    lent: int
    returned: int
    out: int
    overdue: int
    fines_charged: int
    popular: list[LibraryCount]
    subjects: list[LibraryCount]


class LibraryDigital(Output):
    id: UUID
    name: str
    subject: str
    link: str | None = None
    file: bool
    staff: bool
    families: bool


class LibraryDigitalItems(Output):
    items: list[LibraryDigital]


class LibraryDigitalSave(Input):
    name: Name
    subject: Name
    link: Link | None = None
    file_name: Name | None = None
    file_base64: Annotated[str, Field(max_length=14_000_000)] | None = None
    staff: bool
    families: bool
    may_share: bool


class LibraryMine(Output):
    loans: list[LibraryLoan]
    charges: list[LibraryCharge]
    digital: list[LibraryDigital]


class LibraryFamilyTitle(Output):
    id: UUID
    name: str
    authors: str
    free: int


class LibraryFamilyTitles(Output):
    items: list[LibraryFamilyTitle]


class LibraryFamilyLoan(Output):
    title: str
    lent_on: date
    due_on: date
    returned_on: date | None = None
    overdue: bool


class LibraryFamilyReservation(Output):
    id: UUID
    title: str
    state: str
    held_until: date | None = None


class LibraryFamilyCharge(Output):
    title: str
    kind: str
    amount: int
    state: str


class FamilyLibrary(Output):
    loans: list[LibraryFamilyLoan]
    reservations: list[LibraryFamilyReservation]
    charges: list[LibraryFamilyCharge]
    digital: list[LibraryDigital]


class LibraryFamilyReserve(Input):
    title_id: UUID
