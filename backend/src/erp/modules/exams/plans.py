"""What each class is marked on in a year, and how it counts (Story 1, research R3, R8)."""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import ClassInfo, YearInfo
from erp.modules.exams import reach, rules, setup
from erp.modules.exams import schemas as s
from erp.modules.exams.models import (
    AssessmentPlan,
    CoScholasticArea,
    Exam,
    ExamMark,
    ExamPart,
    GradingScale,
    MarkSheet,
    PlanArea,
    PlanExam,
    PlanSubject,
    Publication,
)

Key = tuple[UUID, UUID]  # exam and subject


@dataclass
class ClassPlan:
    row: AssessmentPlan
    subjects: list[PlanSubject]
    weights: dict[UUID, int]
    parts: dict[Key, list[ExamPart]]
    area_ids: list[UUID]


def load(ctx: Context, year_class_ids: Collection[UUID]) -> dict[UUID, ClassPlan]:
    """Plans of several classes, with everything in its order."""
    of = AssessmentPlan.year_class_id.in_(year_class_ids)
    plans = {
        row.year_class_id: ClassPlan(row, [], {}, defaultdict(list), [])
        for row in ctx.db.scalars(select(AssessmentPlan).where(of))
    }
    for subject in ctx.db.scalars(
        select(PlanSubject)
        .where(PlanSubject.year_class_id.in_(plans))
        .order_by(PlanSubject.position)
    ):
        plans[subject.year_class_id].subjects.append(subject)
    weighed = select(PlanExam).join(Exam, Exam.id == PlanExam.exam_id)
    for exam in ctx.db.scalars(
        weighed.where(PlanExam.year_class_id.in_(plans)).order_by(Exam.position, Exam.starts_on)
    ):
        plans[exam.year_class_id].weights[exam.exam_id] = exam.weight
    for part in ctx.db.scalars(
        select(ExamPart).where(ExamPart.year_class_id.in_(plans)).order_by(ExamPart.position)
    ):
        plans[part.year_class_id].parts[(part.exam_id, part.class_subject_id)].append(part)
    for area in ctx.db.scalars(
        select(PlanArea).where(PlanArea.year_class_id.in_(plans)).order_by(PlanArea.position)
    ):
        plans[area.year_class_id].area_ids.append(area.area_id)
    return plans


def _published(ctx: Context, year_class_id: UUID) -> list[Publication]:
    query = select(Publication).where(Publication.year_class_id == year_class_id)
    return list(ctx.db.scalars(query))


def _described(
    ctx: Context, year: YearInfo, item: ClassInfo, plan: ClassPlan | None, affected: int = 0
) -> dict[str, Any]:
    found: dict[str, Any] = {
        "year_id": year.id,
        "class_id": item.class_id,
        "class_name": item.name,
        "affected_sheets": affected,
        "published": bool(_published(ctx, item.id)),
    }
    if plan is None:
        return {
            **found,
            "scale_id": None,
            "area_scale_id": None,
            "pass_percent": 33,
            "decimals": 0,
            "subjects": [],
            "exams": [],
            "area_ids": [],
            "term_weights": [],
            "version": 0,
        }
    terms: dict[UUID, dict[UUID, int]] = defaultdict(dict)
    exams = {e.id: e for e in setup.exams_of(ctx, year.id)}
    for exam_id, weight in plan.weights.items():
        term_id = exams[exam_id].term_id
        if term_id:
            terms[term_id][exam_id] = weight
    return {
        **found,
        "scale_id": plan.row.scale_id,
        "area_scale_id": plan.row.area_scale_id,
        "pass_percent": plan.row.pass_percent / 100,
        "decimals": plan.row.decimals,
        "subjects": [
            {"class_subject_id": x.class_subject_id, "counted": x.counted} for x in plan.subjects
        ],
        "exams": [
            {
                "exam_id": exam_id,
                "weight": weight / 100,
                "subjects": [
                    {
                        "class_subject_id": x.class_subject_id,
                        "parts": [
                            {
                                "id": p.id,
                                "name": p.name,
                                "maximum": p.maximum,
                                "pass_mark": p.pass_mark,
                            }
                            for p in plan.parts[(exam_id, x.class_subject_id)]
                        ],
                    }
                    for x in plan.subjects
                    if plan.parts.get((exam_id, x.class_subject_id))
                ],
            }
            for exam_id, weight in plan.weights.items()
        ],
        "area_ids": plan.area_ids,
        "term_weights": [
            {"exam_id": exam_id, "term_id": term_id, "percent": percent}
            for term_id, weights in terms.items()
            for exam_id, percent in rules.term_shares(weights).items()
        ],
        "version": plan.row.version,
    }


