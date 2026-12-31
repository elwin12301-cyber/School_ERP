# Data Model: Student Records

**Date**: 2026-12-30 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

Those of [feature 001](../001-tenant-identity-access/data-model.md) and
[feature 002](../002-academic-setup/data-model.md) apply: every table is a customer table with forced row
security, references include the organization and, where shown, the school, and **versioned** items refuse
old copies.

"Today" is in the organization's time zone. Status is worked out from dates and never stored.

```mermaid
erDiagram
  STUDENT ||--|{ ADMISSION : has
  SCHOOL ||--o{ ADMISSION : receives
  STUDENT ||--o| RESTRICTED_DETAILS : has
  STUDENT ||--|{ GUARDIAN_LINK : has
  GUARDIAN ||--|{ GUARDIAN_LINK : "linked by"
  ADMISSION ||--o{ ENROLMENT : contains
  SECTION ||--o{ ENROLMENT : lists
  STUDENT ||--o{ SUBJECT_CHOICE : makes
  YEAR_CLASS ||--o{ SUBJECT_CHOICE : "offered in"
  SUBJECT_CHOICE ||--o{ CHOSEN_SUBJECT : contains
  ADMISSION ||--o{ STUDENT_DOCUMENT : keeps
  ADMISSION ||--o{ CONSENT : keeps
  CONSENT_PURPOSE ||--o{ CONSENT : "agreed for"
  HOUSE ||--o{ ADMISSION : groups
  CAMPUS ||--o{ STUDENT_IMPORT : "loaded for"
```

## People

### students (versioned)

| Field | Rules |
|---|---|
| full_name | 1 to 200 characters, any script. One field, because a family name is optional |
| search_name | Made from `full_name` (R9). Indexed with the organization |
| born_on | Required, in the past, at most 100 years ago |
| gender | `female`, `male`, `other` or `not_stated` |
| address, mother_tongue, nationality, previous_school | Optional |
| photo_file_key | Optional, redrawn picture |

Name, date of birth and gender change only with a reason. A student can be deleted only before any
enrolment. The deletion also removes the admission, guardian links, documents and photograph.

### student_restricted_details (versioned)

One optional row for each student: `contact_note` (up to 1,000 characters), `pen`, `apaar_id` (each up to 20)
and `social_category` (up to 50). Kept apart so that ordinary queries never load it. Each detail is shown
only while the school of the latest admission has it turned on. The note does not depend on a setting.

### guardians (versioned)

| Field | Rules |
|---|---|
| full_name, search_name | As for students |
| phone | International form. Required, except for imported guardians |
| other_phone, email, address, occupation, language | Optional |

A guardian with no remaining link is deleted.

### guardian_links (versioned)

`student_id` and `guardian_id` (unique together), `relationship` (`mother`, `father`, `grandparent`,
`sibling`, `relative`, `legal_guardian` or `other`), `is_main`, `is_emergency`. Exactly one main contact for
each student: the database refuses a second, and code refuses to remove the last.

## Schools

### student_settings (versioned)

One row for each school, created on first change: `number_prefix`, `number_digits`, `next_number`, `pen_on`,
`apaar_on`, `social_category_on`. Without a row: no prefix, 4 digits, starting at 1, all three off.

### admission_numbers

`school_id` and `number` (unique together, ignoring case). Rows are never deleted or changed (R4).

### admissions (versioned)

| Field | Rules |
|---|---|
| student_id, school_id | Required. Admissions of one student never overlap |
| campus_id | Present campus, same school |
| number | Present in `admission_numbers`. Changes need a reason |
| joined_on | Required |
| last_day, leaving_reason, leaving_note | Empty until leaving. `completed`, `other_school`, `moved_away` or `other`. Not before joining |
| certificate_number, certificate_issued_on, certificate_document_id | Only after leaving. The number is unique in the school. Changes need a reason |
| house_id | Optional, same school |
| latest, latest_in_school | The student's latest admission, and the latest one in this school. At most one `latest` for each student |
| kept_name, kept_search_name, kept_born_on, kept_gender | Copied when the student joins another school (R1) |

