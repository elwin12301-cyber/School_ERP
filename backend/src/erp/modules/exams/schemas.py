"""Request and response types of contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output, Reason

Version = Annotated[int, Field(ge=1)]
Clock = Annotated[str, StringConstraints(pattern="^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Marks = Annotated[int, Field(ge=0, le=100_000)]  # hundredths of a mark
Percent = Annotated[float, Field(ge=0, le=100)]
Grade = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
Remark = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Count = Annotated[int, Field(ge=0)]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


def given(body: BaseModel, *may_be_empty: str) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent" unless it may be empty."""
    values = body.model_dump(exclude_unset=True, exclude={"version", "reason"})
    return {k: v for k, v in values.items() if v is not None or k in may_be_empty}


class CardOptions(Input):
    marks: bool
    grades: bool
    attendance: bool
    areas: bool
    remarks: bool
    ranks: bool


class ExamSettingsOut(Output):
    school_id: UUID
    card: CardOptions
    ranks: bool
    areas_required: bool
    remarks_required: bool
    version: int


class ExamSettingsUpdate(Input):
    version: Count
    card: CardOptions | None = None
    ranks: bool | None = None
    areas_required: bool | None = None
    remarks_required: bool | None = None


class Band(Input):
    grade: Grade
    from_percent: Annotated[int, Field(ge=0, le=100)]
    description: Name | None


class GradingScaleOut(Output):
    id: UUID
    school_id: UUID
    name: str
    kind: Literal["scholastic", "co_scholastic"]
    bands: list[Band]
    status: Literal["active", "inactive"]
    in_use: bool
    version: int


class GradingScaleCreate(Input):
    name: Name
    kind: Literal["scholastic", "co_scholastic"]
    bands: Annotated[list[Band], Field(min_length=1, max_length=20)]


class GradingScaleUpdate(Input):
    version: Version
    name: Name | None = None
    bands: Annotated[list[Band], Field(min_length=1, max_length=20)] | None = None
    status: Literal["active", "inactive"] | None = None


class Area(Output):
    id: UUID
    school_id: UUID
    name: str
    status: Literal["active", "inactive"]
    version: int


class AreaCreate(Input):
    name: Name


class AreaUpdate(Input):
    version: Version
    name: Name | None = None
    status: Literal["active", "inactive"] | None = None


class ExamOut(Output):
    id: UUID
    year_id: UUID
    name: str
    term_id: UUID | None
    starts_on: date
    ends_on: date
    position: int
    published_sections: int
    version: int


class ExamCreate(Input):
    name: Name
    starts_on: date
    ends_on: date
    term_id: UUID | None = None


class ExamUpdate(Input):
    version: Version
    name: Name | None = None
    term_id: UUID | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    position: Count | None = None


class Part(Input):
    name: Name
    maximum: Annotated[int, Field(ge=1, le=100000)]
    id: UUID | None = None
    pass_mark: Marks | None = None


class PlanSubjectValue(Input):
    class_subject_id: UUID
    counted: bool


class ExamSubject(Input):
    class_subject_id: UUID
    parts: Annotated[list[Part], Field(min_length=1, max_length=10)]


class PlanExamValue(Input):
    exam_id: UUID
    weight: Percent
    subjects: Annotated[list[ExamSubject], Field(max_length=60)]


class TermWeight(Output):
    exam_id: UUID
    term_id: UUID
    percent: float


class Plan(Output):
    year_id: UUID
    class_id: UUID
    class_name: str
    scale_id: UUID | None
    area_scale_id: UUID | None
    pass_percent: float
    decimals: int
    subjects: list[PlanSubjectValue]
    exams: list[PlanExamValue]
    area_ids: list[UUID]
    term_weights: list[TermWeight]
    affected_sheets: int
    published: bool
    version: int