def class_in_year(ctx: Context, year_id: UUID, class_id: UUID) -> ClassInfo:
    found = [c for c in academics.year_classes(ctx, year_id) if c.class_id == class_id]
    if not found:
        raise not_found()
    return found[0]


def view(ctx: Context, year_id: UUID, class_id: UUID) -> Any:
    year = academics.find_year(ctx, year_id)
    reach.view_school(ctx, year.school_id)
    item = class_in_year(ctx, year_id, class_id)
    return _described(ctx, year, item, load(ctx, [item.id]).get(item.id))


# Saving


def _exact(field: str, value: float) -> int:
    result = rules.hundredths(value)
    if abs(value * 100 - result) > 1e-6:
        raise invalid(field, "two_decimals")
    return result


def _checked(
    ctx: Context, year: YearInfo, item: ClassInfo, body: s.PlanSave, plan: ClassPlan | None
) -> None:
    """Everything that can be wrong with a plan by itself (FR-003)."""
    row = plan.row if plan else None
    for field, kind, wanted, before in (
        ("scale_id", "scholastic", body.scale_id, row.scale_id if row else None),
        (
            "area_scale_id",
            "co_scholastic",
            body.area_scale_id,
            row.area_scale_id if row else None,
        ),
    ):
        if wanted is None:
            continue
        scale = ctx.db.scalars(
            select(GradingScale).where(
                GradingScale.id == wanted,
                GradingScale.school_id == year.school_id,
                GradingScale.kind == kind,
            )
        ).one_or_none()
        if scale is None or (scale.status != "active" and wanted != before):
            raise invalid(field, "unknown")
    wanted_areas = set(body.area_ids or ())
    if wanted_areas:
        if body.area_scale_id is None:
            raise invalid("area_scale_id", "required")
        area = CoScholasticArea
        usable = set(
            ctx.db.scalars(
                select(area.id).where(area.school_id == year.school_id, area.status == "active")
            )
        )
        if not wanted_areas <= usable | set(plan.area_ids if plan else ()):
            raise invalid("area_ids", "unknown")

    known = {x.id for x in academics.class_subjects(ctx, [item.id]) if x.active}
    known |= {x.class_subject_id for x in plan.subjects} if plan else set()
    subjects = [x.class_subject_id for x in body.subjects]
    if len(set(subjects)) != len(subjects):
        raise invalid("subjects", "listed_twice")
    if not set(subjects) <= known:
        raise invalid("subjects", "unknown")
    exams = [x.exam_id for x in body.exams]
    if len(set(exams)) != len(exams):
        raise invalid("exams", "listed_twice")
    if not set(exams) <= {e.id for e in setup.exams_of(ctx, year.id)}:
        raise invalid("exams", "unknown")
    if sum(_exact("exams", x.weight) for x in body.exams) != rules.FULL:
        raise invalid("exams", "weights_not_100")
    for exam in body.exams:
        listed = [x.class_subject_id for x in exam.subjects]
        if not listed:
            raise invalid("exams", "subjects_required")
        if len(set(listed)) != len(listed) or not set(listed) <= set(subjects):
            raise invalid("exams", "unknown_subject")
        for subject in exam.subjects:
            _check_parts(exam.exam_id, subject, plan)


def _check_parts(exam_id: UUID, subject: s.ExamSubject, plan: ClassPlan | None) -> None:
    names = [p.name.casefold() for p in subject.parts]
    if len(set(names)) != len(names):
        raise invalid("exams", "same_name")
    ids = [p.id for p in subject.parts if p.id]
    before = {p.id for p in plan.parts[(exam_id, subject.class_subject_id)]} if plan else set()
    if len(set(ids)) != len(ids) or not set(ids) <= before:
        raise invalid("exams", "unknown_part")
    if any(p.pass_mark is not None and p.pass_mark > p.maximum for p in subject.parts):
        raise invalid("exams", "pass_mark_too_high")


