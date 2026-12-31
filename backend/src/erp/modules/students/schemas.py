"""Request and response types of contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints

from erp.core.schemas import Input, Name, Output, Reason

Version = Annotated[int, Field(ge=1)]
Email = Annotated[EmailStr, StringConstraints(max_length=254)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=20)]
Number = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


def given(body: BaseModel, *may_be_empty: str) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent" unless it may be empty."""
    values = body.model_dump(exclude_unset=True, exclude={"version", "reason"})
    return {k: v for k, v in values.items() if v is not None or k in may_be_empty}


class Person(Output):
    id: UUID
    full_name: str


class Place(Output):
    """An enrolment: one place in one section between two dates"""

    id: UUID
    admission_id: UUID
    year_id: UUID
    year_name: str
    section_id: UUID
    class_name: str
    section_name: str | None
    campus_id: UUID
    starts_on: date
    ends_on: date
    roll_number: int | None
    version: int


class MainContact(Output):
    full_name: str
    relationship: Literal[
        "mother", "father", "grandparent", "sibling", "relative", "legal_guardian", "other"
    ]
    phone: str | None


class StudentSummary(Output):
    id: UUID
    full_name: str
    photo: str | None
    status: Literal["upcoming", "present", "former"]
    school_id: UUID
    campus_id: UUID
    admission_number: str
    place: Place | None
    house_name: str | None
    birthday: str | None
    main_contact: MainContact | None
    incomplete: bool


class StudentPage(Output):
    items: list[StudentSummary]
    next_cursor: str | None


class StudentSearch(Input):
    text: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
        | None
    ) = None
    school_id: UUID | None = None
    campus_id: UUID | None = None
    year_id: UUID | None = None
    class_id: UUID | None = None
    section_id: UUID | None = None
    status: Literal["upcoming", "present", "former"] | None = None
    without_place: bool | None = None
    incomplete: bool | None = None
    cursor: str | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50


class Personal(Output):
    born_on: date
    gender: Literal["female", "male", "other", "not_stated"]
    mother_tongue: str | None
    nationality: str | None
    previous_school: str | None


class Guardian(Output):
    id: UUID
    full_name: str
    phone: str | None
    other_phone: str | None
    email: str | None
    address: str | None
    occupation: str | None
    language: str | None
    version: int


class GuardianLink(Output):
    id: UUID
    guardian: Guardian
    relationship: Literal[
        "mother", "father", "grandparent", "sibling", "relative", "legal_guardian", "other"
    ]
    is_main: bool
    is_emergency: bool
    shared_with: int
    version: int


class Contacts(Output):
    address: str | None
    guardians: list[GuardianLink]


class TransferCertificate(Output):
    number: str
    issued_on: date
    document_id: UUID | None


class Admission(Output):
    id: UUID
    school_id: UUID
    school_name: str
    campus_id: UUID | None
    number: str | None
    joined_on: date
    last_day: date | None
    status: Literal["upcoming", "present", "former"]
    house_id: UUID | None
    leaving_reason: Literal["completed", "other_school", "moved_away", "other"] | None
    leaving_note: str | None
    certificate: TransferCertificate | None
    other_school: bool
    version: int


class StudentOut(Output):
    id: UUID
    full_name: str
    photo: str | None
    status: Literal["upcoming", "present", "former"]
    birthday: str | None
    place: Place | None
    admission_number: str
    personal: Personal | None
    contacts: Contacts | None
    admissions: list[Admission]
    places: list[Place]
    earlier_only: bool
    can: list[Literal["see_personal", "see_contacts", "see_restricted", "change", "enrol"]]
    version: int


class GuardianInput(Input):
    full_name: Name
    phone: Phone
    other_phone: Phone | None = None
    email: Email | None = None
    address: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
        | None
    ) = None
    occupation: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
        | None
    ) = None
    language: Literal["en", "ta", "hi", "te", "kn", "ml", "mr", "bn", "gu", "pa", "ur"] | None = (
        None
    )


class GuardianLinkInput(Input):
    relationship: Literal[
        "mother", "father", "grandparent", "sibling", "relative", "legal_guardian", "other"
    ]
    guardian_id: UUID | None = None
    guardian: GuardianInput | None = None
    is_main: bool | None = None
    is_emergency: bool | None = None


class GuardianUpdate(Input):
    version: Version
    full_name: Name | None = None
    phone: Phone | None = None
    other_phone: Phone | None = None
    email: Email | None = None
    address: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
        | None
    ) = None
    occupation: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
        | None
    ) = None
    language: Literal["en", "ta", "hi", "te", "kn", "ml", "mr", "bn", "gu", "pa", "ur"] | None = (
        None
    )