class PlanSave(Input):
    version: Count
    scale_id: UUID
    pass_percent: Percent
    decimals: Annotated[int, Field(ge=0, le=2)]
    subjects: Annotated[list[PlanSubjectValue], Field(min_length=1, max_length=60)]
    exams: Annotated[list[PlanExamValue], Field(min_length=1, max_length=30)]
    area_scale_id: UUID | None = None
    area_ids: Annotated[list[UUID], Field(max_length=30), AfterValidator(distinct)] | None = None
    affected_seen: Count | None = None
    preview: bool = False


class PlanCopy(Input):
    to_year_id: UUID
    to_class_ids: Annotated[
        list[UUID], Field(min_length=1, max_length=50), AfterValidator(distinct)
    ]
    preview: bool = False


class PlanCopyResult(Output):
    saved: bool
    plans: list[Plan]
    left_out: list[str]


class Paper(Input):
    class_subject_id: UUID
    on: date
    starts_at: Clock
    ends_at: Clock
    title: Name | None = None
    room: Name | None = None


class ClassPapers(Output):
    class_id: UUID
    class_name: str
    papers: list[Paper]
    days_off: list[date]
    version: int


class Timetable(Output):
    exam_id: UUID
    exam_name: str
    classes: list[ClassPapers]


class PapersSave(Input):
    version: Count
    papers: Annotated[list[Paper], Field(max_length=100)]


class SheetSummary(Output):
    exam_id: UUID
    exam_name: str
    section_id: UUID
    class_name: str
    section_name: str | None
    class_subject_id: UUID
    subject_name: str
    status: Literal["not_started", "in_progress", "submitted"]
    entered: int
    students: int
    teacher: str | None
    submitted_at: datetime | None
    returned: bool


class Mark(Input):
    part_id: UUID
    state: Literal["mark", "absent", "exempt", "empty"]
    value: Marks | None = None


class SheetStudent(Output):
    student_id: UUID
    full_name: str
    roll_number: int | None
    marks: list[Mark]
    version: int


class SheetPart(Output):
    id: UUID
    name: str
    maximum: int
    pass_mark: int | None


class MarkSheetOut(Output):
    summary: SheetSummary
    parts: list[SheetPart]
    students: list[SheetStudent]
    return_note: str | None
    can: list[Literal["enter", "submit", "return"]]
    version: int


class StudentMarks(Input):
    student_id: UUID
    version: Count
    marks: Annotated[list[Mark], Field(max_length=10)]


class MarksSave(Input):
    students: Annotated[list[StudentMarks], Field(min_length=1, max_length=500)]


class SaveProblem(Output):
    student_id: UUID
    code: Literal["changed", "above_maximum", "not_listed", "published"]
    part_id: UUID | None


class SaveResult(Output):
    sheet: MarkSheetOut
    problems: list[SaveProblem]


class Submit(Input):
    version: Version


class Return(Input):
    version: Version
    note: Reason


class Change(Output):
    at: datetime
    by: str
    student_name: str | None
    part: str | None
    old: str | None
    new: str | None
    action: Literal["entered", "changed", "submitted", "returned", "corrected"]
    note: str | None


class ExtraStudent(Input):
    student_id: UUID
    section_id: UUID
    reason: Reason


class AreaGradeValue(Input):
    area_id: UUID
    grade: Grade | None


class StudentAssessmentOut(Output):
    student_id: UUID
    full_name: str
    roll_number: int | None
    grades: list[AreaGradeValue]
    remark: str | None
    version: int


class Assessments(Output):
    section_id: UUID
    kind: Literal["exam", "term", "year"]
    period_id: UUID
    areas: list[Area]
    grades: list[str]
    students: list[StudentAssessmentOut]
    published: bool


class StudentAssessmentSave(Input):
    student_id: UUID
    version: Count
    grades: Annotated[list[AreaGradeValue], Field(max_length=30)] | None = None
    remark: Remark | None = None


class AssessmentsSave(Input):
    kind: Literal["exam", "term", "year"]
    period_id: UUID
    students: Annotated[list[StudentAssessmentSave], Field(min_length=1, max_length=500)]