def _wanted_parts(body: s.PlanSave) -> dict[Key, list[s.Part]]:
    return {(e.exam_id, x.class_subject_id): x.parts for e in body.exams for x in e.subjects}


def _part_values(parts: Collection[Any]) -> list[tuple[Any, ...]]:
    return sorted((str(p.id), p.name, p.maximum, p.pass_mark) for p in parts)


def _keep_published(ctx: Context, item: ClassInfo, plan: ClassPlan, body: s.PlanSave) -> None:
    """What published results used stays as it was (research R8)."""
    published = _published(ctx, item.id)
    if not published:
        return
    exams = {e.id: e for e in setup.exams_of(ctx, plan.row.year_id)}

    def refuse(name: str) -> None:
        raise conflict("result_published", item=name)

    row = plan.row
    if (row.scale_id, row.pass_percent, row.decimals) != (
        body.scale_id,
        rules.hundredths(body.pass_percent),
        body.decimals,
    ):
        refuse(item.name)
    used = {exam_id for p in published for exam_id in p.exam_ids}
    parts, counted = _wanted_parts(body), {x.class_subject_id: x.counted for x in body.subjects}
    before = {x.class_subject_id: x.counted for x in plan.subjects}
    for key in {k for k in (*plan.parts, *parts) if k[0] in used}:
        if _part_values(plan.parts.get(key, ())) != _part_values(parts.get(key, ())):
            refuse(exams[key[0]].name)
        if key in parts and before.get(key[1]) != counted[key[1]]:
            refuse(exams[key[0]].name)
    weights = {x.exam_id: rules.hundredths(x.weight) for x in body.exams}
    for result in (p for p in published if p.kind != "exam"):
        for exam_id in {*plan.weights, *weights}:
            inside = result.kind == "year" or exams[exam_id].term_id == result.term_id
            if inside and plan.weights.get(exam_id, 0) != weights.get(exam_id, 0):
                refuse(exams[exam_id].name)


def _touched(plan: ClassPlan, body: s.PlanSave) -> tuple[bool, set[UUID], set[Key]]:
    """Whether everything, which exams, and which subjects of exams calculate differently."""
    row = plan.row
    counted = {x.class_subject_id: x.counted for x in body.subjects}
    everything = (row.scale_id, row.pass_percent, row.decimals) != (
        body.scale_id,
        rules.hundredths(body.pass_percent),
        body.decimals,
    ) or any(counted.get(x.class_subject_id, x.counted) != x.counted for x in plan.subjects)
    weights = {x.exam_id: rules.hundredths(x.weight) for x in body.exams}
    exams = {i for i in {*plan.weights, *weights} if plan.weights.get(i) != weights.get(i)}
    parts = _wanted_parts(body)
    keys = {
        k
        for k in {*plan.parts, *parts}
        if [v[2:] for v in _part_values(plan.parts.get(k, ()))]
        != [v[2:] for v in _part_values(parts.get(k, ()))]
        or {p.id for p in plan.parts.get(k, ())} != {p.id for p in parts.get(k, ())}
    }
    return everything, exams, keys


def _affected(ctx: Context, item: ClassInfo, plan: ClassPlan, body: s.PlanSave) -> int:
    """Mark sheets with marks that the change touches."""
    everything, exams, keys = _touched(plan, body)
    marked = (
        select(MarkSheet.exam_id, MarkSheet.class_subject_id)
        .join(ExamMark, ExamMark.mark_sheet_id == MarkSheet.id)
        .where(MarkSheet.year_class_id == item.id, ExamMark.state != "empty")
        .group_by(MarkSheet.id)
    )
    return sum(
        everything or exam_id in exams or (exam_id, subject_id) in keys
        for exam_id, subject_id in ctx.db.execute(marked)
    )


