"""Shared request and response types."""

from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


class Input(BaseModel):
    """A request body. Unknown fields are refused, including any organization identifier."""

    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=64, pattern=r"^[^@\s]+$")
]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
ScopeType = Literal["organization", "school", "campus"]

# Languages with a locale folder. The brief's other languages are added with their translations.
LANGUAGES = ("en", "ta", "hi", "te", "kn", "ml", "mr", "bn", "gu", "pa", "ur")


def _language(value: str) -> str:
    if value not in LANGUAGES:
        raise ValueError("unsupported language")
    return value


Language = Annotated[str, AfterValidator(_language)]


def _zone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("unknown time zone")
    return value


TimeZone = Annotated[str, AfterValidator(_zone)]


class ReasonInput(Input):
    reason: Reason


class Error(Output):
    code: str
    message: str
    request_id: str
    fields: dict[str, str]


class AssignmentOut(Output):
    id: UUID
    user_id: UUID
    role_id: UUID
    role_name: str
    scope_type: ScopeType
    school_id: UUID | None
    campus_id: UUID | None


class AssignmentCreate(Input):
    role_id: UUID
    scope_type: ScopeType
    school_id: UUID | None = None
    campus_id: UUID | None = None
