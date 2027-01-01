"""Setting up exams and the timetable. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.exams import plans, setup, timetable
from erp.modules.exams import schemas as s

router = secure_router("Setup")


@router.get(
    "/schools/{school_id}/exam-settings",
    operation_id="getExamSettings",
    openapi_extra=allow("exam.view"),
    response_model=s.ExamSettingsOut,
)
def get_exam_settings(ctx: Ctx, school_id: UUID) -> object:
    """What report cards show, ranks and required remarks."""
    return setup.view_settings(ctx, school_id)


@router.patch(
    "/schools/{school_id}/exam-settings",
    operation_id="updateExamSettings",
    openapi_extra=allow("exam.settings"),
    response_model=s.ExamSettingsOut,
)
def update_exam_settings(ctx: Ctx, school_id: UUID, body: s.ExamSettingsUpdate) -> object:
    """Change them."""
    return setup.update_settings(ctx, school_id, body)


@router.get(
    "/schools/{school_id}/grading-scales",
    operation_id="listGradingScales",
    openapi_extra=allow("exam.view"),
    response_model=list[s.GradingScaleOut],
)
def list_grading_scales(ctx: Ctx, school_id: UUID) -> object:
    """Grading scales."""
    return setup.scales(ctx, school_id)


@router.post(
    "/schools/{school_id}/grading-scales",
    operation_id="createGradingScale",
    openapi_extra=allow("exam.settings"),
    status_code=201,
    response_model=s.GradingScaleOut,
)
def create_grading_scale(ctx: Ctx, school_id: UUID, body: s.GradingScaleCreate) -> object:
    """Add a scale."""
    return setup.add_scale(ctx, school_id, body)


@router.patch(
    "/grading-scales/{grading_scale_id}",
    operation_id="updateGradingScale",
    openapi_extra=allow("exam.settings"),
    response_model=s.GradingScaleOut,
)
def update_grading_scale(ctx: Ctx, grading_scale_id: UUID, body: s.GradingScaleUpdate) -> object:
    """Change, or stop using a scale."""
    return setup.update_scale(ctx, grading_scale_id, body)


@router.get(
    "/schools/{school_id}/co-scholastic-areas",
    operation_id="listCoScholasticAreas",
    openapi_extra=allow("exam.view"),
    response_model=list[s.Area],
)
def list_co_scholastic_areas(ctx: Ctx, school_id: UUID) -> object:
    """Areas graded without marks."""
    return setup.areas(ctx, school_id)


@router.post(
    "/schools/{school_id}/co-scholastic-areas",
    operation_id="createCoScholasticArea",
    openapi_extra=allow("exam.settings"),
    status_code=201,
    response_model=s.Area,
)
def create_co_scholastic_area(ctx: Ctx, school_id: UUID, body: s.AreaCreate) -> object:
    """Add an area."""
    return setup.add_area(ctx, school_id, body)


@router.patch(
    "/co-scholastic-areas/{area_id}",
    operation_id="updateCoScholasticArea",
    openapi_extra=allow("exam.settings"),
    response_model=s.Area,
)
def update_co_scholastic_area(ctx: Ctx, area_id: UUID, body: s.AreaUpdate) -> object:
    """Rename, or stop using an area."""
    return setup.update_area(ctx, area_id, body)


@router.get(
    "/academic-years/{year_id}/exams",
    operation_id="listExams",
    openapi_extra=allow("exam.view"),
    response_model=list[s.ExamOut],
)
def list_exams(ctx: Ctx, year_id: UUID) -> object:
    """Exams of a year."""
    return setup.exams(ctx, year_id)


@router.post(
    "/academic-years/{year_id}/exams",
    operation_id="createExam",
    openapi_extra=allow("exam.settings"),
    status_code=201,
    response_model=s.ExamOut,
)
def create_exam(ctx: Ctx, year_id: UUID, body: s.ExamCreate) -> object:
    """Add an exam."""
    return setup.add_exam(ctx, year_id, body)


@router.patch(
    "/exams/{exam_id}",
    operation_id="updateExam",
    openapi_extra=allow("exam.settings"),
    response_model=s.ExamOut,
)
def update_exam(ctx: Ctx, exam_id: UUID, body: s.ExamUpdate) -> object:
    """Change an exam."""
    return setup.update_exam(ctx, exam_id, body)


@router.delete(
    "/exams/{exam_id}",
    operation_id="deleteExam",
    openapi_extra=allow("exam.settings"),
    status_code=204,
)
def delete_exam(ctx: Ctx, exam_id: UUID) -> None:
    """Delete an exam that has no marks."""
    setup.delete_exam(ctx, exam_id)


@router.get(
    "/academic-years/{year_id}/assessment-plans/{class_id}",
    operation_id="getAssessmentPlan",
    openapi_extra=allow("exam.view"),
    response_model=s.Plan,
)
def get_assessment_plan(ctx: Ctx, year_id: UUID, class_id: UUID) -> object:
    """Subjects, parts, marks and weights of a class."""
    return plans.view(ctx, year_id, class_id)


@router.put(
    "/academic-years/{year_id}/assessment-plans/{class_id}",
    operation_id="saveAssessmentPlan",
    openapi_extra=allow("exam.settings"),
    response_model=s.Plan,
)
def save_assessment_plan(ctx: Ctx, year_id: UUID, class_id: UUID, body: s.PlanSave) -> object:
    """Save the plan, or preview what a change affects."""
    return plans.save(ctx, year_id, class_id, body)


@router.post(
    "/academic-years/{year_id}/assessment-plans/{class_id}/copy",
    operation_id="copyAssessmentPlan",
    openapi_extra=allow("exam.settings"),
    response_model=s.PlanCopyResult,
)
def copy_assessment_plan(ctx: Ctx, year_id: UUID, class_id: UUID, body: s.PlanCopy) -> object:
    """Copy to other classes or another year, or preview it."""
    return plans.copy(ctx, year_id, class_id, body)


@router.get(
    "/exams/{exam_id}/timetable",
    operation_id="getExamTimetable",
    openapi_extra=allow("exam.view"),
    tags=["Timetable"],
    response_model=s.Timetable,
)
def get_exam_timetable(ctx: Ctx, exam_id: UUID) -> object:
    """Papers of every class."""
    return timetable.view(ctx, exam_id)


@router.put(
    "/exams/{exam_id}/timetable/{class_id}",
    operation_id="saveExamPapers",
    openapi_extra=allow("exam.schedule"),
    tags=["Timetable"],
    response_model=s.ClassPapers,
)
def save_exam_papers(ctx: Ctx, exam_id: UUID, class_id: UUID, body: s.PapersSave) -> object:
    """Set the papers of a class."""
    return timetable.save(ctx, exam_id, class_id, body)
