"""Request and response shapes. See specs/008-admissions/contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output

Count = Annotated[int, Field(ge=0, le=100_000)]
Version = Annotated[int, Field(ge=0)]
Months = Annotated[int, Field(ge=0, le=600)]
Paise = Annotated[int, Field(ge=1, le=100_000_000_00)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Prefix = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
DocumentKind = Literal[
    "birth_certificate",
    "previous_report",
    "transfer_certificate",
    "photograph",
    "address_proof",
    "category_certificate",
    "other",
]
RoundStatus = Literal["draft", "open", "closed"]


def given(body: BaseModel) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent"."""
    values = body.model_dump(exclude_unset=True, exclude={"version"})
    return {k: v for k, v in values.items() if v is not None}


class Settings(Output):
    enabled: bool
    enquiry_form: bool
    offer_days: int
    keep_months: int
    number_prefix: str
    version: int


class SettingsSave(Input):
    version: Version
    enabled: bool | None = None
    enquiry_form: bool | None = None
    offer_days: Annotated[int, Field(ge=1, le=90)] | None = None
    keep_months: Annotated[int, Field(ge=1, le=24)] | None = None
    number_prefix: Prefix | None = None


class Notice(Output):
    number: int
    text: str
    written_at: datetime | None


class NoticeSave(Input):
    number: Version
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20_000)]


class RoundClass(Output):
    id: UUID
    class_id: UUID
    class_name: str
    seats: int
    reference_date: date | None
    min_age_months: int | None
    max_age_months: int | None
    previous_class: str | None
    documents: list[DocumentKind]
    application_fee: int | None
    application_fee_name: str | None
    application_fee_required: bool
    admission_fee: int | None
    admission_fee_name: str | None
    young: bool
    steps_on: bool
    version: int


class RoundClassSave(Input):
    """The whole of a class of a round. What is left out is not asked for."""

    version: Version
    class_id: UUID
    seats: Count
    young: bool
    reference_date: date | None = None
    min_age_months: Months | None = None
    max_age_months: Months | None = None
    previous_class: Short | None = None
    documents: list[DocumentKind] = Field(default_factory=list, max_length=7)
    application_fee: Paise | None = None
    application_fee_name: Short | None = None
    application_fee_required: bool = False
    admission_fee: Paise | None = None
    admission_fee_name: Short | None = None
    steps_on: bool = False


class Round(Output):
    id: UUID
    school_id: UUID
    campus_id: UUID
    year_id: UUID
    name: str
    opens_on: date
    closes_on: date
    status: RoundStatus
    classes: list[RoundClass]
    version: int


class RoundCreate(Input):
    campus_id: UUID
    year_id: UUID
    name: Name
    opens_on: date
    closes_on: date


class RoundUpdate(Input):
    version: Annotated[int, Field(ge=1)]
    name: Name | None = None
    opens_on: date | None = None
    closes_on: date | None = None
    status: RoundStatus | None = None