def save(ctx: Context, year_id: UUID, class_id: UUID, body: s.PlanSave) -> Any:
    year = academics.find_year(ctx, year_id)
    reach.change_school(ctx, year.school_id)
    year = academics.change_year(ctx, year_id)
    item = class_in_year(ctx, year_id, class_id)
    plan = load(ctx, [item.id]).get(item.id)
    if (plan.row.version if plan else 0) != body.version:
        raise conflict("changed")
    pass_percent = _exact("pass_percent", body.pass_percent)
    _checked(ctx, year, item, body, plan)
    affected = 0
    if plan:
        _keep_published(ctx, item, plan, body)
        affected = _affected(ctx, item, plan, body)
        if affected and not body.preview and body.affected_seen != affected:
            raise conflict("marks_affected", count=str(affected))
        plan.row.version += 1
        row = plan.row
    else:
        row = AssessmentPlan(
            organization_id=ctx.organization.id,
            year_class_id=item.id,
            school_id=year.school_id,
            year_id=year_id,
            version=1,
        )
        ctx.db.add(row)
    row.scale_id, row.area_scale_id = body.scale_id, body.area_scale_id
    row.pass_percent, row.decimals = pass_percent, body.decimals
    ctx.db.flush()
    _write(ctx, year, item, plan, body)
    ctx.db.expire_all()
    names = {e.id: e.name for e in setup.exams_of(ctx, year_id)}
    new = {
        "year": year.name,
        "class": item.name,
        "pass_percent": body.pass_percent,
        "exams": [f"{names[x.exam_id]}: {x.weight:g}%" for x in body.exams],
        "sheets": affected,
    }
    setup.record(
        ctx, "assessment_plan.updated", "assessment_plan", item.id, year.school_id, None, new
    )
    result = s.Plan.model_validate(
        _described(ctx, year, item, load(ctx, [item.id])[item.id], affected)
    )
    if body.preview:
        ctx.db.rollback()
    return result


def _write(
    ctx: Context, year: YearInfo, item: ClassInfo, plan: ClassPlan | None, body: s.PlanSave
) -> None:
    common = {"organization_id": ctx.organization.id, "year_class_id": item.id}
    wanted = _wanted_parts(body)
    kept = {p.id for parts in wanted.values() for p in parts if p.id}
    old = {p.id: p for parts in plan.parts.values() for p in parts} if plan else {}
    _remove_parts(ctx, [p for p in old.values() if p.id not in kept])
    _check_maximum(ctx, {p.id: p for parts in wanted.values() for p in parts if p.id})

    for table in (PlanArea, PlanSubject, PlanExam):
        keep: Any = {
            PlanSubject: (
                PlanSubject.class_subject_id,
                [x.class_subject_id for x in body.subjects],
            ),
            PlanExam: (PlanExam.exam_id, [x.exam_id for x in body.exams]),
        }.get(table)
        query = delete(table).where(table.year_class_id == item.id)
        ctx.db.execute(query.where(keep[0].not_in(keep[1])) if keep else query)
    ctx.db.expunge_all()
    for position, subject in enumerate(body.subjects):
        ctx.db.merge(
            PlanSubject(
                **common,
                class_subject_id=subject.class_subject_id,
                position=position,
                counted=subject.counted,
            )
        )
    for exam in body.exams:
        weight = rules.hundredths(exam.weight)
        ctx.db.merge(PlanExam(**common, exam_id=exam.exam_id, year_id=year.id, weight=weight))
    for position, area_id in enumerate(body.area_ids or ()):
        ctx.db.add(PlanArea(**common, area_id=area_id, school_id=year.school_id, position=position))
    ctx.db.flush()

    rows = {p.id: p for p in ctx.db.scalars(select(ExamPart).where(ExamPart.id.in_(kept)))}
    for row in rows.values():
        row.name = f"~{row.id}"  # so that two parts can exchange their names
    ctx.db.flush()
    for (exam_id, subject_id), parts in wanted.items():
        for position, part in enumerate(parts):
            found = rows.get(part.id) if part.id else None
            if found is None:
                found = ExamPart(id=uuid7(), **common, exam_id=exam_id, class_subject_id=subject_id)
                ctx.db.add(found)
            found.name, found.position = part.name, position
            found.maximum, found.pass_mark = part.maximum, part.pass_mark
    ctx.db.flush()


def _remove_parts(ctx: Context, parts: list[ExamPart]) -> None:
    ids = [p.id for p in parts]
    used = select(ExamMark.exam_part_id).where(
        ExamMark.exam_part_id.in_(ids), ExamMark.state != "empty"
    )
    first = ctx.db.scalar(used.limit(1))
    if first:
        raise conflict("in_use", item=next(p.name for p in parts if p.id == first))
    ctx.db.execute(delete(ExamMark).where(ExamMark.exam_part_id.in_(ids)))
    ctx.db.execute(delete(ExamPart).where(ExamPart.id.in_(ids)))


