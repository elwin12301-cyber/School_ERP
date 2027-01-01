"""Request and response types, matching contracts/openapi.yaml."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import EmailStr, StringConstraints

from erp.core.request_context import Context
from erp.core.schemas import (
    AssignmentCreate,
    AssignmentOut,
    Input,
    Language,
    Name,
    Output,
    ScopeType,
    Username,
)

AnyPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]
NewPasswordText = Annotated[str, StringConstraints(min_length=12, max_length=128)]
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=254)]
Code = Annotated[str, StringConstraints(min_length=6, max_length=32)]
Token = Annotated[str, StringConstraints(max_length=200)]


class DemoLogin(Output):
    username: str
    password: str


class SignInContext(Output):
    name: str
    logo_url: str | None
    default_language: str
    google_enabled: bool
    demo: DemoLogin | None  # always null outside development


class SignIn(Input):
    identifier: Identifier
    password: AnyPassword


class SignInResult(Output):
    stage: Literal["mfa_required", "setup_required", "full"]
    required_steps: list[Literal["verify_mfa", "enrol_mfa", "change_password"]]


class MfaCode(Input):
    code: Code


class MfaEnrolment(Output):
    secret: str
    otpauth_uri: str


class RecoveryCodes(Output):
    codes: list[str]


class ResetRequest(Input):
    identifier: Identifier


class TokenPassword(Input):
    token: Token
    new_password: NewPasswordText


class TokenInput(Input):
    token: Token


class NewPassword(Input):
    new_password: NewPasswordText


class Reauthenticate(Input):
    password: AnyPassword | None = None
    code: Code | None = None


class GoogleStart(Input):
    purpose: Literal["sign_in", "link", "reauthenticate", "accept_invitation"]
    invitation_token: Token | None = None


class GoogleStarted(Output):
    authorization_url: str


class Handoff(Input):
    code: Token


class PermissionGrant(Output):
    code: str
    scope_type: ScopeType
    school_id: UUID | None
    campus_id: UUID | None


class Me(Output):
    id: UUID
    kind: Literal["staff", "guardian"]
    full_name: str
    username: str
    email: str | None
    email_verified: bool
    language: str | None
    has_password: bool
    google_linked: bool
    mfa_enabled: bool
    mfa_required: bool
    assignments: list[AssignmentOut]
    permissions: list[PermissionGrant]


class MeUpdate(Input):
    full_name: Name | None = None
    email: EmailStr | None = None
    language: Language | None = None


class SessionOut(Output):
    id: UUID
    device_label: str
    ip_address: str
    created_at: datetime
    last_seen_at: datetime
    current: bool


class SignInRecord(Output):
    occurred_at: datetime
    succeeded: bool
    ip_address: str
    device_label: str


class SignInPage(Output):
    items: list[SignInRecord]
    next_cursor: str | None


class UserOut(Output):
    id: UUID
    full_name: str
    username: str
    email: str | None
    status: Literal["invited", "active", "inactive"]
    mfa_enabled: bool
    assignments: list[AssignmentOut]


class UserPage(Output):
    items: list[UserOut]
    next_cursor: str | None


class UserCreate(Input):
    full_name: Name
    username: Username
    email: EmailStr | None = None
    assignments: list[AssignmentCreate]


class UserCreated(Output):
    user: UserOut
    temporary_password: str | None


class UserUpdate(Input):
    full_name: Name | None = None
    username: Username | None = None
    email: EmailStr | None = None


class AccessReset(Output):
    method: Literal["email", "temporary_password"]
    temporary_password: str | None


def sign_in_result(ctx: Context) -> SignInResult:
    return SignInResult.model_validate({"stage": ctx.signed_in.stage, "required_steps": ctx.steps})
