"""Access of guardians, letters and the notice. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.portal import giving, letters, notices
from erp.modules.portal import schemas as s

router = secure_router("Access")
OF_GUARDIAN = "/students/{student_id}/guardians/{guardian_id}/portal-access"


@router.get(
    "/schools/{school_id}/portal-notice",
    operation_id="getPortalNotice",
    openapi_extra=allow("portal.view"),
    response_model=s.PortalNotice,
)
def get_portal_notice(ctx: Ctx, school_id: UUID) -> object:
    """The privacy notice shown to guardians."""
    return notices.view(ctx, school_id)


@router.put(
    "/schools/{school_id}/portal-notice",
    operation_id="savePortalNotice",
    openapi_extra=allow("portal.manage"),
    response_model=s.PortalNotice,
)
def save_portal_notice(ctx: Ctx, school_id: UUID, body: s.PortalNoticeSave) -> object:
    """Write a new version."""
    return notices.save(ctx, school_id, body)


@router.get(
    "/sections/{section_id}/portal-access",
    operation_id="listSectionPortalAccess",
    openapi_extra=allow("portal.view"),
    response_model=list[s.PortalAccess],
)
def list_section_portal_access(ctx: Ctx, section_id: UUID) -> object:
    """Guardians of a section and the state of each."""
    return giving.of_section(ctx, section_id)


@router.post(
    "/sections/{section_id}/portal-access",
    operation_id="giveSectionPortalAccess",
    openapi_extra=allow("portal.manage"),
    response_model=s.SectionAccessResult,
)
def give_section_portal_access(ctx: Ctx, section_id: UUID, body: s.SectionAccessGive) -> object:
    """Give access to all main contacts, or preview it."""
    return giving.give_section(ctx, section_id, body)


@router.get(
    "/students/{student_id}/portal-access",
    operation_id="listStudentPortalAccess",
    openapi_extra=allow("portal.view"),
    response_model=list[s.PortalAccess],
)
def list_student_portal_access(ctx: Ctx, student_id: UUID) -> object:
    """Guardians of a student."""
    return giving.of_student(ctx, student_id)


@router.put(
    OF_GUARDIAN,
    operation_id="savePortalAccess",
    openapi_extra=allow("portal.manage"),
    response_model=s.PortalAccess,
)
def save_portal_access(
    ctx: Ctx, student_id: UUID, guardian_id: UUID, body: s.PortalAccessSave
) -> object:
    """Give access, or turn fees on or off."""
    return giving.save(ctx, student_id, guardian_id, body)


@router.post(
    OF_GUARDIAN + "/end",
    operation_id="endPortalAccess",
    openapi_extra=allow("portal.manage"),
    response_model=s.PortalAccess,
)
def end_portal_access(
    ctx: Ctx, student_id: UUID, guardian_id: UUID, body: s.PortalAccessEnd
) -> object:
    """Withdraw access at once."""
    return giving.end(ctx, student_id, guardian_id, body)


@router.post(
    "/portal-letters",
    operation_id="createPortalLetters",
    openapi_extra=allow("portal.manage"),
    status_code=201,
    response_model=list[s.Letter],
)
def create_portal_letters(ctx: Ctx, body: s.LettersCreate) -> object:
    """Make letters. Earlier unused letters stop working."""
    return letters.create(ctx, body)


@router.post(
    "/portal-letters/check",
    operation_id="checkPortalLetter",
    openapi_extra=allow("public"),
    response_model=s.LetterFound,
)
def check_portal_letter(ctx: Ctx, body: s.LetterCheck) -> object:
    """Whether a letter is valid."""
    return letters.check(ctx, body)


@router.post(
    "/portal-letters/use",
    operation_id="usePortalLetter",
    openapi_extra=allow("public"),
    response_model=s.SignInState,
)
def use_portal_letter(ctx: Ctx, body: s.LetterUse) -> object:
    """Choose a password and sign in."""
    return letters.use(ctx, body)
