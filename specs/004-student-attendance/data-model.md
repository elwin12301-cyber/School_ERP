# Data Model: Student Attendance

**Date**: 2026-12-31 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

Those of features [001](../001-tenant-identity-access/data-model.md),
[002](../002-academic-setup/data-model.md) and [003](../003-student-records/data-model.md) apply. Every table is
a customer table with forced row security.

```mermaid
erDiagram
  SECTION ||--o{ REGISTER : has
  REGISTER ||--|{ MARK : contains
  STUDENT ||--o{ MARK : receives
  MARK ||--o{ MARK_CHANGE : "changed by"
  MARK ||--o{ ABSENCE_CONTACT : "followed up by"
  STUDENT ||--o{ LEAVE : takes
  ACADEMIC_YEAR ||--o{ WEEKLY_DAY_OFF : has
  ACADEMIC_YEAR ||--o{ CALENDAR_DAY : has
  CALENDAR_DAY ||--o{ CALENDAR_DAY_CLASS : "limited to"
  SCHOOL ||--o| ATTENDANCE_SETTINGS : has
```

## School days

| Table | Fields | Rules |
|---|---|---|
| attendance_settings (versioned) | school_id, edit_days, low_percentage | One row for each school, created on first change. Without it: 0 days, no low percentage |
| weekly_days_off | year_id, weekday (1 to 7), weeks | One row for each weekday. `weeks` holds 1 to 5, or is empty for every week. The year's version covers all rows |
| school_day_years | year_id, version | The version of the weekly days off |
| calendar_days (versioned) | year_id, kind (`holiday` or `working_day`), name, starts_on, ends_on, campus_id | Inside the year. No campus means the whole school |
| calendar_day_classes | calendar_day_id, class_id | Same school. No rows means all classes |

A date is a **school day** for a section when it is inside the year and either:

1. an extra working day applies to the section; or
2. no weekly day off and no holiday applies to it.

## Attendance

### registers (versioned)

| Field | Rules |
|---|---|
| section_id, on | Unique together. The date is inside the year and not in the future |
| school_id, campus_id, year_id | Those of the section |
| marked_by, marked_at | First save |
| marked_later | First marked after the time limit |

### marks

| Field | Rules |
|---|---|
| register_id, student_id | Unique together. The student had a place in the section when marked |
| status | `present`, `absent`, `late`, `half_day` or `leave` |
| arrived_at | Optional, only for `late` |

A register is complete when every student with a place on the date has a mark.

### mark_changes

`register_id`, `student_id`, `before` (empty if not marked), `after`, `reason`, `changed_by`, `changed_at`. Rows are
only added. A change on the same day by the class teacher needs no reason.

### absence_contacts

`register_id`, `student_id`, `result` (`reached`, `not_reached` or `wrong_number`), `kind`, `note`, `recorded_by`,
`recorded_at`. Rows are only added. The latest is shown.

### leaves (versioned)

| Field | Rules |
|---|---|
| student_id, school_id | The school the student attends when leave is recorded |
| first_day, last_day | Last not before first; at most 366 days. Active leaves of one student never overlap |
| kind | `illness`, `family`, `travel`, `religious` or `other` |
| asked_by | Name of the person who asked |
| note | Optional, up to 500 characters. The screen asks not to write medical details |
| status | `active` or `cancelled` |

## Attendance percentage

Over the registers of a student in a year, counting only marks whose date is a school day for the section now, and
on which the student has a place there now (R2):

`percentage = (present + late + half_day / 2) / counted marks x 100`

## Saving a register

```mermaid
stateDiagram-v2
  [*] --> unmarked: school day begins
  unmarked --> marked: class teacher, principal or administrator saves
  marked --> marked: change within the time limit
  marked --> corrected: change after the limit, with a reason
  unmarked --> corrected: first marked after the limit, with a reason
```

## Requirement coverage

| Requirements | Where |
|---|---|
| FR-001 to FR-006 | registers, marks; school day rule |
| FR-007 to FR-009 | weekly_days_off, calendar_days |
| FR-010 to FR-013 | attendance_settings, mark_changes; year lock |
| FR-014, FR-015 | leaves |
| FR-016 to FR-018 | registers, absence_contacts |
| FR-019 to FR-022 | Attendance percentage; [permissions.md](contracts/permissions.md) |
| FR-023, FR-029 | No table or field for staff, cards or biometric data |
| FR-024 to FR-028 | [permissions.md](contracts/permissions.md); audit events; row security |
