"""Request and response types of contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output

YearStatus = Literal["planned", "current", "closed", "reopened"]
Version = Annotated[int, Field(ge=1)]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


def given(body: BaseModel, *may_be_empty: str) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent" unless it may be empty."""
    values = body.model_dump(exclude_unset=True, exclude={"version", "terms"})
    return {k: v for k, v in values.items() if v is not None or k in may_be_empty}


class TermOut(Output):
    id: UUID
    name: str
    starts_on: date
    ends_on: date


class TermInput(Input):
    name: Name
    starts_on: date
    ends_on: date


class TermChange(TermInput):
    id: UUID | None = None


class YearOut(Output):
    id: UUID
    school_id: UUID
    name: str
    starts_on: date
    ends_on: date
    status: YearStatus
    ended: bool
    current_term_id: UUID | None
    terms: list[TermOut]
    version: int


class YearCreate(Input):
    name: Name
    starts_on: date
    ends_on: date
    terms: Annotated[list[TermInput], Field(max_length=12)] = []


class YearUpdate(Input):
    version: Version
    name: Name | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    terms: Annotated[list[TermChange], Field(max_length=12)] | None = None


class MakeCurrent(Input):
    version: Version
    closes_year_id: UUID | None
    undecided_students: Annotated[int, Field(ge=0)] = 0


class YearCopy(YearCreate):
    include: Annotated[
        list[Literal["class_subjects", "sections", "teachers"]], AfterValidator(distinct)
    ]
    preview: bool = False


class LeftOut(Output):
    kind: Literal["class", "subject", "combination", "section", "teacher"]
    name: str
    reason: Literal["inactive", "campus_inactive", "staff_not_available"]


class YearCopyResult(Output):
    year: YearOut | None
    classes: int
    class_subjects: int
    combinations: int
    sections: int
    teachers: int
    left_out: list[LeftOut]


class SectionGap(Output):
    section_id: UUID
    class_name: str
    board_name: str
    section_name: str | None
    campus_id: UUID
    needs_class_teacher: bool
    subjects_without_teacher: int


class ProgressOut(Output):
    boards: int
    classes: int
    subjects: int
    sections: int
    classes_without_sections: int
    classes_without_subjects: int
    sections_without_class_teacher: int | None
    subjects_without_teacher: int | None
    sections_needing_teachers: list[SectionGap]


ActiveStatus = Literal["active", "inactive"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]


class BoardSuggestion(Output):
    key: str
    name: str


class SuggestionsOut(Output):
    boards: list[BoardSuggestion]
    classes: list[str]


class BoardOut(Output):
    id: UUID
    school_id: UUID
    name: str
    board_key: str | None
    version: int


class BoardCreate(Input):
    name: Name
    board_key: str | None = None


class BoardUpdate(Input):
    version: Version
    name: Name


class ClassOut(Output):
    id: UUID
    school_id: UUID
    board_id: UUID
    board_name: str
    name: str
    position: int
    status: ActiveStatus
    version: int


class ClassesCreate(Input):
    names: Annotated[list[Name], Field(min_length=1, max_length=50)]
    board_id: UUID | None = None


class ClassUpdate(Input):
    version: Version
    name: Name | None = None
    board_id: UUID | None = None
    status: ActiveStatus | None = None


class ClassOrder(Input):
    class_ids: Annotated[list[UUID], Field(min_length=1), AfterValidator(distinct)]


SectionName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Capacity = Annotated[int, Field(ge=1, le=500)]


class SectionInput(Input):
    name: SectionName | None = None
    capacity: Capacity | None = None
    medium: Short | None = None
    room: Short | None = None


class SectionsCreate(Input):
    class_id: UUID
    campus_id: UUID
    sections: Annotated[list[SectionInput], Field(min_length=1, max_length=26)]


class SectionUpdate(SectionInput):
    version: Version
    status: ActiveStatus | None = None


class SectionOut(Output):
    id: UUID
    year_id: UUID
    class_id: UUID
    class_name: str
    board_name: str
    campus_id: UUID
    name: str | None
    capacity: int | None
    medium: str | None
    room: str | None
    status: ActiveStatus
    version: int


Requirement = Literal["compulsory", "optional"]
SubjectCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class SubjectOut(Output):
    id: UUID
    school_id: UUID
    name: str
    code: str | None
    status: ActiveStatus
    version: int


class SubjectInput(Input):
    name: Name
    code: SubjectCode | None = None


class SubjectsCreate(Input):
    subjects: Annotated[list[SubjectInput], Field(min_length=1, max_length=50)]


class SubjectUpdate(Input):
    version: Version
    name: Name | None = None
    code: SubjectCode | None = None
    status: ActiveStatus | None = None


class ClassSubjectOut(Output):
    id: UUID
    subject_id: UUID
    name: str
    code: str | None
    requirement: Requirement


class CombinationOut(Output):
    id: UUID
    name: str
    status: ActiveStatus
    class_subject_ids: list[UUID]
    version: int


class YearClassOut(Output):
    class_id: UUID
    year_id: UUID
    name: str
    board_name: str
    position: int
    section_count: int
    subjects: list[ClassSubjectOut]
    combinations: list[CombinationOut]
    version: int


class ClassSubjectInput(Input):
    subject_id: UUID
    requirement: Requirement


class ClassSubjectsUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    subjects: Annotated[list[ClassSubjectInput], Field(max_length=100)]
    preview: bool = False


class ClassSubjectsCopy(Input):
    class_ids: Annotated[list[UUID], Field(min_length=1, max_length=50), AfterValidator(distinct)]
    preview: bool = False


class AffectedTeacher(Output):
    full_name: str
    section_name: str | None
    subject_name: str


class ClassSubjectsChange(Output):
    class_id: UUID
    class_name: str
    added: list[str]
    removed: list[str]
    changed: list[str]
    affected_teachers: list[AffectedTeacher]
    affected_students: int


class ClassSubjectsResult(Output):
    saved: bool
    changes: list[ClassSubjectsChange]


SubjectChoice = Annotated[list[UUID], Field(min_length=1), AfterValidator(distinct)]


class CombinationCreate(Input):
    name: Name
    class_subject_ids: SubjectChoice


class CombinationUpdate(Input):
    version: Version
    name: Name | None = None
    class_subject_ids: SubjectChoice | None = None
    status: ActiveStatus | None = None


class TeacherAssignmentOut(Output):
    id: UUID
    section_id: UUID
    user_id: UUID
    full_name: str
    class_subject_id: UUID | None
    subject_name: str | None
    starts_on: date
    ends_on: date | None
    effective: bool


class SectionTeachersOut(Output):
    assignments: list[TeacherAssignmentOut]
    needs_class_teacher: bool
    subjects_without_teacher: list[ClassSubjectOut]


class TeacherAssign(Input):
    user_id: UUID
    starts_on: date
    class_subject_id: UUID | None = None


class AssignmentEnd(Input):
    last_day: date


class StaffChoice(Output):
    id: UUID
    full_name: str
    username: str


class OwnTeaching(Output):
    section_id: UUID
    class_name: str
    section_name: str | None
    campus_name: str
    school_name: str
    subject_name: str | None
    starts_on: date
    ends_on: date | None
