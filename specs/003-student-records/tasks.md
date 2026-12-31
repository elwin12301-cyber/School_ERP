# Tasks: Student Records

**Input**: Design documents from `/specs/003-student-records/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution. In each story, write the tests first and confirm
that they fail before implementing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US8]**: the user story served
- Names in brackets at the end are the requirements, scenarios, success criteria or research decisions
  covered. "4.2" means Story 4, scenario 2. "EC" means an edge case
- Names such as `createStudent` are operation IDs in [openapi.yaml](contracts/openapi.yaml)
- `students/` and `academics/` mean the folders in `backend/src/erp/modules/`

Every operation must match its contract and permission, use the shared visibility rules, record its audit
event, refuse closed years and suspended places where it changes something, and have a case in the two
isolation tests. When it is built, remove it from the unbuilt list in
backend/tests/contract/test_contract.py. Use invented data only.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: The project accepts a third feature.

- [X] T001 [P] Create the students package and allow it to use only the public parts of access, identity, organizations, audit and academics, with `academics` forbidden to use it, in students/__init__.py and backend/.importlinter [Principle VI]
- [X] T002 [P] Generate types from this feature's contract and add them to the web API client in frontend/package.json, frontend/src/api/students.d.ts and frontend/src/api/client.ts
- [X] T003 [P] Add `openpyxl` and `defusedxml` with locked versions in backend/pyproject.toml and backend/uv.lock, and confirm that the dependency audit passes [R10]

**Checkpoint**: `scripts/check.ps1` passes with all 56 operations listed as unbuilt in backend/tests/contract/test_contract.py.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Tables, permissions, visibility and changes to earlier features.

**CRITICAL**: No user story work starts before this phase is complete.

### Tests

- [X] T004 [P] Write tests that direct database writes cannot give a student two places or overlapping admissions, share a roll number, repeat an admission or certificate number, make two main contacts, or join items of different schools or classes, in backend/tests/isolation/test_student_tables.py [FR-002, FR-009, FR-011, FR-013, FR-014, FR-037, R2, R3]
- [X] T005 [P] Extend the migration test: standard roles gain exactly the permissions in contracts/permissions.md, custom roles do not change, `teaching.assign` requires MFA, and forced row security is back on, in backend/tests/integration/test_permission_upgrade.py [FR-035, R7]
- [X] T006 [P] Write tests for names in Indian scripts, search forms, phone numbers, admission number patterns, dates and status in backend/tests/unit/test_student_rules.py [FR-001, FR-002, FR-008, FR-020, EC]
- [X] T007 [P] Write tests of every kind of detail against every standard role, and of teachers whose assignment has ended, has not started, or is for an optional subject, in backend/tests/integration/test_student_visibility.py, growing with each story [3.2, 3.3, 3.4, FR-017, FR-018, FR-019, SC-003, R6]
- [X] T008 [P] Write tests that academic setup refuses to remove or deactivate what students use, moves places when the dates of a year change, and asks before leaving students undecided, in backend/tests/integration/test_student_registration.py [5.4, FR-016, R5, EC]
- [X] T009 [P] Write tests that audit readers without the permission see that a detail changed but no value or student name, in backend/tests/integration/test_student_history.py, growing with each story [1.5, FR-019, FR-033, R8]
- [X] T010 [P] Add two customers' invented students and a case for each operation to backend/tests/factories.py and backend/tests/isolation/test_all_operations.py, growing with each story [FR-034, SC-003]
- [X] T011 [P] Add cases for the wrong school and campus to backend/tests/isolation/test_school_and_campus_scope.py, growing with each story [FR-017, SC-003]
- [X] T012 [P] Write tests for the request size limits, four large uploads at a time, deleting a stored file, and jobs with a start time, in backend/tests/integration/test_large_uploads.py and backend/tests/integration/test_jobs.py [FR-024, FR-030, R11, R12]

### Implementation

- [X] T013 Define the 15 tables in students/models.py and register them in backend/src/erp/core/models.py [data-model.md]
- [X] T014 Create the tables, references, exclusion rules, grants and row security in backend/migrations/versions/0009_students.py [FR-002, FR-011, FR-014, FR-034, R2, R3, R4]
- [X] T015 Add the ten permissions and standard roles to backend/src/erp/modules/access/catalogue.py; update existing customers and make `teaching.assign` administrative in backend/migrations/versions/0010_student_permissions.py [FR-017, FR-035, R7]
- [X] T016 [P] Implement the pure rules in students/rules.py [FR-001, FR-002, FR-008, FR-020]
- [X] T017 Publish years, sections, subjects, the locked open year, a teacher's own work, and the registration of answers in academics/public.py [FR-016, FR-018, R5]
- [X] T018 Ask the registered modules in academics/class_setup.py, academics/sections.py and academics/years.py, and add the undecided and affected students to specs/002-academic-setup/contracts/openapi.yaml, academics/schemas.py and frontend/src/api/academics.d.ts [5.4, FR-016, R5]
- [X] T019 Implement which students a person may see and which of their details in students/visibility.py, for use by every operation [FR-017, FR-018, FR-019, FR-029, R1, R6]
- [X] T020 Answer the questions of academic setup in students/registration.py, and register it when the API and the worker start, in backend/src/erp/main.py and backend/src/erp/worker.py [FR-016, R5]
- [X] T021 [P] Add the audit actions, and the permission needed to read each student field, in backend/src/erp/modules/audit/public.py, service.py and routes.py [FR-019, FR-033, R8]
- [X] T022 [P] Add the new error codes and English text in backend/src/erp/core/request_context.py and backend/locales/en/errors.json [FR-036]
- [X] T023 [P] Add a start time to jobs in backend/src/erp/core/jobs.py, a delete function in backend/src/erp/adapters/storage.py, and size limits for photographs, documents and imports in backend/src/erp/core/request_context.py and infra/proxy/Caddyfile [FR-024, FR-030, R11, R12]
- [X] T024 [P] Add readable names for the new permissions and audit actions in frontend/src/features/roles/RoleEditor.tsx, frontend/src/features/audit/actions.ts and frontend/src/locales/en/common.json [FR-033, FR-036]
- [X] T025 Show undecided and affected students before confirming, in the academic setup screens in frontend/src/features/academics/ [5.4, R5]

**Checkpoint**: Foundational tests pass, and the tests of features 001 and 002 still pass.

## Phase 3: User Story 1 - Add a student and guardians (Priority: P1)

**Goal**: A student exists with an admission number and guardians.

**Independent Test**: Add a student with two guardians, then a sibling, and confirm that both show the same guardians.

### Tests for User Story 1

- [X] T026 [P] [US1] Write tests for adding and changing a student, required reasons, deletion before any place, two people editing, and photographs, in backend/tests/integration/test_student_people.py [1.1, 1.5, FR-001, FR-003, FR-005, FR-006, EC]
- [X] T027 [P] [US1] Write tests for proposed, changed, repeated and simultaneous admission numbers, and numbers of deleted students, in backend/tests/integration/test_student_numbers.py [1.1, 1.2, FR-002, R4]
- [X] T028 [P] [US1] Write tests for shared guardians, one main contact, separate addresses, a missing phone, and that no account or message is created, in backend/tests/integration/test_student_guardians.py [1.4, FR-008, FR-009, FR-010, EC]
- [X] T029 [P] [US1] Write tests that the duplicate warning gives the same answer about any student outside the person's scope, in backend/tests/integration/test_student_duplicates.py [1.3, FR-004]

### Implementation for User Story 1

- [X] T030 [US1] Implement number patterns and school settings in students/settings.py [FR-002, FR-007, R4]
- [X] T031 [US1] Implement giving, changing and keeping admission numbers in students/admissions.py [FR-002, FR-005, R4]
- [X] T032 [US1] Implement guardians and links, limited to children the person may see, in students/guardians.py [FR-008, FR-009, FR-010]
- [X] T033 [US1] Implement students, duplicate checks and redrawn photographs in students/people.py [FR-001, FR-003, FR-004, FR-005, R12]
- [X] T034 [US1] Add the operations tagged Students (except search, restricted details), Guardians, `getNextAdmissionNumber`, `updateAdmission`, `getStudentSettings` and `updateStudentSettings` in students/schemas.py and students/routes_people.py [FR-001 to FR-009]
- [X] T035 [US1] Build the add form with proposed number, guardian search and duplicate warning in frontend/src/features/students/StudentForm.tsx [1.1, 1.3, 1.4, SC-001]
- [X] T036 [US1] Build the student page with changes and reasons in frontend/src/features/students/StudentPage.tsx [1.4, 1.5]
- [X] T037 [P] [US1] Build the number pattern part of frontend/src/features/students/StudentSettings.tsx [FR-002]
- [X] T038 [US1] Add routes and menu entries by permission in frontend/src/app/App.tsx and frontend/src/app/Navigation.tsx, and the journey to e2e/tests/students.spec.ts [FR-036, SC-008]

**Checkpoint**: Quickstart scenario 1 works.

## Phase 4: User Story 2 - Place students in classes (Priority: P1)

**Goal**: Every section has a correct list for any date.

**Independent Test**: Enrol students in two sections, move one, and confirm both lists before and after the move.

### Tests for User Story 2

- [X] T039 [P] [US2] Write tests for enrolling several, a second place, moves by date, leaving on the first day, full sections, and simultaneous requests, in backend/tests/integration/test_student_places.py [2.1, 2.2, 2.4, 2.5, FR-011, FR-012, FR-015, EC]
- [X] T040 [P] [US2] Write tests for roll numbers by name and admission number, swaps, and numbers of students who left, in backend/tests/integration/test_student_roll_numbers.py [2.6, FR-014, R3]
- [X] T041 [P] [US2] Write tests for combinations and optional subjects, and for moves inside and between classes, in backend/tests/integration/test_student_choices.py [2.3, FR-013]
- [X] T042 [P] [US2] Add every changing operation of this feature to the closed-year comparison, growing with each story, in backend/tests/integration/test_academic_closed_years.py [FR-016, FR-026]

### Implementation for User Story 2

- [X] T043 [US2] Implement places, moves and roll numbers in students/places.py [FR-011, FR-012, FR-014, FR-015, FR-016, R2, R3]
- [X] T044 [US2] Implement subject choices in students/choices.py [FR-013]
- [X] T045 [US2] Add `listSectionStudents`, `enrolStudents`, `moveStudent`, `updatePlace`, `removePlace`, `giveRollNumbers`, `getChoices` and `setChoices` in students/schemas.py and students/routes_places.py, and the place in `createStudent` [FR-011 to FR-015]
- [X] T046 [US2] Build the section list with date, enrolment and roll numbers in frontend/src/features/students/SectionStudents.tsx [2.1, 2.4, 2.5, 2.6]
- [X] T047 [P] [US2] Build the move form in frontend/src/features/students/MoveForm.tsx [2.2, 2.4]
- [X] T048 [P] [US2] Build subject choices, one student after another, in frontend/src/features/students/SubjectChoices.tsx [2.3]
- [X] T049 [US2] Add the journey to e2e/tests/students.spec.ts [SC-001, SC-008]

**Checkpoint**: Quickstart scenario 2 works.

## Phase 5: User Story 3 - Find students and see only what the work needs (Priority: P1)

**Goal**: Staff find students and see only permitted details.

**Independent Test**: Search as an administrator, class teacher, subject teacher and staff of another campus, and compare.

### Tests for User Story 3

- [X] T050 [P] [US3] Write tests for search by name in several scripts, number, guardian and phone, filters, pages, and refusal of guardian matches without the permission, in backend/tests/integration/test_student_search.py [3.1, FR-019, FR-020, R9]
- [X] T051 [P] [US3] Write tests for restricted details, each reporting detail turned on and off, and audited viewing, in backend/tests/integration/test_student_restricted.py [3.5, 3.6, FR-007, FR-019, FR-033]
- [X] T052 [P] [US3] Write tests for permitted columns, recent proof of identity, names that look like formulas, the row limit and audit of downloads, in backend/tests/integration/test_student_export.py [FR-019, FR-021, R10]
- [X] T053 [P] [US3] Write a test that runs the main journeys and finds no invented name or phone number in logs or addresses, in backend/tests/integration/test_student_logs.py [FR-019, R9]

### Implementation for User Story 3

- [X] T054 [US3] Implement search in students/search.py [FR-019, FR-020, R9]
- [X] T055 [US3] Implement restricted details and their audited viewing in students/restricted.py [FR-007, FR-019, FR-033]
- [X] T056 [US3] Implement writing of files in backend/src/erp/adapters/spreadsheet.py and downloads in students/exports.py [FR-021, R10]
- [X] T057 [US3] Add `searchStudents`, `getRestrictedDetails`, `setRestrictedDetails` and `exportStudents` in students/schemas.py and students/routes_search.py [FR-007, FR-020, FR-021]
- [X] T058 [US3] Build search, filters and download in frontend/src/features/students/StudentsPage.tsx [3.1, FR-021]
- [X] T059 [P] [US3] Build restricted details, opened separately, in frontend/src/features/students/RestrictedDetails.tsx, and their switches in frontend/src/features/students/StudentSettings.tsx [3.5, 3.6]
- [X] T060 [P] [US3] Build a teacher's own students from "My teaching", with a clear message when subject choices are missing, in frontend/src/features/students/MyStudents.tsx [3.2, 3.3, R6]
- [X] T061 [US3] Add journeys of a class teacher, subject teacher, principal and accountant to e2e/tests/students.spec.ts [3.2, 3.3, SC-003, SC-008]

**Checkpoint**: Quickstart scenario 3 works for the details built so far.

## Phase 6: User Story 4 - Bring in existing students (Priority: P1)

**Goal**: A school loads its present students from one file.

**Independent Test**: Load 1,000 invented students with deliberate mistakes, correct the file, and confirm the counts.

### Tests for User Story 4

- [X] T062 [P] [US4] Write tests for wrong types, oversized and unpacking-bomb files, formulas, XML entities, unreadable text and too many rows in backend/tests/unit/test_spreadsheet.py [FR-022, R10, EC]
- [X] T063 [P] [US4] Write tests for row problems, students left out, proposed guardian matches, missing phones and restricted columns, in backend/tests/integration/test_student_import.py [4.1, 4.2, 4.4, 4.5, FR-019, FR-022, FR-023]
- [X] T064 [P] [US4] Write tests for a failure at each stage, a stopped worker, confirming twice, permissions lost before saving, and data changed since the check, in backend/tests/integration/test_student_import_failures.py [4.3, FR-023, SC-007, R11, EC]
- [X] T065 [P] [US4] Write tests that files and details taken from them are gone after saving, cancelling and 24 hours, in backend/tests/integration/test_student_import_cleanup.py [FR-024]

### Implementation for User Story 4

- [X] T066 [US4] Implement safe reading and the template in backend/src/erp/adapters/spreadsheet.py [4.1, FR-022, R10]
- [X] T067 [US4] Implement checking, matches and saving in one transaction in students/imports.py [FR-022, FR-023, R11]
- [X] T068 [US4] Implement the background jobs and file deletion in students/import_jobs.py, and register them in backend/src/erp/worker.py [FR-024, R11]
- [X] T069 [US4] Add the six import operations in students/schemas.py and students/routes_imports.py [FR-022, FR-023]
- [X] T070 [US4] Build template, upload, progress, problems, matches and confirmation in frontend/src/features/students/ImportPage.tsx, with a warning against real data before the release gates [4.1 to 4.5, SC-002]
- [X] T071 [US4] Add the journey to e2e/tests/student-import.spec.ts [SC-008]

**Checkpoint**: Quickstart scenario 4 works. This is the first usable version.

## Phase 7: User Story 5 - Move students to the next year (Priority: P2)

**Goal**: A section is promoted as a whole.

**Independent Test**: Promote a section with one student repeating and one leaving, and confirm that this year is unchanged.

### Tests for User Story 5

- [X] T072 [P] [US5] Write tests for proposals, the last class, repeating, not continuing, preview, corrections, another campus, undecided students and a failure partway, in backend/tests/integration/test_student_promotion.py [5.1 to 5.5, FR-025, FR-026, SC-007, R13]

### Implementation for User Story 5

- [X] T073 [US5] Implement recording and cancelling of leaving, which promotion needs, in students/admissions.py [FR-027, R13]
- [X] T074 [US5] Implement proposals and saving in students/promotion.py [FR-025, FR-026, R13]
- [X] T075 [US5] Move students to their new campus when a year becomes current, in students/registration.py [R13]
- [X] T076 [US5] Add `getPromotionPlan` and `promoteStudents` in students/schemas.py and students/routes_places.py [FR-025]
- [X] T077 [US5] Build the promotion screen in frontend/src/features/students/PromotionPage.tsx, linked from the section list, and add the journey to e2e/tests/students.spec.ts [5.1, 5.2, 5.3, 5.5, SC-005, SC-008]

**Checkpoint**: Quickstart scenario 5 works.

## Phase 8: User Story 6 - Transfer and leaving (Priority: P2)

**Goal**: Lists are right after a student leaves, and the history is kept.

**Independent Test**: Record leaving, find the former student, and readmit them.

### Tests for User Story 6

- [X] T078 [P] [US6] Write tests for leaving, cancelling it, late entry after a year closed, readmission and campus moves in backend/tests/integration/test_student_leaving.py [6.1, 6.2, 6.3, FR-027, FR-028]
- [X] T079 [P] [US6] Write tests for transfer with permission at one and both schools, and for what the earlier school receives after every detail changes, in backend/tests/integration/test_student_transfer.py [6.4, FR-029, R1]
- [X] T080 [P] [US6] Write tests for certificate numbers, dates, reasons and repeated numbers in backend/tests/integration/test_student_certificates.py [6.5, FR-037]

### Implementation for User Story 6

- [X] T081 [US6] Implement readmission, transfer with kept details, and certificates in students/admissions.py [FR-028, FR-029, FR-037, R1]
- [X] T082 [US6] Add `recordLeaving`, `cancelLeaving`, `setTransferCertificate`, `readmitStudent` and `transferStudent` in students/schemas.py and students/routes_admissions.py [FR-027, FR-028, FR-029, FR-037]
- [X] T083 [US6] Build the leaving, readmission, transfer and certificate forms, which show the effect first, in frontend/src/features/students/AdmissionForms.tsx, and add the journey to e2e/tests/students.spec.ts [6.1 to 6.5, SC-008]

**Checkpoint**: Quickstart scenario 6 works, except the copy of a certificate.

## Phase 9: User Story 7 - Keep documents and consents (Priority: P2)

**Goal**: Documents and consents are stored, protected and easy to find.

**Independent Test**: Add a birth certificate, confirm that a class teacher cannot see it, and that each viewing is logged.

### Tests for User Story 7

- [X] T084 [P] [US7] Write tests for file types, size, EICAR, a PDF renamed as a picture, removed picture data, download headers, hidden listing and audited viewing, in backend/tests/integration/test_student_documents.py [7.1, 7.2, FR-019, FR-030, FR-033, R12]
- [X] T085 [P] [US7] Write tests for the privacy notice, consents, withdrawal and present state in backend/tests/integration/test_student_consents.py [7.3, FR-031, R14]

### Implementation for User Story 7

- [X] T086 [US7] Implement documents, and the copy of a certificate, in students/documents.py [FR-030, FR-037, R12]
- [X] T087 [P] [US7] Implement purposes and consents in students/consents.py [FR-031, R14]
- [X] T088 [US7] Add the document, consent and purpose operations in students/schemas.py and students/routes_documents.py [FR-030, FR-031]
- [X] T089 [US7] Build documents and the certificate copy in frontend/src/features/students/Documents.tsx [7.1, 7.2, 6.5]
- [X] T090 [P] [US7] Build consents in frontend/src/features/students/Consents.tsx and purposes in frontend/src/features/students/StudentSettings.tsx [7.3]
- [X] T091 [US7] Add the journey to e2e/tests/student-documents.spec.ts [SC-008]

**Checkpoint**: Quickstart scenarios 3 and 7 work in full.

## Phase 10: User Story 8 - Houses (Priority: P3)

**Goal**: Schools that use houses can place students in them.

**Independent Test**: Create two houses and give students to each, singly and for a whole section.

### Tests for User Story 8

- [X] T092 [P] [US8] Write tests for equal sharing, keeping existing houses, single changes, and schools without houses, in backend/tests/integration/test_student_houses.py [8.1, 8.2, FR-032]

### Implementation for User Story 8

- [X] T093 [US8] Implement houses and sharing out in students/houses.py, and add the five house operations in students/schemas.py and students/routes_settings.py [FR-032]
- [X] T094 [US8] Build houses in frontend/src/features/students/StudentSettings.tsx and frontend/src/features/students/SectionStudents.tsx, hidden when a school has none, and add the journey to e2e/tests/students.spec.ts [8.1, 8.2, SC-008]

**Checkpoint**: Quickstart scenario 8 works, and the list of unbuilt operations is empty.

## Phase 11: Polish & Cross-Cutting Concerns

- [X] T095 [P] Time searches with 25,000 invented students, a section list, an import of 5,000 rows and the email delay meanwhile, in backend/tests/load/students.py [SC-004, SC-005, R9, R11]
- [X] T096 [P] Test that every changing operation, viewing, import and download leaves an audit event in backend/tests/integration/test_audit_coverage.py [FR-033, SC-006]
- [X] T097 [P] Test long text, right-to-left layout and names in Tamil, Hindi and Urdu on the new screens in e2e/tests/languages.spec.ts [FR-036, EC]
- [X] T098 Review the new screens by keyboard, on a phone size and with axe, and record the result in specs/003-student-records/reviews/accessibility.md [FR-036, SC-008]
- [X] T099 Review the feature against OWASP ASVS and the API Security Top 10, chiefly access to children's data and files, and record the result in specs/003-student-records/reviews/security.md [Principle III]
- [X] T100 Migrate a copy of a feature 002 database that has data, and record the result in specs/003-student-records/reviews/validation.md [FR-035, Principle IX]
- [X] T101 [P] Update README.md with the new screens, principals' MFA, import and the ban on real student data [R7]
- [X] T102 Run every quickstart scenario, `scripts/check.ps1` and all browser tests, and record what passed and what still needs people in specs/003-student-records/reviews/validation.md [All]

## Dependencies & Execution Order

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T003 | Now |
| Foundational | T004-T025 | Setup |
| US1 | T026-T038 | Foundational |
| US2 | T039-T049 | US1 |
| US3 | T050-T061 | US2, because results show classes |
| US4 | T062-T071 | US3, because it reuses search, restricted details and file writing |
| US5 | T072-T077 | US2 |
| US6 | T078-T083 | US5, which records leaving |
| US7 | T084-T091 | US6, for the certificate copy |
| US8 | T092-T094 | US2 |
| Polish | T095-T102 | All stories |

### Within Each User Story

Tests, then logic, then API operations, then screens. Tasks that edit the same file, such as `schemas.py`,
`admissions.py`, `StudentSettings.tsx` or `students.spec.ts`, must not run at the same time.

### Parallel Opportunities

- The foundational tests can be written together, and so can tests in different files of one story.
- After US2, US5 and US8 can be built beside US3, apart from shared files.

## Parallel Example: User Story 1

```text
Together: test_student_people.py, test_student_numbers.py,
          test_student_guardians.py, test_student_duplicates.py
