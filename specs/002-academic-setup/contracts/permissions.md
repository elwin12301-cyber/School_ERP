# Permission Contract: Academic Setup

Adds to the [permission contract of feature 001](../../001-tenant-identity-access/contracts/permissions.md),
whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `academic.view` | View years, terms, boards, classes and subjects of a school; view sections in scope | Organization | Campus | No |
| `academic.manage` | Change years, terms, boards, classes, subjects and combinations; copy a year | Organization | School | Yes |
| `academic.reopen` | Reopen a closed year and close it again | Organization | Organization | Yes |
| `section.manage` | Add, edit, deactivate and delete sections | Organization | Campus | Yes |
| `teaching.view` | View all teacher assignments in scope | Organization | Campus | No |
| `teaching.assign` | Assign teachers and end assignments | Organization | Campus | No |

`/me/teaching` needs only a complete sign-in, because it shows nobody else's data.

## Standard roles

| Role | Added permissions |
|---|---|
| Organization administrator | All six |
| School administrator | All except `academic.reopen` |
| Principal | `academic.view`, `teaching.view`, `teaching.assign` |
| Teacher, accountant, transport staff, librarian, other staff | `academic.view` |
| Platform administrator | None |

Custom roles do not change.

## Rules

- A role at one campus shows the school's shared setup, but never allows changing it.
- `academic.manage` given at campus scope has no effect.
- Copying a year also needs `section.manage` for sections and `teaching.assign` for teachers, across the
  whole school.
- Nothing can be changed at a suspended or inactive school or campus.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `year_closed` | 409 | The year is closed |
| `dates_overlap` | 409 | The dates overlap another year, term or class teacher |
| `changed` | 409 | Someone else saved the item first |
| `in_use` | 409 | Other records use the item. Deactivate it instead |
| `board_locked` | 409 | The class already has sections in a current, closed or reopened year |
| `staff_not_available` | 409 | The person is inactive or has no role covering the campus |
