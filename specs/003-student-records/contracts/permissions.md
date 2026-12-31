# Permission Contract: Student Records

Adds to the permission contracts of [feature 001](../../001-tenant-identity-access/contracts/permissions.md)
and [feature 002](../../002-academic-setup/contracts/permissions.md), whose rules and refusals apply
unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `student.view` | Open student records. Alone, only the students the person teaches | Organization | Campus | No |
| `student.view_all` | See every student in scope: name, photograph, admission number, class, roll number, house | Organization | Campus | No |
| `student.view_personal` | See date of birth, gender, other personal details, admissions, places, subject choices, consents | Organization | Campus | No |
| `student.view_contacts` | See guardians and addresses, and search by them | Organization | Campus | No |
| `student.view_restricted` | See details for government reporting, notes on contact limits, and documents | Organization | Campus | Yes |
| `student.manage` | Add and change students, guardians, documents, consents and houses of students | Organization | Campus | Yes |
| `student.enrol` | Give, move and end places; promotion; leaving; readmission; transfer | Organization | Campus | Yes |
| `student.import` | Load students from a file | Organization | Campus | Yes |
| `student.export` | Download lists | Organization | Campus | Yes |
| `student.settings` | Set the number pattern, details for government reporting, consent purposes, houses | Organization | School | Yes |

Administrative permissions require MFA (R7). `teaching.assign` from feature 002 becomes administrative too,
because an assignment now decides which children a teacher sees.

## Standard roles

| Role | Added permissions |
|---|---|
| Organization administrator | All ten |
| School administrator | All ten |
| Principal | `student.view`, `student.view_all`, `student.view_personal`, `student.view_contacts`, `student.view_restricted` |
| Teacher | `student.view` |
| Accountant | `student.view`, `student.view_all`, `student.view_contacts` |
| Transport staff, librarian, other staff, platform administrator | None |

Custom roles do not change.

## What `student.view` alone shows

| Assignment that has effect today | Students | Details |
|---|---|---|
| Class teacher | Everyone in the section today | Name, photograph, admission number, class, roll number, house, birthday (day and month), guardian contacts |
| Teacher of a compulsory subject | Everyone in the section today | The same, without guardian contacts |
| Teacher of an optional subject | Those in the section today who take it | The same, without guardian contacts |
| None | Nobody | Nothing |

## Rules

- The other viewing permissions add details only for students whom the person can already see.
- A person sees a student at the campus of the student's latest admission in their scope. A list for an
  earlier date still names students who have since moved.
- Changing something also needs the permission to see it. For example, documents need `student.manage` and
  `student.view_restricted`.
- A move between campuses needs `student.enrol` at both. A move between schools needs it at both schools.
- After a student joins another school, the earlier school sees only its own admission, places, documents
  and consents, with the name, date of birth and gender kept on leaving. It cannot change them.
- `student.settings` given at campus scope has no effect.
- Downloads also need proof of identity within the last 10 minutes, as in feature 001, FR-024.
- Nothing can be changed at a suspended or inactive school or campus.
- The audit history hides values from readers who lack the permission to see them (R8).

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `possible_duplicate` | 409 | A student with the same name and date of birth may exist. Can be confirmed |
| `number_used` | 409 | The admission or certificate number was used before in this school |
| `has_place` | 409 | The student already has a place at that time. Moving is offered |
| `section_full` | 409 | The section would go over its seats. Can be confirmed |
| `roll_number_taken` | 409 | Another student has or had the number in this section |
| `reason_required` | 422 | This change needs a reason |
| `students_undecided` | 409 | Making a year current leaves students without a decision. Can be confirmed |
| `not_present` | 409 | The student has left, or has not joined yet |
| `file_refused` | 422 | The file is the wrong kind, too large, or holds formulas or too many rows. The reason is given |
