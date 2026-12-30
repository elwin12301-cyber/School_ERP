"""Request and response types of contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output

YearStatus = Literal["planned", "current", "closed", "reopened"]
Version = Annotated[int, Field(ge=1)]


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


class ProgressOut(Output):
    boards: int
    classes: int
    subjects: int
    sections: int
    classes_without_sections: int
    classes_without_subjects: int
    sections_without_class_teacher: int | None
    subjects_without_teacher: int | None


ActiveStatus = Literal["active", "inactive"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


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
