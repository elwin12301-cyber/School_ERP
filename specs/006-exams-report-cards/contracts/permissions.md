# Permission Contract: Exams and Report Cards

Adds to the permission contracts of features 001 to 005, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `exam.view` | See exams, plans, scales and the timetable | Organization | Campus | No |
| `exam.settings` | Set exams, plans, scales, areas and what report cards show | Organization | School | Yes |
| `exam.schedule` | Plan the timetable | Organization | School | No |
| `mark.enter` | Enter and submit marks of own subjects. Class teachers: areas and remarks of the own section | Organization | Campus | No |
| `mark.enter_all` | Do so for every section and subject in scope, and add a student to an exam | Organization | Campus | Yes |
| `result.view` | See published results of own subjects. Class teachers: all subjects and report cards of the own section | Organization | Campus | No |
| `result.view_all` | See marks and results of every section in scope, and progress | Organization | Campus | No |
| `result.publish` | Check, return and publish | Organization | Campus | Yes |
| `result.correct` | Ask for a correction of what the person can see | Organization | Campus | No |
| `result.approve` | Approve or refuse corrections asked for by other people | Organization | Campus | Yes |
| `result.export` | Download result sheets | Organization | Campus | Yes |

Administrative permissions require MFA. The roles that receive them already use it. Teachers do not need it.

## Standard roles

| Role | Added permissions |
|---|---|
| Organization administrator | All eleven |
| School administrator | All except `result.publish` and `result.approve` |
| Principal | `exam.view`, `exam.schedule`, `result.view`, `result.view_all`, `result.publish`, `result.correct`, `result.approve`, `result.export` |
| Teacher | `exam.view`, `mark.enter`, `result.view`, `result.correct` |
| Accountant, transport staff, librarian, other staff, platform administrator | None |

Custom roles do not change.

## Rules

- "Own" means an assignment in feature 002 that has effect today. When it ends, access ends.
- `mark.enter_all`, `result.view_all`, `result.publish` and `result.export` work only together with `mark.enter` or
  `result.view`, as shown by their names. `result.publish` also needs `result.view_all`.
- Names are shown only to people who may see the student in feature 003.
- Before publishing, marks are visible only to the subject's teacher and to people with `mark.enter_all` or
  `result.view_all`. A class teacher does not see the marks of other teachers.
- Nobody may decide a correction that they asked for, whatever their role. The database refuses it too.
- Correcting a result of a closed year also needs the permission to reopen a year.
- The timetable belongs to the whole school, so `exam.schedule` and `exam.settings` given at campus scope have no effect.
- Downloads also need proof of identity within the last 10 minutes.
- Nothing can be changed at a suspended or inactive school or campus.
- The audit history hides marks, grades, remarks and reasons from readers without `result.view_all`.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `marks_affected` | 409 | Entered marks would be affected. The number is given. Can be confirmed |
| `result_published` | 409 | Published results use this, so it cannot change |
| `sheet_submitted` | 409 | The sheet was submitted. Someone who may publish must return it first |
| `marks_missing` | 409 | Students without a mark are named |
| `sheets_missing` | 409 | Sheets that must be submitted before publishing |
| `remarks_missing` | 409 | The school requires grades or remarks that are missing |
| `preview_changed` | 409 | Something changed since the preview, so it must be looked at again |
| `already_published` | 409 | Every student of the section already has this result |
| `papers_overlap` | 409 | Two papers of a class are at the same time |
| `own_request` | 403 | People cannot approve their own request |
| `already_decided` | 409 | The request was decided or withdrawn |
| `correction_waiting` | 409 | Another correction of the same thing is waiting |
