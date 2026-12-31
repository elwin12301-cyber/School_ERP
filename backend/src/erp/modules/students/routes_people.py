"""Students and guardians. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import File, Response, UploadFile

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students import guardians, people, restricted, search
from erp.modules.students import schemas as s

router = secure_router("Students")
Upload = Annotated[UploadFile, File()]
MAX_FILE = 10 * 1024 * 1024


@router.post(
    "/students/search",
    operation_id="searchStudents",
    openapi_extra=allow("student.view"),
    response_model=s.StudentPage,
)
def search_students(ctx: Ctx, body: s.StudentSearch) -> object:
    """Find students, by name. A POST keeps names and phone numbers out of addresses and logs."""
    return search.find(ctx, body)


@router.post(
    "/schools/{school_id}/students/check-duplicates",
    operation_id="checkDuplicates",
    openapi_extra=allow("student.manage"),
    response_model=s.DuplicateResult,
)
def check_duplicates(ctx: Ctx, school_id: UUID, body: s.DuplicateCheck) -> object:
    """Look for a student with the same name and date of birth."""
    return people.check_duplicates(ctx, school_id, body)


@router.post(
    "/schools/{school_id}/students",
    operation_id="createStudent",
    openapi_extra=allow("student.manage"),
    status_code=201,
    response_model=s.StudentOut,
)
def create_student(ctx: Ctx, school_id: UUID, body: s.StudentCreate) -> object:
    """Add a student with guardians."""
    return people.add(ctx, school_id, body)


@router.get(
    "/students/{student_id}",
    operation_id="getStudent",
    openapi_extra=allow("student.view"),
    response_model=s.StudentOut,
)
def get_student(ctx: Ctx, student_id: UUID) -> object:
    """What the person may see of one student."""
    return people.view(ctx, student_id)


@router.patch(
    "/students/{student_id}",
    operation_id="updateStudent",
    openapi_extra=allow("student.manage"),
    response_model=s.StudentOut,
)
def update_student(ctx: Ctx, student_id: UUID, body: s.StudentUpdate) -> object:
    """Change details of a student."""
    return people.update(ctx, student_id, body)


@router.delete(
    "/students/{student_id}",
    operation_id="deleteStudent",
    openapi_extra=allow("student.manage"),
    status_code=204,
)
def delete_student(ctx: Ctx, student_id: UUID) -> None:
    """Delete a student who never had a place."""
    people.remove(ctx, student_id)


@router.get(
    "/students/{student_id}/restricted",
    operation_id="getRestrictedDetails",
    openapi_extra=allow("student.view_restricted"),
    response_model=s.Restricted,
)
def get_restricted_details(ctx: Ctx, student_id: UUID) -> object:
    """Restricted details. The viewing is recorded."""
    return restricted.view(ctx, student_id)


@router.put(
    "/students/{student_id}/restricted",
    operation_id="setRestrictedDetails",
    openapi_extra=allow("student.manage"),
    response_model=s.Restricted,
)
def set_restricted_details(ctx: Ctx, student_id: UUID, body: s.RestrictedUpdate) -> object:
    """Change restricted details. Also needs student.view_restricted."""
    return restricted.update(ctx, student_id, body)


@router.get(
    "/students/{student_id}/photo",
    operation_id="getStudentPhoto",
    openapi_extra=allow("student.view"),
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}}},
)
def get_student_photo(ctx: Ctx, student_id: UUID) -> Response:
    """The photograph."""
    data = people.read_photo(ctx, student_id)
    return Response(
        data, media_type="image/webp", headers={"Cache-Control": "private, max-age=300"}
    )


@router.put(
    "/students/{student_id}/photo",
    operation_id="setStudentPhoto",
    openapi_extra=allow("student.manage", large=True),
    response_model=s.PhotoState,
)
def set_student_photo(ctx: Ctx, student_id: UUID, file: Upload) -> object:
    """Add or replace the photograph."""
    return people.set_photo(ctx, student_id, file.file.read(MAX_FILE + 1))


@router.delete(
    "/students/{student_id}/photo",
    operation_id="deleteStudentPhoto",
    openapi_extra=allow("student.manage"),
    status_code=204,
)
def delete_student_photo(ctx: Ctx, student_id: UUID) -> None:
    """Remove the photograph."""
    people.remove_photo(ctx, student_id)


@router.post(
    "/guardians/search",
    operation_id="searchGuardians",
    openapi_extra=allow("student.manage"),
    tags=["Guardians"],
    response_model=list[s.GuardianMatch],
)
def search_guardians(ctx: Ctx, body: s.GuardianSearch) -> object:
    """Find a guardian of another child, first 20."""
    return guardians.search(ctx, body)


@router.post(
    "/students/{student_id}/guardians",
    operation_id="addGuardian",
    openapi_extra=allow("student.manage"),
    tags=["Guardians"],
    status_code=201,
    response_model=s.GuardianLink,
)
def add_guardian(ctx: Ctx, student_id: UUID, body: s.GuardianLinkInput) -> object:
    """Add a new or existing guardian to a student."""
    return guardians.add(ctx, student_id, body)


@router.patch(
    "/guardians/{guardian_id}",
    operation_id="updateGuardian",
    openapi_extra=allow("student.manage"),
    tags=["Guardians"],
    response_model=s.Guardian,
)
def update_guardian(ctx: Ctx, guardian_id: UUID, body: s.GuardianUpdate) -> object:
    """Change a guardian, for all their children."""
    return guardians.update(ctx, guardian_id, body)


@router.patch(
    "/guardian-links/{link_id}",
    operation_id="updateGuardianLink",
    openapi_extra=allow("student.manage"),
    tags=["Guardians"],
    response_model=s.GuardianLink,
)
def update_guardian_link(ctx: Ctx, link_id: UUID, body: s.GuardianLinkUpdate) -> object:
    """Change the relationship or contact role."""
    return guardians.update_link(ctx, link_id, body)


@router.delete(
    "/guardian-links/{link_id}",
    operation_id="removeGuardian",
    openapi_extra=allow("student.manage"),
    tags=["Guardians"],
    status_code=204,
)
def remove_guardian(ctx: Ctx, link_id: UUID) -> None:
    """Remove a guardian from a student."""
    guardians.remove(ctx, link_id)