class GuardianLinkUpdate(Input):
    version: Version
    relationship: (
        Literal["mother", "father", "grandparent", "sibling", "relative", "legal_guardian", "other"]
        | None
    ) = None
    is_main: bool | None = None
    is_emergency: bool | None = None


class GuardianSearch(Input):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=100)]
    school_id: UUID | None = None


class GuardianMatch(Output):
    guardian: Guardian
    students: list[Person]


class StudentCreate(Input):
    full_name: Name
    born_on: date
    gender: Literal["female", "male", "other", "not_stated"]
    joined_on: date
    campus_id: UUID
    guardians: Annotated[list[GuardianLinkInput], Field(min_length=1, max_length=6)]
    admission_number: Number | None = None
    address: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
        | None
    ) = None
    mother_tongue: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None
    nationality: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None
    previous_school: Name | None = None
    section_id: UUID | None = None
    confirm_duplicate: bool = False


class StudentUpdate(Input):
    version: Version
    full_name: Name | None = None
    born_on: date | None = None
    gender: Literal["female", "male", "other", "not_stated"] | None = None
    address: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
        | None
    ) = None
    mother_tongue: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None
    nationality: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None
    previous_school: Name | None = None
    reason: Reason | None = None


class DuplicateCheck(Input):
    full_name: Name
    born_on: date


class DuplicateResult(Output):
    students: list[StudentSummary]
    others: bool


class Restricted(Output):
    contact_note: str | None
    pen: str | None
    apaar_id: str | None
    social_category: str | None
    offered: list[Literal["pen", "apaar_id", "social_category"]]
    version: int


class RestrictedUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    contact_note: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
        | None
    ) = None
    pen: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)] | None
    ) = None
    apaar_id: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)] | None
    ) = None
    social_category: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None


class PhotoState(Output):
    photo: str


class NextNumber(Output):
    number: str


class AdmissionUpdate(Input):
    version: Version
    number: Number | None = None
    joined_on: date | None = None
    campus_id: UUID | None = None
    house_id: UUID | None = None
    reason: Reason | None = None


class Leaving(Input):
    version: Version
    last_day: date
    reason: Literal["completed", "other_school", "moved_away", "other"]
    note: Reason | None = None


class LeavingCancel(Input):
    version: Version
    reason: Reason


class TransferCertificateInput(Input):
    version: Version
    number: Number
    issued_on: date
    document_id: UUID | None = None
    reason: Reason | None = None


class Readmission(Input):
    campus_id: UUID
    joined_on: date
    admission_number: Number | None = None


class SchoolTransfer(Input):
    version: Version
    last_day: date
    campus_id: UUID
    joined_on: date
    admission_number: Number | None = None
    note: Reason | None = None


class SectionList(Output):
    section_id: UUID
    on: date
    capacity: int | None
    students: list[StudentSummary]
    needs_choices: int


class Enrol(Input):
    student_ids: Annotated[
        list[UUID], Field(min_length=1, max_length=200), AfterValidator(distinct)
    ]
    starts_on: date
    over_capacity: bool = False


class Move(Input):
    version: Version
    section_id: UUID
    starts_on: date
    over_capacity: bool = False


class PlaceUpdate(Input):
    version: Version
    roll_number: Annotated[int, Field(ge=1, le=9999)] | None = None
    starts_on: date | None = None


class RollNumbers(Input):
    order: Literal["name", "admission_number"]
    preview: bool = False


class RollNumber(Output):
    enrolment_id: UUID
    full_name: str
    roll_number: int
    before: int | None


class NamedItem(Output):
    id: UUID
    name: str


class ChoicesOffered(Output):
    combinations: list[NamedItem]
    optional_subjects: list[NamedItem]


class Choices(Output):
    enrolment_id: UUID
    combination_id: UUID | None
    class_subject_ids: list[UUID]
    subjects: list[str]
    offered: ChoicesOffered
    version: int


class ChoicesUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    class_subject_ids: Annotated[list[UUID], AfterValidator(distinct)]
    combination_id: UUID | None = None


class PromotionProposal(Output):
    student_id: UUID
    full_name: str
    enrolment_id: UUID
    decision: Literal["promote", "repeat", "not_continue"] | None
    section_id: UUID | None
    decided: Place | None
    leaves_on: date | None


class PromotionSection(Output):
    id: UUID
    class_name: str
    section_name: str | None
    campus_id: UUID
    is_next_class: bool
    is_same_class: bool
    capacity: int | None
    students: int


