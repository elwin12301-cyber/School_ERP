# Research: Student Records

**Date**: 2026-12-30 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from features 001 and 002 stand and are not repeated. Tests marked "tested" ran on
2026-12-30 with invented data, on the project's own containers, and left nothing behind.

## R1. One student, several schools (FR-003, FR-028, FR-029)

- **Decision**: The student and guardians belong to the organization. Each stay at a school is an
  `admission`. The school of the latest admission sees and changes the present details. When a student joins
  another school, the earlier admission keeps a copy of the name, date of birth and gender, and the earlier
  school sees only that copy and its own history.
- **Rationale**: The history survives transfers, and a former school learns nothing new about the child.
- **Consequence**: A transfer between schools is recorded on or after the first day at the new school, not
  ahead. Until that day the present school still needs the details.
- **Alternatives considered**: A record for each school (loses the link, and readmission becomes a
  duplicate). Letting every past school see the present record (exposes a new address to a school with no
  need for it).

## R2. One place at a time (FR-011, FR-012)

- **Decision**: An enrolment always has a first and a last day inside its year. A PostgreSQL exclusion
  constraint refuses two enrolments of one student on the same day anywhere in the organization. Moving ends
  one row and adds another.
- **Rationale**: The list of a section on any date is a simple question of dates. Two administrators acting
  at once cannot both succeed.
- **Evidence**: Tested: the overlapping row was refused.
- **Consequence**: If the dates of a year change, enrolments that began or ended with the year move with it.
  The change is refused if any other enrolment would fall outside.