Then in order: settings.py, admissions.py, guardians.py, people.py, routes_people.py
Then in order: StudentForm.tsx, StudentPage.tsx
```

## Implementation Strategy

1. **Smallest useful step (US1)**: finish T001-T038, then run quickstart scenario 1.
2. **First usable version (all P1 stories)**: finish T039-T071. Show it to a school with invented data.
3. **Complete feature**: finish T072-T102.

Commit after each phase. Mark a task complete only when its tests pass.

## Where the built files differ from the tasks

- Some tests share a file: registration and closed years are covered in `test_student_places.py`,
  `test_student_promotion.py` and `test_student_privacy.py`; numbers, guardians and duplicates in
  `test_student_people.py`; search, restricted details, history and downloads in
  `test_student_visibility.py`; all import tests in `test_student_import.py`; certificates and transfer in
  `test_student_leaving.py`; consents, houses and large files in `test_student_documents.py`.
- Reading an import file is in `students/import_file.py`. Long and right-to-left text is checked in
  `e2e/tests/accessibility.spec.ts`. Timing is in `backend/tests/load/student_timing.py`.
- A teacher's own students use the section list and the "Students" page instead of a separate screen.
- `npm --prefix e2e run demo` was added. It creates a school with invented students.

## Outside this task list

- A trial with school staff for SC-001, SC-002 and SC-005.
- The release gates of feature 001 and the two in [plan.md](plan.md): legal review, and a restored backup.
