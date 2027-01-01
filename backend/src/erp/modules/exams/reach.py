"""Which sections and subjects a person reaches, and what they may do there (FR-007, FR-031, R13).

"Own" always means an assignment that has effect today. When it ends, access ends.
"""

from dataclasses import dataclass, field
from uuid import UUID

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access


@dataclass(frozen=True)
class Own:
    """What the signed-in person teaches today."""

    sections: set[UUID] = field(default_factory=set)  # as class teacher
    subjects: set[tuple[UUID, UUID]] = field(default_factory=set)  # section and subject


def own(ctx: Context) -> Own:
    work = academics.own_work(ctx)
    return Own(
        {w.section_id for w in work if w.class_teacher},
        {(w.section_id, w.class_subject_id) for w in work if w.class_subject_id},
    )


def view_school(ctx: Context, school_id: UUID) -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school("exam.view", school_id):
        raise not_found()


def change_school(ctx: Context, school_id: UUID, code: str = "exam.settings") -> None:
    """Before any change to what the whole school shares."""
    view_school(ctx, school_id)
    access.require(ctx.grants, code, access.school(school_id))
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    academics.lock(ctx, school_id)


def may(ctx: Context, code: str, section: SectionInfo) -> bool:
    return ctx.grants.allows(code, access.campus(section.school_id, section.campus_id))


def find(ctx: Context, section_id: UUID) -> SectionInfo:
    """Any section of the organization. The caller decides whether the person may see it."""
    section = academics.sections(ctx, [section_id]).get(section_id)
    if section is None:
        raise not_found()
    return section


def enters(ctx: Context, section: SectionInfo, subject_id: UUID, mine: Own) -> bool:
    """Whether the person enters marks of this subject."""
    return may(ctx, "mark.enter", section) and (
        may(ctx, "mark.enter_all", section) or (section.id, subject_id) in mine.subjects
    )


def sees_marks(ctx: Context, section: SectionInfo, subject_id: UUID, mine: Own) -> bool:
    """Marks that may not be published yet. Class teachers do not see those of others."""
    if not may(ctx, "result.view", section):
        return False
    return may(ctx, "result.view_all", section) or enters(ctx, section, subject_id, mine)


def sees_everything(ctx: Context, section: SectionInfo, mine: Own) -> bool:
    """Published results of every subject, report cards, areas and remarks."""
    return may(ctx, "result.view", section) and (
        may(ctx, "result.view_all", section) or section.id in mine.sections
    )


def results_section(ctx: Context, section_id: UUID) -> tuple[SectionInfo, set[UUID] | None]:
    """A section, and the subjects whose published results the person sees. None means all."""
    section, mine = find(ctx, section_id), own(ctx)
    if sees_everything(ctx, section, mine):
        return section, None
    subjects = {subject for place, subject in mine.subjects if place == section_id}
    if not subjects or not may(ctx, "result.view", section):
        raise not_found()
    return section, subjects


def whole_section(ctx: Context, section_id: UUID) -> SectionInfo:
    section, subjects = results_section(ctx, section_id)
    if subjects is not None:
        raise not_found()
    return section


def publisher(ctx: Context, section: SectionInfo) -> bool:
    return may(ctx, "result.publish", section) and may(ctx, "result.view_all", section)
