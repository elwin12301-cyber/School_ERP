# Tasks: Exams and Report Cards

**Input**: Design documents from `/specs/006-exams-report-cards/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US8]**: the user story served. Names in brackets at the end are what the task covers
- `exams/`, `students/`, `academics/` and `attendance/` mean the folders in `backend/src/erp/modules/`

Every operation must match its contract and permission, record its audit event, refuse suspended places where it changes
something, and have a case in the two isolation tests. Use invented data only.

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 [P] Create the exams package with its import rules in exams/__init__.py and backend/.importlinter [Principle VI]
- [X] T002 [P] Generate types in frontend/package.json, frontend/src/api/exams.d.ts and frontend/src/api/client.ts

**Checkpoint**: The checks pass with all 39 operations listed as unbuilt.

## Phase 2: Foundational (Blocking Prerequisites)

**CRITICAL**: No user story work starts before this phase is complete.

- [x] T003 [P] Write tests for percentages, weights, rounding, grade edges, passing, absent, exempt and ranks, and a random comparison with a second calculation, in backend/tests/unit/test_exam_rules.py [FR-003, FR-014, SC-003, R1, R2, R3, R4]
- [x] T004 [P] Write tests that direct database writes cannot change an issued card, store an impossible mark, cross-link rows or decide one's own request in backend/tests/isolation/test_exam_tables.py [FR-008, FR-016, FR-020, FR-033]
- [x] T005 [P] Extend the upgrade test and the two isolation tests with exams in backend/tests/integration/test_permission_upgrade.py, backend/tests/factories.py and backend/tests/isolation/ [FR-033, FR-034, SC-005]
- [x] T006 Define the 21 tables in exams/models.py and backend/src/erp/core/models.py, and create them in backend/migrations/versions/0017_exams.py [data-model.md]
- [x] T007 Add the eleven permissions in backend/src/erp/modules/access/catalogue.py and backend/migrations/versions/0018_exam_permissions.py [FR-030, FR-034, R13]
- [x] T008 [P] Implement the pure rules in exams/rules.py [FR-003, FR-014, R1 to R4]
- [x] T009 [P] Publish students by subject in students/public.py, terms and own subjects in academics/public.py, and attended days in attendance/public.py [FR-009, FR-019, R5, R12]
- [x] T010 Implement who reaches which section and subject in exams/reach.py, and answer academic setup in exams/registration.py [FR-007, FR-031, R13]
- [x] T011 [P] Add audit actions, hidden values, error codes and texts in backend/src/erp/modules/audit/public.py and backend/locales/en/errors.json [FR-032]

**Checkpoint**: Foundational tests and all earlier tests pass.

## Phase 3: User Story 1 - Set up exams and grading (Priority: P1)

- [x] T012 [P] [US1] Write tests for settings, scales, areas, exams, plans, weights, copying, and changes with marks or published results in backend/tests/integration/test_exam_setup.py [1.1 to 1.5, FR-001 to FR-006, R8]
- [x] T013 [US1] Implement exams/setup.py and exams/plans.py with their operations in exams/schemas.py and exams/routes_setup.py [FR-001 to FR-006]
- [X] T014 [US1] Build frontend/src/features/exams/ExamSetup.tsx and frontend/src/features/exams/PlanPage.tsx [1.1 to 1.5, SC-002]

**Checkpoint**: Quickstart scenario 1 works.

## Phase 4: User Story 2 - Enter marks (Priority: P1)

- [x] T015 [P] [US2] Write tests for own subjects, limits, absent, exempt, missing, choices, movers, repeated and simultaneous saves in backend/tests/integration/test_exam_marks.py [2.1 to 2.7, FR-007 to FR-011, R5, R10]
- [x] T016 [US2] Implement exams/sheets.py and its operations in exams/routes_marks.py [FR-007 to FR-011]
- [X] T017 [US2] Build frontend/src/features/exams/ExamsPage.tsx and frontend/src/features/exams/MarkSheetPage.tsx [2.1 to 2.7, SC-001]

**Checkpoint**: Quickstart scenario 2 works.

## Phase 5: User Story 3 - Check and publish results (Priority: P1)

- [x] T018 [P] [US3] Write tests for progress, returning, missing sheets, preview, changes after the preview, late joiners and late students in backend/tests/integration/test_exam_publishing.py [3.1 to 3.5, FR-013 to FR-019, SC-003, R6, R7]
- [x] T019 [US3] Implement exams/calculation.py and exams/publishing.py, the only file that issues report cards, with their operations in exams/routes_results.py [FR-013 to FR-019]
- [X] T020 [US3] Build frontend/src/features/exams/ProgressPage.tsx and frontend/src/features/exams/PreviewPage.tsx [3.1 to 3.5]

**Checkpoint**: Quickstart scenario 3 works.

## Phase 6: User Story 4 - Print report cards (Priority: P1)

- [x] T021 [P] [US4] Write tests for content, options, later changes, who may open cards and no fee information in backend/tests/integration/test_exam_report_cards.py [4.1 to 4.5, FR-023 to FR-027, SC-009]
- [x] T022 [US4] Implement report cards in exams/results.py [FR-023 to FR-027]
- [X] T023 [US4] Build frontend/src/features/exams/ReportCardsPage.tsx for printing, and the link on the student page [4.1 to 4.5, R11]

**Checkpoint**: Quickstart scenario 4 works.

## Phase 7: User Story 5 - Correct a published mark (Priority: P2)

- [x] T024 [P] [US5] Write tests for asking, approving, one's own request, revisions of exam, term and year cards, and closed years in backend/tests/integration/test_exam_corrections.py [5.1 to 5.4, FR-020, FR-021, FR-025, R9]
- [x] T025 [US5] Implement exams/corrections.py with its operations [FR-020, FR-021, FR-025]
- [X] T026 [US5] Build frontend/src/features/exams/CorrectionsPage.tsx and frontend/src/features/exams/CorrectionForm.tsx [5.1 to 5.4]

**Checkpoint**: Quickstart scenario 5 works. Schools can now use the feature.

## Phase 8: User Story 6 - Co-scholastic grades and remarks (Priority: P2)

- [x] T027 [P] [US6] Write tests for the class teacher, scales, limits and required remarks in backend/tests/integration/test_exam_assessments.py [6.1 to 6.3, FR-012]
- [x] T028 [US6] Implement exams/assessments.py with its operations [FR-012]
- [X] T029 [US6] Build frontend/src/features/exams/AssessmentsPage.tsx [6.1 to 6.3]

**Checkpoint**: Quickstart scenario 6 works.

## Phase 9: User Story 7 - Exam timetable (Priority: P2)

- [x] T030 [P] [US7] Write tests for papers, overlaps, optional subjects and days off in backend/tests/integration/test_exam_timetable.py [7.1 to 7.3, FR-028]
- [x] T031 [US7] Implement exams/timetable.py with its operations [FR-028]
- [X] T032 [US7] Build frontend/src/features/exams/TimetablePage.tsx [7.1 to 7.3]

**Checkpoint**: Quickstart scenario 7 works.

## Phase 10: User Story 8 - Result sheets and comparisons (Priority: P3)

- [x] T033 [P] [US8] Write tests for averages, counts, own subjects and downloads in backend/tests/integration/test_exam_report_cards.py [8.1 to 8.3, FR-018, FR-029]
- [x] T034 [US8] Implement result sheets and the download in exams/results.py [FR-018, FR-029]
- [X] T035 [US8] Build frontend/src/features/exams/ResultSheetPage.tsx [8.1 to 8.3]

**Checkpoint**: Quickstart scenario 8 works, and no operation is unbuilt.

## Phase 11: Polish & Cross-Cutting Concerns

- [X] T036 [P] Time five years of 5,000 students and measure storage in backend/tests/load/exam_timing.py [SC-004, SC-007, R6]
- [x] T037 [P] Test events, hidden values and closed places for every operation in backend/tests/integration/test_exam_privacy.py [FR-031, FR-032, SC-006]
- [X] T038 Write the browser journey in e2e/tests/exams.spec.ts and check the screens in e2e/tests/accessibility.spec.ts [FR-035, SC-008]
- [X] T039 Review security, accessibility and validation in specs/006-exams-report-cards/reviews/ [FR-022, FR-036, Principle III, IX]
- [X] T040 [P] Add exams to README.md and e2e/demo/demo.spec.ts

**Checkpoint**: All checks pass.

## Dependencies & Execution Order

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T002 | Now |
| Foundational | T003-T011 | Setup |
| US1 | T012-T014 | Foundational |
| US2 | T015-T017 | US1 |
| US3 | T018-T020 | US2 |
| US4 | T021-T023 | US3 |
| US5 | T024-T026 | US4 |
| US6 | T027-T029 | US1. Its part in the preview needs US3 |
| US7 | T030-T032 | US1 |
| US8 | T033-T035 | US4 |
| Polish | T036-T040 | All stories |

Parallel example: after US1, the marks of US2 (sheets.py, MarkSheetPage.tsx) and the timetable of US7 (timetable.py,
TimetablePage.tsx) touch different files.

## Implementation Strategy

The first six phases can be shown. Schools must not use the feature before US5, because mistakes could not be corrected.

## Outside this task list

- A trial with teachers (SC-001, SC-002), and the assessment plans of two or three schools.
- The two release gates of [plan.md](plan.md).