- **Alternatives considered**: An open last day (a place in this year would then clash with next year's).

## R3. Roll numbers (FR-014)

- **Decision**: A second exclusion constraint refuses the same number for two different students of a section.
  It allows one student two rows with the same number, for leaving a section and coming back. Numbering a
  whole section skips numbers that belong to students who have left it.
- **Rationale**: Old lists stay correct, and numbers can be swapped in one save.
- **Evidence**: Tested: a second student with the same number was refused, and two students swapped numbers
  in one transaction.

## R4. Admission numbers (FR-002)

- **Decision**: A school sets a prefix, which may contain the year of joining, a number of digits and the
  next number. Every number ever used is kept in its own table, even when a student is deleted or a number
  is corrected. If the proposed number is left unchanged, the server gives the next free one while saving.
- **Rationale**: Two administrators working together never collide, and no number returns.
- **Alternatives considered**: A unique rule on admissions only (deleting a mistaken record would free its
  number).

## R5. Asking academic setup, without it depending on students (FR-016, Edge Cases)

- **Decision**: `academics` gets a `public.py` with what this module needs: years, sections, subjects, the
  lock on a year, and a teacher's own work. It also offers a small list where other modules register answers
  to three questions: who uses this item, who is undecided for this year, and may these dates change.
  `students` registers its answers when the application starts, as job handlers already do.
- **Rationale**: Removing a subject, making a year current and changing its dates must take students into
  account, while `academics` stays unaware of them. Database references stop deletions as a second defence.
- **Consequence**: Removing a subject or combination that students have chosen, or deactivating a section
  with students, is refused with `in_use` and the number of students. Making a year current names how many
  present students have no decision, and must be confirmed.
- **Alternatives considered**: Direct calls from `academics` to `students` (a circular dependency). Events
  handled later (the change would already be saved).

## R6. How teachers see only their own students (FR-018)

- **Decision**: `student.view` alone reaches only students of the person's assignments that have effect
  today. `student.view_all` widens it to the scope of the role. The check is part of the database query of
  every list, search and record.
- **Rationale**: The Teacher role needs no campus-wide permission, so forgetting the narrowing shows too
  little, never too much. Access ends with the assignment because nothing is stored.
- **Consequence**: A teacher of an optional subject sees nobody until subject choices are recorded. The
  screen says so.
- **Alternatives considered**: One permission, with teachers narrowed by role name (custom roles would
  escape the rule).

## R7. Which permissions require MFA

- **Decision**: Every permission that changes student data, imports, downloads or shows restricted details is
  administrative. `teaching.assign` becomes administrative as well.
- **Rationale**: Feature 002 asked for this review (its R7). Someone who can assign teachers can now open
  children's records to them. Identity documents and safety notes deserve more than a password.
- **Consequence**: **Principals must set up MFA at their next sign-in.** Feature 001 only offered it to
  them. Holders of custom roles with `teaching.assign` must do the same.
- **Alternatives considered**: Leaving principals without MFA (one guessed password would expose every
  document in the school).

## R8. Audit history without leaks (FR-019, FR-033)

- **Decision**: Events keep old and new values, as feature 001 requires. The audit module holds a list of the
  permission needed for each student field. A reader without it, at the event's school or campus, sees that
  the field changed but not its values. Names of students are treated the same way.
- **Rationale**: The history is complete for those who may see it and safe for those who may not.
- **Limit**: Values of a detail that was later turned off stay visible in the history to people who may see
  restricted details. Removing personal data from the history belongs to the planned deletion feature.
- **Alternatives considered**: Leaving values out (breaks the requirement to keep earlier values).

## R9. Searching names in any script (FR-020, SC-004)

- **Decision**: Keep a searchable form of each name (Unicode NFKC, lower case, single spaces) and look for
  the text anywhere in it. Phone numbers are stored in international form and searched by digits. No search
  extension is added. Searches are sent in the request body, not in the address.
- **Rationale**: Names and phone numbers in addresses end up in logs and browser history.
- **Evidence**: Tested with 125,000 rows, 25,000 of them in one organization, with row security on. A search
  took about 13 ms. A trigram index was ignored, because PostgreSQL does not let that comparison run before
  the row security check.
- **Limit**: Different spellings, and the same name in another script, are not matched.

## R10. Spreadsheet files (FR-021 to FR-024)

- **Decision**: Accept and create `.xlsx` files with `openpyxl` 3.1.5 and `defusedxml` 0.7.1, two new
  dependencies. Refuse a file over 10 MB, over 50 MB when unpacked, with more than 5,000 rows, or with any
  formula. In downloads, text is written as text, so a name starting with `=` cannot run as a formula.
- **Rationale**: Excel keeps Indian scripts, dates and leading zeros in this format. Both packages have
  permissive licences, and PyPI listed no known vulnerability for `openpyxl`.
- **Evidence**: Tested: 5,000 rows of 30 columns were 0.4 MB, 8.8 MB unpacked, and took 3.9 seconds to read
  without its values held in memory. Formulas were recognized, `00123` kept its zeros, and a file with a
  hidden XML entity was refused.
- **Limit**: `openpyxl` had its last release in June 2024. It is used in one file only, so it can be
  replaced.
- **Alternatives considered**: CSV (Excel often damages Indian scripts, dates and leading zeros in it). Both
  formats (twice the cases to test, and schools can save as `.xlsx`).

## R11. Import in the background (FR-023, FR-024, SC-007)

- **Decision**: An import is for one campus and one year. The file is scanned when uploaded and checked by the
  worker. After confirmation the worker checks it again and saves everything in one transaction, with the
  permissions the person has at that moment. The file and all details taken from it are deleted after saving
  or cancelling, and 24 hours after upload at the latest.
- **Rationale**: Reading alone takes seconds, which would hold up other requests. If the worker stops, the
  transaction is undone and the job runs again. The import's own status prevents saving twice.
- **Consequence**: The job queue needs a start time for later jobs. An import may delay emails, because one
  worker runs all jobs. This is measured, and a second worker is added if the delay exceeds a minute.
- **Alternatives considered**: Saving in the browser's request (a lost connection leaves doubt). Saving row by
  row (leaves partial data).

## R12. Documents and photographs (FR-001, FR-030)

- **Decision**: Scan first. Redraw photographs and pictures, which removes hidden data such as location. Keep
  PDF files unchanged after checking their type. Always send documents as a download that the browser may not
  store or open inside the application. Send photographs through the same permission check as the record.
- **Rationale**: PDF files can contain active content, so they must not run at the application's address.
- **Consequence**: The proxy's limit of 2 MB rises to 11 MB for these uploads and imports only. The
  application reads at most four large uploads at a time, to protect its memory. File storage needs a delete
  function.
- **Limit**: The scanner accepts up to 25 MB by default, which is enough. Files are not encrypted by the
  application. Encrypted storage is already a release gate.
- **Alternatives considered**: Links that open without signing in (can be passed on).

## R13. Promotion (FR-025, FR-026)

- **Decision**: Promoting or repeating adds an enrolment in the next year. Not continuing records leaving on
  the last day of the present year. A student with neither is undecided. No separate decision is stored. The
  next class is the next active one in order with the same board.
- **Rationale**: The result can be corrected with the ordinary tools until the new year is current, and the
  two can never disagree.
- **Consequence**: A student promoted to another campus belongs to the earlier campus until the new year
  becomes current.
- **Alternatives considered**: A stored promotion list applied later (would grow out of date).

## R14. Consents (FR-031)

- **Decision**: Consent records are only added, never changed. The latest one is the present state. A
  correction is a new record.
- **Rationale**: The school may need to show what was agreed on a certain day.

## R15. Details for government reporting (FR-007)

- **Decision**: PEN, APAAR ID and social category are plain optional text of limited length, without format
  checks. Social category has suggestions only.
- **Rationale**: No official field list was found, so a strict rule could refuse correct values.
- **Alternatives considered**: Fixed lists and lengths (invented rules, against principle VII).

## R16. Searching just after a large import (SC-004). Added while building

- **Decision**: After each import, a background job refreshes the statistics that PostgreSQL uses to plan
  searches. The application's account may do this for six student tables only.
- **Rationale**: Until then, PostgreSQL plans as if the tables were nearly empty.
- **Evidence**: Measured on 2026-12-31. The first search after loading 25,000 students took 194 seconds
  without the refresh, and at most 0.2 seconds with it.
- **Alternatives considered**: Waiting for PostgreSQL to do it by itself (takes a minute or more, just when
  a new school looks at its students for the first time).
