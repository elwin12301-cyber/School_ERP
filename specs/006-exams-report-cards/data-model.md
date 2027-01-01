# Data Model: Exams and Report Cards

**Date**: 2026-12-31 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

Those of features 001 to 005 apply. Every table is a customer table with forced row security. Marks are whole numbers of
hundredths. Tables marked **add only** give the application no right to change or delete rows. A **period** is an exam, a
term or a year.

```mermaid
erDiagram
  ACADEMIC_YEAR ||--o{ EXAM : has
  YEAR_CLASS ||--o| ASSESSMENT_PLAN : follows
  GRADING_SCALE ||--o{ ASSESSMENT_PLAN : grades
  ASSESSMENT_PLAN ||--o{ PLAN_EXAM : weighs
  EXAM ||--o{ PLAN_EXAM : "counts in"
  PLAN_EXAM ||--o{ EXAM_PART : "marked in"
  EXAM ||--o{ MARK_SHEET : for
  SECTION ||--o{ MARK_SHEET : of
  MARK_SHEET ||--o{ MARK : contains
  EXAM_PART ||--o{ MARK : measures
  PUBLICATION ||--o{ REPORT_CARD : issues
  REPORT_CARD ||--o{ CORRECTION : about
  CORRECTION ||--o{ REPORT_CARD : "issues again"
```

## Setup

| Table | Fields | Rules |
|---|---|---|
| exam_settings (versioned) | school_id, card options, ranks, areas_required, remarks_required | One row for each school. Ranks off at first |
| grading_scales (versioned) | school_id, name, kind (`scholastic`, `co_scholastic`), status | Name unique in the school and kind |
| grade_bands | scale_id, grade, from_percent, position, description | Grade and start unique in the scale. The lowest scholastic band starts at 0 |
| co_scholastic_areas (versioned) | school_id, name, status | Name unique in the school |
| exams (versioned) | year_id, term_id, name, starts_on, ends_on, position | Name unique in the year. Dates inside the year, and inside the term if it has one |
| assessment_plans (versioned) | year_class_id, scale_id, area_scale_id, pass_percent, decimals (0 to 2) | One for each class and year |
| plan_subjects | plan_id, class_subject_id, counted | Unique together, same class |
| plan_exams | plan_id, exam_id, weight | Same year. The weights of a plan add up to 100, checked when saved |
| exam_parts | plan_exam_id, class_subject_id, name, maximum, pass_mark, position | Maximum above 0. Pass mark not above maximum. Name unique in subject and exam |
| plan_areas | plan_id, area_id, position | Same school |
| exam_timetables (versioned), exam_papers | exam_id, year_class_id, class_subject_id, title, on, starts_at, ends_at, room | Inside the exam's dates. No student has two papers at the same time |

Two optional subjects may be at the same time only if no student of the class takes both. The database rule therefore
covers compulsory subjects, and the application checks optional ones.

## Marks

### mark_sheets (versioned)

`exam_id`, `section_id`, `class_subject_id` (unique together), `status`, `submitted_by`, `submitted_at`, `return_note`.
Made when the first mark is saved.

```mermaid
stateDiagram-v2
  [*] --> in_progress: first mark
  in_progress --> submitted: teacher, when complete
  submitted --> in_progress: returned with a note
  submitted --> [*]: published, no more changes
```

### exam_marks

| Field | Rules |
|---|---|
| exam_id, student_id, exam_part_id | Unique. One mark for each student and part, whatever the section |
| mark_sheet_id | The sheet it was entered on |
| state | `mark`, `absent`, `exempt`, or `empty` for a mark that was taken away |
| value | Required for `mark`, otherwise empty. 0 to the maximum, checked by a database rule |
| version, entered_by, entered_at | For R10 |

A missing row or `empty` means "not entered". It is never read as zero.

### Other

| Table | Fields | Rules |
|---|---|---|
| extra_exam_students | exam_id, student_id, section_id, reason, added_by | Unique for exam and student (R5) |
| exam_mark_changes (add only) | mark_sheet_id, student_id, exam_part_id, action, old, new, note, by, at | Who entered, changed, submitted and returned what |
| student_assessments (versioned) | student_id, year_class_id, period kind and id, remark (up to 500 characters) | Unique for student and period |
| area_grades | assessment_id, area_id, grade | One for each area. The grade is one of the scale |

## Publishing

### publications (add only)

`section_id`, period kind and id, `rules` (plan, bands and settings as they were), `published_by`, `published_at`. Several
for one section and period only when students are added later (R7).

### report_cards (add only)

| Field | Rules |
|---|---|
| publication_id, student_id, period kind and id | |
| revision | 1 at first. Unique for student and period, without gaps |
| content | Everything on the card and its calculation, in the form of `ResultContent` in the [contract](contracts/openapi.yaml) |
| correction_id | Required from revision 2 |
| issued_at | |

The latest revision is the current result. Result sheets read these rows, so they always match the cards.

### result_corrections (versioned)

| Field | Rules |
|---|---|
| report_card_id, student_id, school_id, campus_id | |
| kind | `mark`, `area_grade` or `remark` |
| target, old, new | The part, area or remark. The old value is checked again when approving |
| reason, asked_by, asked_at | Required |
| status | `waiting`, `approved`, `refused` or `withdrawn` |
| decided_by, decided_at, note | Never the person who asked, by a database rule. A refusal needs a note |

One waiting correction for the same target.

Always true, checked with the student's marks locked:

- A mark used by a report card changes only together with an approved correction and a new revision.
- The current report card equals a new calculation from the marks and the stored rules.

## Requirement coverage

| Requirements | Where |
|---|---|
| FR-001 to FR-006 | exams, assessment_plans and their parts, grading_scales |
| FR-007 to FR-011 | mark_sheets, exam_marks, extra_exam_students |
| FR-012 | student_assessments, area_grades |
| FR-013 to FR-019 | publications, report_cards. No promotion and no exam eligibility |
| FR-020, FR-021 | result_corrections, report card revisions |
| FR-022, FR-036 | No AI and no messages in this feature |
| FR-023 to FR-027 | report_cards, exam_settings |
| FR-028 | exam_papers |
| FR-029 | Calculated from report_cards |
| FR-030 to FR-034 | [permissions.md](contracts/permissions.md); audit events; row security |
| FR-035 | Translation resources; screens |