class PromotionPlan(Output):
    section_id: UUID
    to_year_id: UUID
    last_class: bool
    students: list[PromotionProposal]
    sections: list[PromotionSection]


class PromotionDecision(Input):
    student_id: UUID
    decision: Literal["promote", "repeat", "not_continue"]
    section_id: UUID | None = None
    leaving_reason: Literal["completed", "other_school", "moved_away", "other"] | None = None


class Promotion(Input):
    to_year_id: UUID
    decisions: Annotated[list[PromotionDecision], Field(min_length=1, max_length=500)]
    preview: bool = False


class PromotionProblem(Output):
    student_id: UUID
    code: str


class PromotionResult(Output):
    saved: bool
    promoted: int
    repeated: int
    not_continuing: int
    undecided: int
    full_sections: list[UUID]
    problems: list[PromotionProblem]


class ImportProblem(Output):
    row: int
    column: str | None
    code: str


class SharedGuardian(Output):
    key: str
    full_name: str
    phone: str
    rows: list[int]
    existing: bool


class ImportOut(Output):
    id: UUID
    campus_id: UUID
    year_id: UUID
    file_name: str
    status: Literal[
        "checking", "problems", "ready", "saving", "saved", "cancelled", "expired", "failed"
    ]
    rows: int | None
    students: int | None
    guardians: int | None
    places: int | None
    problem_count: int | None
    problems: list[ImportProblem]
    left_out: list[int]
    shared_guardians: list[SharedGuardian]
    started_by: str
    created_at: datetime
    version: int


class ImportConfirm(Input):
    version: Version
    separate: Annotated[list[str], AfterValidator(distinct)]


class Export(Input):
    filter: StudentSearch
    columns: Annotated[
        list[
            Literal[
                "admission_number",
                "class",
                "section",
                "roll_number",
                "status",
                "joined_on",
                "house",
                "born_on",
                "gender",
                "mother_tongue",
                "nationality",
                "previous_school",
                "address",
                "guardians",
                "pen",
                "apaar_id",
                "social_category",
            ]
        ],
        Field(min_length=1),
        AfterValidator(distinct),
    ]


class Document(Output):
    id: UUID
    admission_id: UUID
    name: str
    media_type: Literal["application/pdf", "image/jpeg"]
    size: int
    added_by: str
    added_at: datetime


class ConsentPurpose(Output):
    id: UUID
    school_id: UUID
    name: str
    description: str
    status: Literal["active", "inactive"]
    version: int


class ConsentPurposeCreate(Input):
    name: Name
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class ConsentPurposeUpdate(Input):
    version: Version
    name: Name | None = None
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
        | None
    ) = None
    status: Literal["active", "inactive"] | None = None


class ConsentRecord(Output):
    id: UUID
    purpose_id: UUID | None
    purpose_name: str | None
    state: Literal["received", "given", "withdrawn"]
    guardian_name: str
    on: date
    method: Literal["paper", "in_person", "email", "phone"]
    recorded_by: str
    recorded_at: datetime


class ConsentState(Output):
    purpose_id: UUID | None
    name: str | None
    state: Literal["received", "given", "withdrawn"] | None


class Consents(Output):
    present: list[ConsentState]
    history: list[ConsentRecord]


class ConsentCreate(Input):
    guardian_id: UUID
    state: Literal["received", "given", "withdrawn"]
    on: date
    method: Literal["paper", "in_person", "email", "phone"]
    purpose_id: UUID | None = None


class StudentSettings(Output):
    school_id: UUID
    number_prefix: str
    number_digits: int
    next_number: int
    pen: bool
    apaar_id: bool
    social_category: bool
    version: int


class StudentSettingsUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    number_prefix: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=0, max_length=20)] | None
    ) = None
    number_digits: Annotated[int, Field(ge=1, le=8)] | None = None
    next_number: Annotated[int, Field(ge=1, le=99999999)] | None = None
    pen: bool | None = None
    apaar_id: bool | None = None
    social_category: bool | None = None


class House(Output):
    id: UUID
    school_id: UUID
    name: str
    status: Literal["active", "inactive"]
    students: int | None
    version: int


class HouseCreate(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class HouseUpdate(Input):
    version: Version
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
        | None
    ) = None
    status: Literal["active", "inactive"] | None = None


class HouseShare(Input):
    preview: bool = False
    keep_existing: bool = True


class HouseCount(Output):
    house_id: UUID
    name: str
    students: int


class HouseShareResult(Output):
    saved: bool
    houses: list[HouseCount]
