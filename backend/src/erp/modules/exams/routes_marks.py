"""Entering marks, grades of areas and remarks. See contracts/openapi.yaml."""

from typing import Literal
from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.exams import assessments, sheets
from erp.modules.exams import schemas as s

router = secure_router("Marks")


@router.get(
    "/my-mark-sheets",
    operation_id="listOwnMarkSheets",
    openapi_extra=allow("mark.enter"),
    response_model=list[s.SheetSummary],
)
def list_own_mark_sheets(ctx: Ctx) -> object:
    """Sheets of the signed-in teacher."""
    return sheets.own(ctx)


@router.get(
    "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks",
    operation_id="getMarkSheet",
    openapi_extra=allow("result.view"),
    response_model=s.MarkSheetOut,
)
def get_mark_sheet(ctx: Ctx, exam_id: UUID, section_id: UUID, class_subject_id: UUID) -> object:
    """Students and marks."""
    return sheets.view(ctx, exam_id, section_id, class_subject_id)


@router.put(
    "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks",
    operation_id="saveMarks",
    openapi_extra=allow("mark.enter"),
    response_model=s.SaveResult,
)
def save_marks(
    ctx: Ctx, exam_id: UUID, section_id: UUID, class_subject_id: UUID, body: s.MarksSave
) -> object:
    """Save marks. A problem with one student does not stop the others."""
    return sheets.save(ctx, exam_id, section_id, class_subject_id, body)


@router.post(
    "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks/submit",
    operation_id="submitMarkSheet",
    openapi_extra=allow("mark.enter"),
    response_model=s.MarkSheetOut,
)
def submit_mark_sheet(
    ctx: Ctx, exam_id: UUID, section_id: UUID, class_subject_id: UUID, body: s.Submit
) -> object:
    """Say that the sheet is complete."""
    return sheets.submit(ctx, exam_id, section_id, class_subject_id, body)


@router.post(
    "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks/return",
    operation_id="returnMarkSheet",
    openapi_extra=allow("result.publish"),
    response_model=s.MarkSheetOut,
)
def return_mark_sheet(
    ctx: Ctx, exam_id: UUID, section_id: UUID, class_subject_id: UUID, body: s.Return
) -> object:
    """Return a sheet to its teacher with a note."""
    return sheets.return_(ctx, exam_id, section_id, class_subject_id, body)


@router.get(
    "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks/changes",
    operation_id="listMarkChanges",
    openapi_extra=allow("result.view"),
    response_model=list[s.Change],
)
def list_mark_changes(ctx: Ctx, exam_id: UUID, section_id: UUID, class_subject_id: UUID) -> object:
    """Who entered and changed what."""
    return sheets.history(ctx, exam_id, section_id, class_subject_id)


@router.post(
    "/exams/{exam_id}/extra-students",
    operation_id="addExtraExamStudent",
    openapi_extra=allow("mark.enter_all"),
    status_code=204,
)
def add_extra_exam_student(ctx: Ctx, exam_id: UUID, body: s.ExtraStudent) -> None:
    """Let a student who was not in the section have marks for this exam."""
    sheets.add_student(ctx, exam_id, body)


@router.get(
    "/sections/{section_id}/assessments",
    operation_id="getAssessments",
    openapi_extra=allow("result.view"),
    response_model=s.Assessments,
)
def get_assessments(
    ctx: Ctx, section_id: UUID, kind: Literal["exam", "term", "year"], period_id: UUID
) -> object:
    """Co-scholastic grades and remarks of a section."""
    return assessments.view(ctx, section_id, kind, period_id)


@router.put(
    "/sections/{section_id}/assessments",
    operation_id="saveAssessments",
    openapi_extra=allow("mark.enter"),
    response_model=s.Assessments,
)
def save_assessments(ctx: Ctx, section_id: UUID, body: s.AssessmentsSave) -> object:
    """Save them."""
    return assessments.save(ctx, section_id, body)
