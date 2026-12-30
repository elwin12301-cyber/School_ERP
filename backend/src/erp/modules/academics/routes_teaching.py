from typing import Annotated
from uuid import UUID

from fastapi import Query, status

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.academics import teaching
from erp.modules.academics.schemas import (
    AssignmentEnd,
    OwnTeaching,
    SectionTeachersOut,
    StaffChoice,
    TeacherAssign,
    TeacherAssignmentOut,
)

router = secure_router("Teaching")
ASSIGN = allow("teaching.assign")


@router.get(
    "/sections/{section_id}/teachers",
    operation_id="listSectionTeachers",
    openapi_extra=allow("teaching.view"),
    response_model=SectionTeachersOut,
)
def list_section_teachers(ctx: Ctx, section_id: UUID) -> object:
    return teaching.of_section(ctx, section_id)


@router.post(
    "/sections/{section_id}/teachers",
    operation_id="assignTeacher",
    openapi_extra=ASSIGN,
    status_code=status.HTTP_201_CREATED,
    response_model=TeacherAssignmentOut,
)
def assign_teacher(ctx: Ctx, section_id: UUID, body: TeacherAssign) -> object:
    return teaching.assign(ctx, section_id, body.user_id, body.starts_on, body.class_subject_id)


@router.post(
    "/teacher-assignments/{assignment_id}/end",
    operation_id="endTeacherAssignment",
    openapi_extra=ASSIGN,
    response_model=TeacherAssignmentOut,
)
def end_teacher_assignment(ctx: Ctx, assignment_id: UUID, body: AssignmentEnd) -> object:
    return teaching.end(ctx, assignment_id, body.last_day)


@router.delete(
    "/teacher-assignments/{assignment_id}",
    operation_id="deleteTeacherAssignment",
    openapi_extra=ASSIGN,
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_teacher_assignment(ctx: Ctx, assignment_id: UUID) -> None:
    teaching.remove(ctx, assignment_id)


@router.get(
    "/campuses/{campus_id}/assignable-staff",
    operation_id="listAssignableStaff",
    openapi_extra=ASSIGN,
    response_model=list[StaffChoice],
)
def list_assignable_staff(
    ctx: Ctx, campus_id: UUID, q: Annotated[str | None, Query(max_length=100)] = None
) -> object:
    return teaching.staff(ctx, campus_id, q)


@router.get(
    "/me/teaching",
    operation_id="listOwnTeaching",
    openapi_extra=allow("session"),
    response_model=list[OwnTeaching],
)
def list_own_teaching(ctx: Ctx) -> object:
    return teaching.own(ctx)
