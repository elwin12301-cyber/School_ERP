# Tasks: Admissions

**Input**: Design documents from `/specs/008-admissions/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done
- **[US1]** to **[US9]**: the user story served. Names in brackets at the end are what the task covers
- `admissions/`, `fees/`, `payments/`, `students/`, `access/` mean folders in `backend/src/erp/modules/`

Every operation must match its contract and permission, record its audit event without names of applicants, refuse
suspended places where it changes something, and have a case in the two isolation tests. Invented data only.

## Phase 1: Setup

- [x] T001 Create `admissions/` with its import rules in backend/.importlinter, list the 57 operations as unbuilt in the contract test, and generate frontend types [Principle VI]

## Phase 2: Foundational

- [x] T002 Define tables in admissions/models.py and create them with forced row security in backend/migrations/versions/0022_admissions.py [data-model.md]
- [x] T003 Add the eight permissions in access/catalogue.py and 0023_admission_permissions.py, and error codes and audit actions [FR-035]
- [x] T004 Add the access rule `applicant` with its session cookie in backend/src/erp/core/request_context.py [FR-005, FR-011, R1, R2]
- [x] T005 [P] Write database tests for cross-linked rows, add-only tables and young classes in backend/tests/isolation/test_admission_tables.py [FR-024, FR-037]

**Checkpoint**: All earlier tests pass.

## Phase 3: User Story 1 - Open admissions (P1)

- [x] T006 [P] [US1] Tests for settings, notice, rounds, classes and young classes in backend/tests/integration/test_admission_rounds.py [1.1-1.5]
- [x] T007 [US1] Implement admissions/rounds.py with routes and schemas [FR-001 to FR-004, FR-042, R8]
- [x] T008 [US1] Build the settings and rounds screens in frontend/src/features/admissions/ [1.1-1.5]

## Phase 4: User Story 2 - Apply (P1)

- [x] T009 [P] [US2] Tests for the public page, sending, codes, limits, files and office entry in backend/tests/integration/test_admission_applying.py [2.1-2.7, SC-004, EC]
- [x] T010 [US2] Implement admissions/reach.py, applying.py and office entry in applications.py [FR-005 to FR-012, R1, R2]
- [x] T011 [US2] Build the public pages in frontend/src/features/apply/ and allow larger uploads in infra/proxy/Caddyfile [2.1-2.6]

## Phase 5: User Story 3 - Check (P1)

- [x] T012 [P] [US3] Tests for checks, overrides, document requests, changes and new codes in backend/tests/integration/test_admission_checking.py [3.1-3.5]
- [x] T013 [US3] Implement the checks and office changes in admissions/applications.py [FR-013, FR-014]
- [x] T014 [US3] Build the application list and page in frontend/src/features/admissions/ [3.1-3.5]

## Phase 6: User Story 4 - Decide and offer (P1)

- [x] T015 [P] [US4] Tests for decisions, seats at once, expiry, waiting list, answers and draws in backend/tests/integration/test_admission_deciding.py [4.1-4.6, SC-003]
- [x] T016 [US4] Implement admissions/deciding.py [FR-015 to FR-020, R6, R7]
- [x] T017 [US4] Build decisions, waiting list and draw screens, and the family's offer answer [4.1-4.6]

## Phase 7: User Story 5 - Admit (P1)

- [x] T018 [P] [US5] Tests for admitting, known guardians, readmission, failure and double admission in backend/tests/integration/test_admission_admitting.py [5.1-5.5, SC-006]
- [x] T019 [US5] Publish student creation in students/public.py and implement admissions/admitting.py [FR-029 to FR-031, R3]
- [x] T020 [US5] Build the admit screen [5.1-5.5, SC-002]

**Checkpoint**: Admissions works without fees.

## Phase 8: User Story 6 - Fees (P2)

- [x] T021 [P] [US6] Tests for office and online fees, refunds, carrying over and totals in backend/tests/integration/test_admission_fees.py [6.1-6.5, SC-005]
- [x] T022 [US6] Applicant money in fees/applicants.py, 0025_applicant_money.py, day totals and reports [FR-025 to FR-027, R4]
- [x] T023 [US6] Attempts for applications in payments/, returns, messages and refunds [FR-026, FR-028, R5]
- [x] T024 [US6] Build fee screens for office and family, receipts, refunds, and the payment page rule in infra/proxy/Caddyfile [6.1-6.5]

## Phase 9: User Story 7 - Tests and interviews (P2)

- [x] T025 [P] [US7] Tests for steps, places, results and young classes in backend/tests/integration/test_admission_steps.py [7.1-7.5]
- [x] T026 [US7] Implement admissions/steps.py and its screens [FR-021 to FR-024]

## Phase 10: User Story 8 - Enquiries (P2)

- [x] T027 [P] [US8] Tests for enquiries and the public form in backend/tests/integration/test_admission_enquiries.py [8.1-8.5]
- [x] T028 [US8] Implement admissions/enquiries.py and its screens [FR-032, FR-033]

## Phase 11: User Story 9 - Reports (P3)

- [ ] T029 [P] [US9] Tests for figures, downloads and deletion in backend/tests/integration/test_admission_reports.py [9.1-9.3, SC-008]
- [ ] T030 [US9] Implement admissions/reports.py and admissions/cleanup.py, and the overview screen [FR-034, FR-038, R9]

## Phase 12: Polish

- [ ] T031 [P] Browser journeys with accessibility checks in e2e/tests/admissions.spec.ts [SC-001, SC-009]
- [ ] T032 [P] Speed script in backend/tests/load/admission_timing.py [SC-010, R11]
- [ ] T033 README, demonstration data, and reviews in specs/008-admissions/reviews/ [Principle III, V, IX]
- [ ] T034 Run every check and the browser tests, and record the results in specs/008-admissions/reviews/validation.md

## Dependencies and order

Phases in order. Each story builds on the ones before it; US7 and US8 are independent of US6. Tests are written with
their story. Commit after each phase.
