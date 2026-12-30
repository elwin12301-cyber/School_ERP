# Data Model: Academic Setup

**Date**: 2026-12-30 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

Those of [feature 001](../001-tenant-identity-access/data-model.md) apply. In this feature:

- Every table is a customer table with forced row security.
- References also include `school_id` where shown as "same school", so the database refuses a section whose
  class, year or campus belongs to another school.
- **Versioned** items have a `version` that rises by one with each change (R4).
- Names are 1 to 200 characters in any script, without spaces at the ends.
- Date ranges include their first and last day.

```mermaid
erDiagram
  SCHOOL ||--o{ ACADEMIC_YEAR : has
  ACADEMIC_YEAR ||--o{ TERM : "divided into"
  SCHOOL ||--o{ SCHOOL_BOARD : follows
  SCHOOL_BOARD ||--o{ CLASS : "taught under"
  SCHOOL ||--o{ SUBJECT : has
  ACADEMIC_YEAR ||--o{ YEAR_CLASS : offers
  CLASS ||--o{ YEAR_CLASS : "offered as"
  YEAR_CLASS ||--o{ CLASS_SUBJECT : teaches
  SUBJECT ||--o{ CLASS_SUBJECT : "taught as"
  YEAR_CLASS ||--o{ SUBJECT_COMBINATION : has
  SUBJECT_COMBINATION ||--o{ COMBINATION_SUBJECT : contains
  CLASS_SUBJECT ||--o{ COMBINATION_SUBJECT : "used in"
  YEAR_CLASS ||--o{ SECTION : "divided into"
  CAMPUS ||--o{ SECTION : hosts
  SECTION ||--o{ TEACHER_ASSIGNMENT : has
  USER ||--o{ TEACHER_ASSIGNMENT : receives
  CLASS_SUBJECT ||--o{ TEACHER_ASSIGNMENT : "taught through"
```

## Shared by the school

### academic_years (versioned)

| Field | Rules |
|---|---|
| school_id | Required |
| name | Unique within the school |
| starts_on, ends_on | End after start; at most 18 months; no overlap with another year of the school |
| status | `planned`, `current`, `closed` or `reopened`; at most one `current` per school |

### terms

`year_id`, `name`, `starts_on`, `ends_on`. The name is unique within the year. Terms stay inside their year
and do not overlap. Gaps are allowed. Terms are saved together with their year.

### school_boards (versioned)

`school_id`, `name`, optional `board_key` from the suggested list. The name is unique within the school.
Later features attach versioned board rules through `board_key`.

### classes (versioned)

| Field | Rules |
|---|---|
| school_id, board_id | Required, same school. `board_id` is locked once the class has sections in a current, closed or reopened year |
| name | Unique for the board within the school |
| position | Order on screens and in lists |
| status | `active` or `inactive` |

### subjects (versioned)

`school_id`, `name` (unique within the school), optional `code` (unique within the school, up to 20
characters), `status` (`active` or `inactive`).

## Belonging to one year

### year_classes (versioned)

`year_id` and `class_id` (same school, unique together), with `class_name`, `board_name` and `position` as
used in that year. A row is created when the class first gets a subject, combination or section in the year.
Its version also covers its subjects.

### class_subjects

| Field | Rules |
|---|---|
| year_class_id, subject_id | Unique together, same school |
| subject_name, subject_code | As used in that year |
| requirement | `compulsory` or `optional` |
| status | `inactive` when removed after a teacher assignment has used it |

### subject_combinations (versioned)

`year_class_id`, `name` (unique within the year class), `status`. Linked to one or more class subjects of the
same year class through **combination_subjects**. A combination left with no subjects becomes inactive.

### sections (versioned)

| Field | Rules |
|---|---|
| year_class_id, campus_id | Required, same school |
| name | Optional. Unique within the year class and campus; only one section there may be unnamed |
| capacity | Optional, 1 to 500 |
| medium | Optional language of instruction, up to 50 characters |
| room | Optional, up to 50 characters |
| status | `active` or `inactive` |

### teacher_assignments

| Field | Rules |
|---|---|
| section_id, user_id | Required |
| class_subject_id | Empty for the class teacher; otherwise an active subject of the section's class |
| starts_on | Required, within the year |
| ends_on | Optional, not before the start and within the year |

- A section has at most one class teacher on any date.
- The same person cannot hold the same work twice on one date. Several teachers may share a subject.
- Rows are kept as history. Only an assignment that has not started can be deleted.

An assignment **has effect** on a date when all of these are true: the date is within it, the section is
active, the year is `current`, the account is active, and an active role covers the campus.

"Today" means today in the organization's time zone.

## Status of a year

```mermaid
stateDiagram-v2
  [*] --> planned: create or copy
  planned --> current: make current
  current --> closed: another year is made current
  closed --> reopened: reopen, with a reason
  reopened --> closed: close again
  reopened --> current: make current
  planned --> [*]: delete, if no later record uses it
```

| Status | Setup can change | New names from classes, subjects and boards reach it |
|---|---|---|
| planned | Yes | Yes |
| current | Yes | Yes |
| reopened | Yes | No |
| closed | No | No |

## Rules across tables

| Situation | Result |
|---|---|
| Subject removed from a class | Removed from its combinations. Its teacher assignments end, after confirmation |
| Class, subject or section deactivated | Kept where already used; not offered for new use; left out when copying |
| Class teacher replaced from a date | The earlier assignment ends the day before |
| Year dates changed | Refused if a term or teacher assignment would fall outside |
| Delete requested | Allowed only if nothing uses the item; otherwise `in_use` |

## Copying a year

| Copied | From | Condition |
|---|---|---|
| Classes | Year classes, with today's names | Always. Active classes only |
| Class subjects | Active class subjects, with today's names | If chosen. Active subjects only |
| Combinations | Active combinations | If class subjects are chosen |
| Sections | Active sections | If chosen. Active campuses only |
| Teacher assignments | Assignments not ended in the source year | If sections are chosen, and class subjects for subject teachers. Only staff who can still be assigned |

Terms are entered for the new year and are not copied. Everything left out is listed with its reason.

## Audit actions

| Action | Recorded for |
|---|---|
| `academic_year.created`, `.updated`, `.deleted`, `.made_current`, `.closed`, `.reopened`, `.copied` | Years and terms |
| `board.created`, `.updated`, `.deleted` | Boards |
| `class.created`, `.updated`, `.deleted`, `.reordered` | Classes |
| `subject.created`, `.updated`, `.deleted` | Subjects |
| `class_subjects.updated`; `combination.created`, `.updated`, `.deleted` | Class setup |
| `section.created`, `.updated`, `.deleted` | Sections |
| `teaching.assigned`, `.ended`, `.removed` | Teacher assignments, with the teacher's name |

Copying a year records one event with the counts, not one for each row.