def _check_maximum(ctx: Context, wanted: dict[UUID, s.Part]) -> None:
    """Marks above a new maximum would be impossible, so they must be changed first."""
    highest = ctx.db.execute(
        select(ExamMark.exam_part_id, func.max(ExamMark.value))
        .where(ExamMark.exam_part_id.in_(wanted))
        .group_by(ExamMark.exam_part_id)
    )
    if any(value is not None and value > wanted[id_].maximum for id_, value in highest):
        raise invalid("exams", "below_entered_marks")


# Copying


def copy(ctx: Context, year_id: UUID, class_id: UUID, body: s.PlanCopy) -> Any:
    source = academics.find_year(ctx, year_id)
    reach.view_school(ctx, source.school_id)
    item = class_in_year(ctx, year_id, class_id)
    target = academics.find_year(ctx, body.to_year_id)
    if target.school_id != source.school_id:
        raise invalid("to_year_id", "unknown")
    reach.change_school(ctx, target.school_id)
    target = academics.change_year(ctx, target.id)
    plan = load(ctx, [item.id]).get(item.id)
    if plan is None:
        raise not_found()
    classes = {c.class_id: c for c in academics.year_classes(ctx, target.id)}
    if not set(body.to_class_ids) <= classes.keys():
        raise invalid("to_class_ids", "unknown")
    chosen = [classes[i] for i in body.to_class_ids]
    if load(ctx, [c.id for c in chosen]):
        raise conflict("in_use")

    names = {e.id: e.name for e in setup.exams_of(ctx, source.id)}
    there = {e.name.casefold(): e.id for e in setup.exams_of(ctx, target.id)}
    exams = {i: there.get(names[i].casefold()) for i in plan.weights}
    left_out = [names[i] for i, found in exams.items() if found is None]
    saved = not any(plan.weights[i] for i, found in exams.items() if found is None)
    subjects = {x.id: x for x in academics.class_subjects(ctx, [item.id])}
    results = []
    if saved:
        for new in chosen:
            offered = {
                x.subject_id: x.id for x in academics.class_subjects(ctx, [new.id]) if x.active
            }
            mapping = {
                x.class_subject_id: offered.get(subjects[x.class_subject_id].subject_id)
                for x in plan.subjects
            }
            left_out += [subjects[i].name for i, found in mapping.items() if found is None]
            wanted = _copied(plan, exams, mapping)
            if wanted is None:
                saved = False
                break
            results.append(save(ctx, target.id, new.class_id, wanted))
    if not saved:
        ctx.db.rollback()
        results = []
    elif body.preview:
        ctx.db.rollback()
    return {
        "saved": saved and not body.preview,
        "plans": results,
        "left_out": sorted(set(left_out)),
    }


def _copied(
    plan: ClassPlan, exams: dict[UUID, UUID | None], subjects: dict[UUID, UUID | None]
) -> s.PlanSave | None:
    """The same plan for another class. None if an exam would be left without subjects."""
    wanted = []
    for exam_id, weight in plan.weights.items():
        rows = [
            s.ExamSubject(
                class_subject_id=there,
                parts=[
                    s.Part(name=p.name, maximum=p.maximum, pass_mark=p.pass_mark)
                    for p in plan.parts[(exam_id, here)]
                ],
            )
            for here, there in subjects.items()
            if there and plan.parts.get((exam_id, here))
        ]
        found = exams[exam_id]
        if found is None:
            continue
        if not rows:
            return None
        wanted.append(s.PlanExamValue(exam_id=found, weight=weight / 100, subjects=rows))
    return s.PlanSave(
        version=0,
        scale_id=plan.row.scale_id,
        area_scale_id=plan.row.area_scale_id,
        pass_percent=plan.row.pass_percent / 100,
        decimals=plan.row.decimals,
        subjects=[
            s.PlanSubjectValue(class_subject_id=there, counted=x.counted)
            for x in plan.subjects
            if (there := subjects[x.class_subject_id])
        ],
        exams=wanted,
        area_ids=plan.area_ids,
    )
