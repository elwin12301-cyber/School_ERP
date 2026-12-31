# Permission Contract: Student Attendance

Adds to the permission contracts of features [001](../../001-tenant-identity-access/contracts/permissions.md),
[002](../../002-academic-setup/contracts/permissions.md) and
[003](../../003-student-records/contracts/permissions.md), whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `attendance.view` | See registers, percentages, absences and leave. Alone, only of sections whose class teacher the person is today | Organization | Campus | No |
| `attendance.view_all` | See them for every section in scope, and the low attendance list | Organization | Campus | No |
| `attendance.mark` | Mark registers within the time limit, record leave and contact results, for sections the person can see | Organization | Campus | No |
| `attendance.correct` | Change or add marks after the time limit, with a reason | Organization | Campus | Yes |
| `attendance.settings` | Set school days, the time limit and the low percentage | Organization | School | Yes |
| `attendance.export` | Download registers | Organization | Campus | Yes |

Administrative permissions require MFA. The roles that receive them already use it.

## Standard roles

| Role | Added permissions |
|---|---|
| Organization administrator, school administrator | All six |
| Principal | All except `attendance.settings` |
| Teacher | `attendance.view`, `attendance.mark` |
| Accountant, transport staff, librarian, other staff, platform administrator | None |

Custom roles do not change.

## Rules

- Names, photographs and contacts are shown only to people who may see them in feature 003. A custom role for
  attendance therefore also needs `student.view`, and `student.view_all` for whole campuses.
- A class teacher sees the students who are in the section today. Those who have left are not listed. Their
  marks stay unchanged when the teacher saves.
- Subject teachers see no attendance.
- `attendance.correct` works only together with `attendance.mark`.
- `attendance.settings` given at campus scope has no effect.
- Downloads also need proof of identity within the last 10 minutes.
- Nothing can be changed at a suspended or inactive school or campus, or in a closed year.
- The audit history hides marks, leave and contact results from readers without `attendance.view_all`.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `not_a_school_day` | 409 | The date is a day off, a holiday or outside the year |
| `future_date` | 409 | Attendance cannot be marked ahead |
| `edit_time_over` | 403 | The time limit has passed, and the person may not correct |
| `list_changed` | 409 | The students of the section changed since the page was opened |
| `registers_affected` | 409 | Marked registers would no longer count, or count again. The number is given. Can be confirmed |
| `leave_overlaps` | 409 | The student already has leave on one of the days |