class SectionProgress(Output):
    section_id: UUID
    class_name: str
    section_name: str | None
    submitted: int
    required: int
    published_at: datetime | None


class Progress(Output):
    exam_id: UUID
    sheets: list[SheetSummary]
    sections: list[SectionProgress]


class PartResult(Output):
    part_id: UUID
    name: str
    maximum: int
    obtained: int | None
    state: Literal["mark", "absent", "exempt", "missing"]


class ExamResult(Output):
    exam_name: str
    weight: float
    parts: list[PartResult]
    percent: float | None


class SubjectResult(Output):
    class_subject_id: UUID
    name: str
    counted: bool
    exams: list[ExamResult]
    percent: float | None
    grade: str | None
    passed: bool | None


class AreaResult(Output):
    area_id: UUID
    name: str
    grade: str | None


class Attendance(Output):
    attended: float
    held: int
    percent: float | None
    until: date


class ResultContent(Output):
    school_name: str
    campus_name: str
    year_name: str
    period_name: str
    full_name: str
    admission_number: str
    class_name: str
    section_name: str | None
    roll_number: int | None
    subjects: list[SubjectResult]
    percent: float | None
    grade: str | None
    passed: bool | None
    rank: int | None
    attendance: Attendance | None
    areas: list[AreaResult]
    remark: str | None
    left_out: list[str]


class PreviewStudent(Output):
    student_id: UUID
    content: ResultContent
    notices: list[
        Literal[
            "not_passed",
            "absent",
            "exempt",
            "unusual",
            "area_missing",
            "remark_missing",
            "nothing_to_calculate",
        ]
    ]


class Preview(Output):
    section_id: UUID
    kind: Literal["exam", "term", "year"]
    period_id: UUID
    students: list[PreviewStudent]
    missing: list[SheetSummary]
    required_missing: int
    digest: str


class Publish(Input):
    kind: Literal["exam", "term", "year"]
    period_id: UUID
    digest: str
    release_at: datetime | None = None  # families see nothing before it


class PublicationOut(Output):
    id: UUID
    section_id: UUID
    kind: Literal["exam", "term", "year"]
    period_id: UUID
    period_name: str
    students: int
    by: str
    at: datetime


class ReportCardOut(Output):
    id: UUID
    student_id: UUID
    publication_id: UUID
    revision: int
    latest: bool
    issued_at: datetime
    content: ResultContent
    card: CardOptions
    area_grades: list[str]
    open_correction: bool


class SheetSubject(Output):
    class_subject_id: UUID
    name: str
    average: float | None
    highest: float | None
    lowest: float | None
    passed: int
    grades: dict[str, int]


class ResultSheet(Output):
    publication: PublicationOut
    subjects: list[SheetSubject]
    students: list[ReportCardOut]


class CorrectionCreate(Input):
    kind: Literal["mark", "area_grade", "remark"]
    reason: Reason
    part_id: UUID | None = None
    state: Literal["mark", "absent", "exempt"] | None = None
    value: Marks | None = None
    area_id: UUID | None = None
    grade: Grade | None = None
    remark: Remark | None = None


class Correction(Output):
    id: UUID
    student_id: UUID
    full_name: str
    class_name: str
    subject: str | None
    what: str
    old: str | None
    new: str | None
    reason: str
    status: Literal["waiting", "approved", "refused", "withdrawn"]
    asked_by: str
    asked_at: datetime
    decided_by: str | None
    decided_at: datetime | None
    note: str | None
    cards: int
    may_decide: bool
    version: int


class CorrectionPage(Output):
    items: list[Correction]
    next_cursor: str | None


class Decision(Input):
    version: Version
    approve: bool
    note: Reason | None = None


class Release(Output):
    publication_id: UUID
    release_at: datetime | None
    version: int


class ReleaseSave(Input):
    version: Count
    release_at: datetime | None  # null shows the results at once
