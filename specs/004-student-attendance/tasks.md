# Tasks: Student Attendance

**Input**: Design documents from `/specs/004-student-attendance/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US6]**: the user story served. Names in brackets at the end are what the task covers
- `attendance/`, `students/` and `academics/` mean the folders in `backend/src/erp/modules/`

Every operation must match its contract and permission, use the shared reach rules, record its audit event, refuse
closed years and suspended places where it changes something, and have a case in the two isolation tests. Use
invented data only.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 [P] Create the attendance package, allow it to use only public parts, and let nothing but attendance use `students.public`, in attendance/__init__.py and backend/.importlinter [Principle VI, R8]
- [X] T002 [P] Generate types from this feature's contract in frontend/package.json, frontend/src/api/attendance.d.ts and frontend/src/api/client.ts

**Checkpoint**: The checks pass with all 22 operations listed as unbuilt.

## Phase 2: Foundational (Blocking Prerequisites)

**CRITICAL**: No user story work starts before this phase is complete.

- [X] T003 [P] Write tests for the school day rule, the time limit in the school's time zone, and percentages including 74.96%, in backend/tests/unit/test_attendance_rules.py [FR-006, FR-010, FR-020, R3, R4, R9, SC-005]
- [X] T004 [P] Write tests that the database refuses two registers for a section and date, overlapping leave and items of different schools, in backend/tests/isolation/test_attendance_tables.py [FR-005, FR-014]
- [X] T005 [P] Extend the upgrade test with the permissions of contracts/permissions.md in backend/tests/integration/test_permission_upgrade.py [FR-028]
- [X] T006 [P] Add attendance data and a case for each operation to backend/tests/factories.py, backend/tests/isolation/test_all_operations.py and backend/tests/isolation/test_school_and_campus_scope.py [FR-027, SC-003]
- [X] T007 Define the 10 tables in attendance/models.py and backend/src/erp/core/models.py, and create them in backend/migrations/versions/0012_attendance.py [data-model.md]
- [X] T008 Add the six permissions in backend/src/erp/modules/access/catalogue.py and backend/migrations/versions/0013_attendance_permissions.py [FR-024, FR-028]
- [X] T009 Publish who had a place, what a person may see of them, and class teachers, in students/public.py and academics/public.py [FR-004, FR-025, R8]
- [X] T010 [P] Implement the pure rules in attendance/rules.py [FR-006, FR-010, FR-020]
- [X] T011 Implement which sections a person reaches in attendance/reach.py [FR-001, FR-024]
- [X] T012 Answer academic setup about sections and dates in attendance/registration.py, registered in backend/src/erp/main.py and backend/src/erp/worker.py [R8]
- [X] T013 [P] Add audit actions, hidden values, error codes and texts in backend/src/erp/modules/audit/public.py, backend/src/erp/core/request_context.py and backend/locales/en/errors.json [FR-026, FR-030]

**Checkpoint**: Foundational tests and all earlier tests pass.

## Phase 3: User Story 2 - Set the school days (Priority: P1)

- [X] T014 [P] [US2] Write tests for weekly days off, holidays by campus and class, working days, and confirming affected registers, in backend/tests/integration/test_attendance_school_days.py [2.1 to 2.4, FR-007, FR-008, FR-009]
- [X] T015 [US2] Implement settings, days off and calendar days in attendance/school_days.py [FR-007 to FR-010, FR-021, R3]
- [X] T016 [US2] Add the seven operations tagged School days in attendance/schemas.py and attendance/routes_school_days.py
- [X] T017 [US2] Build the screen in frontend/src/features/attendance/SchoolDays.tsx, linked from the academic year [2.1 to 2.4]

**Checkpoint**: Quickstart scenario 2 works.

## Phase 4: User Story 1 - Mark a section (Priority: P1)

- [X] T018 [P] [US1] Write tests for the list, defaults, whole saves, repeats after a lost connection, two people, future dates and who may mark, in backend/tests/integration/test_attendance_registers.py [1.1 to 1.6, FR-001 to FR-006, SC-007, R1, R5]
- [X] T019 [US1] Implement registers in attendance/registers.py [FR-001 to FR-006, R1, R4, R5]
- [X] T020 [US1] Add `getRegister`, `saveRegister` and `listOwnRegisters` in attendance/schemas.py and attendance/routes_registers.py
- [X] T021 [US1] Build the register for one thumb in frontend/src/features/attendance/RegisterPage.tsx, with links on the overview and section pages [1.1 to 1.6, SC-001]
- [X] T022 [US1] Add the phone journey, with a broken connection, to e2e/tests/attendance.spec.ts [SC-007, SC-008]

**Checkpoint**: Quickstart scenario 1 works.

## Phase 5: User Story 3 - Know who is absent and what is missing (Priority: P1)

- [X] T023 [P] [US3] Write tests for counts, unmarked sections, absences, contacts and results in backend/tests/integration/test_attendance_overview.py [3.1 to 3.4, FR-016, FR-017, FR-018, FR-025]
- [X] T024 [US3] Implement the day, absences and contact results in attendance/overview.py [FR-016, FR-017]
- [X] T025 [US3] Add `getCampusDay`, `listAbsences` and `recordAbsenceContact` in attendance/schemas.py and attendance/routes_overview.py
- [X] T026 [US3] Build the page in frontend/src/features/attendance/TodayPage.tsx with a menu entry [3.1 to 3.4, SC-002]

**Checkpoint**: Quickstart scenario 3 works. This is the first usable version.

## Phase 6: User Story 4 - Correct a register (Priority: P2)

- [X] T027 [P] [US4] Write tests for the time limit, reasons, late marking, visible history and closed years in backend/tests/integration/test_attendance_corrections.py [4.1 to 4.4, FR-010 to FR-013, R6]
- [X] T028 [US4] Implement corrections and `listRegisterChanges` in attendance/registers.py and attendance/routes_registers.py [FR-011, FR-012]
- [X] T029 [US4] Show reasons and history in frontend/src/features/attendance/RegisterPage.tsx [4.1 to 4.4]

**Checkpoint**: Quickstart scenario 4 works.

## Phase 7: User Story 5 - Record leave (Priority: P2)

- [X] T030 [P] [US5] Write tests for leave over marked and coming days, shortening, cancelling, overlaps and the time limit in backend/tests/integration/test_attendance_leave.py [1.4, 5.1 to 5.4, FR-014, FR-015, R7]
- [X] T031 [US5] Implement leave in attendance/leaves.py and its four operations in attendance/schemas.py and attendance/routes_leaves.py [FR-014, FR-015]
- [X] T032 [US5] Build leave in frontend/src/features/attendance/Leaves.tsx on the student page, and from the register [5.1 to 5.4]

**Checkpoint**: Quickstart scenario 5 works.

## Phase 8: User Story 6 - Registers and percentages (Priority: P2)

- [X] T033 [P] [US6] Write tests with percentages calculated by hand, moves, unmarked days, the low list and downloads in backend/tests/integration/test_attendance_reports.py [6.1 to 6.4, FR-019 to FR-022, SC-005]
- [X] T034 [US6] Implement month, student, low list and download in attendance/reports.py [FR-019 to FR-022, R2, R9]
- [X] T035 [US6] Add the four operations in attendance/schemas.py and attendance/routes_reports.py
- [X] T036 [US6] Build frontend/src/features/attendance/MonthPage.tsx, frontend/src/features/attendance/StudentAttendance.tsx and frontend/src/features/attendance/LowAttendance.tsx, and complete the journey in e2e/tests/attendance.spec.ts [6.1 to 6.4, SC-008]

**Checkpoint**: Quickstart scenario 6 works, and no operation is unbuilt.

## Phase 9: Polish & Cross-Cutting Concerns

- [X] T037 [P] Time 100 sections saved within 10 minutes and a campus and year of 1.1 million marks in backend/tests/load/attendance_timing.py [SC-004, R2]
- [X] T038 [P] Test that every change and download leaves an event, that the history hides values, and that a closed year stays the same, in backend/tests/integration/test_attendance_privacy.py [FR-013, FR-026, SC-006]
- [X] T039 Check the screens with axe, keyboard, phone size and long text in e2e/tests/accessibility.spec.ts, and record it in specs/004-student-attendance/reviews/accessibility.md [FR-030, SC-008]
- [X] T040 Review security in specs/004-student-attendance/reviews/security.md, including that no staff, card or biometric data is stored [FR-023, FR-029, Principle III]
- [X] T041 Upgrade a database with customers, run every check, and record the results in specs/004-student-attendance/reviews/validation.md [Principle IX]
- [X] T042 [P] Add attendance to README.md and to the demonstration school in e2e/demo/demo.spec.ts

**Checkpoint**: All checks pass.

## Dependencies & Execution Order

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T002 | Now |
| Foundational | T003-T013 | Setup |
| US2 | T014-T017 | Foundational |
| US1 | T018-T022 | US2, because marking depends on school days |
| US3 | T023-T026 | US1 |
| US4 | T027-T029 | US1 |
| US5 | T030-T032 | US1 |
| US6 | T033-T036 | US1 and US2 |
| Polish | T037-T042 | All stories |

Within a story: tests, logic, operations, screens. After US1, the stories US3 to US6 can be built side by side,
apart from shared files. Commit after each phase.

## Implementation Strategy

The first usable version ends with US3. Show it to teachers with invented students before relying on it.

## Where the built files differ from the tasks

- Corrections are tested in `test_attendance_registers.py`, together with marking.
- `getMonthRegister`, `downloadMonthRegister` and `getStudentAttendance` are in `routes_registers.py`, and leave and
  low attendance in `routes_overview.py`.
- Leave on the student page is part of `StudentAttendance.tsx`. The school days screen opens from "Attendance".
- `backend/tests/isolation/test_student_tables.py`, which feature 003 listed but had not received, was added.

## Outside this task list

- A trial with teachers on their own phones (SC-001), and with a screen reader.
- Checking the percentage against the official rules of each board.
- The release gates of features 001 and 003.