### houses (versioned)

`school_id`, `name` (unique in the school), `status`.

## Places in classes

### enrolments (versioned)

| Field | Rules |
|---|---|
| student_id, admission_id | Same student. Inside the dates of the admission |
| year_id, section_id | Same school and year. The section is active when the place is given |
| starts_on, ends_on | Inside the year. One place on any day in the organization (R2) |
| roll_number | Optional, 1 to 9999. Never shared by two students of a section (R3) |

A row can be deleted only if it starts today or later. Nothing changes in a closed year.

### subject_choices (versioned) and chosen_subjects

One choice for each student and year class, with an optional `combination_id` of that year class.
`chosen_subjects` lists further optional subjects. The database refuses subjects of another class. A move to
another section of the class keeps the choice. A move to another class needs a new one. A chosen subject that
later becomes compulsory stays recorded and has no further effect.

## Files and agreements

### student_documents

`student_id`, `admission_id` (whose school keeps it), `name` (with suggestions), `file_key`, `media_type`
(`application/pdf` or `image/jpeg`), `size`, `added_by`, `added_at`. A document used as a certificate copy
cannot be deleted.

### consent_purposes (versioned)

`school_id`, `name` (unique in the school), `description`, `status`.

### consents

`student_id`, `admission_id`, `guardian_id`, `purpose_id` (empty for the privacy notice), `state` (`received`
for the notice; `given` or `withdrawn` for a purpose), `on`, `method` (`paper`, `in_person`, `email` or
`phone`), `recorded_by`, `recorded_at`. Rows are never changed (R14). The guardian's name is copied, so the
record stays readable.

### student_imports (versioned)

| Field | Rules |
|---|---|
| campus_id, year_id | Same school. The year is planned, current or reopened |
| file_name, file_key | `file_key` is emptied when the file is deleted |
| status | See below |
| result | Counts, problems (row, column, code), rows left out, proposed guardian matches. Emptied with the file, except the counts |
| started_by, confirmed_by, times | Required for the audit history |

```mermaid
stateDiagram-v2
  [*] --> checking: upload
  checking --> problems: something is wrong
  checking --> ready: no problems
  ready --> saving: confirm
  saving --> saved: everything stored
  saving --> problems: something changed since the check
  checking --> failed: error after 5 attempts
  saving --> failed: error after 5 attempts
  problems --> cancelled: cancel
  ready --> cancelled: cancel
  problems --> expired: 24 hours
  ready --> expired: 24 hours
```

Columns of the template: student name, date of birth, gender, admission number, joining date, class, section,
roll number, combination, optional subjects, address, mother tongue, nationality, previous school, and name,
relationship, phone and email for up to two guardians. Restricted details that are turned on are added for
people who may see them. Required: name, date of birth, gender, joining date and one guardian name with
relationship. An empty admission number takes the next one.

A row matches an existing student if the admission number is used in the school, or the name and date of birth
are the same. It is left out. If the person may not see the matching student, only the row is reported.

## Changes of a student's status

```mermaid
stateDiagram-v2
  [*] --> upcoming: joining date is ahead
  [*] --> present: added
  upcoming --> present: joining date
  present --> former: last day has passed
  former --> present: readmission, new admission
  present --> present: transfer to another school
```

Recording leaving ends the present place on the last day and removes places that start later. Cancelling it
restores the present place to the end of its year if nothing has replaced it.

## Requirement coverage

| Requirements | Where |
|---|---|
| FR-001 to FR-006 | students, admissions, admission_numbers |
| FR-007 | student_restricted_details, student_settings |
| FR-008 to FR-010 | guardians, guardian_links |
| FR-011 to FR-016 | enrolments, subject_choices |
| FR-017 to FR-021, FR-035 | [permissions.md](contracts/permissions.md) |
| FR-022 to FR-024 | student_imports |
| FR-025 to FR-029, FR-037 | enrolments, admissions |
| FR-030, FR-031 | student_documents, consent_purposes, consents |
| FR-032 | houses, admissions |
| FR-033, FR-034 | Audit events; row security on every table |
