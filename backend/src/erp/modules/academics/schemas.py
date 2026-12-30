"""Request and response types of contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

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
