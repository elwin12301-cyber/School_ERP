# Tasks: Fees

**Input**: Design documents from `/specs/005-fees/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US8]**: the user story served. Names in brackets at the end are what the task covers
- `fees/`, `students/` and `academics/` mean the folders in `backend/src/erp/modules/`

Every operation must match its contract and permission, record its audit event, refuse suspended places where it changes
something, and have a case in the two isolation tests. Use invented data only.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 [P] Create the fees package with its import rules in fees/__init__.py and backend/.importlinter [Principle VI]
- [X] T002 [P] Generate types in frontend/package.json, frontend/src/api/fees.d.ts and frontend/src/api/client.ts

**Checkpoint**: The checks pass with all 34 operations listed as unbuilt.

## Phase 2: Foundational (Blocking Prerequisites)

**CRITICAL**: No user story work starts before this phase is complete.

- [X] T003 [P] Write tests for money, percentages, allocation, late fees and amounts in words in backend/tests/unit/test_fee_rules.py [FR-010, FR-014, FR-022, R1, R9]
- [X] T004 [P] Write tests that direct database writes cannot change, delete, double or cross-link accounting rows, or decide one's own request, in backend/tests/isolation/test_fee_tables.py [FR-009, FR-013, FR-015, R2, R7]
- [X] T005 [P] Write a random test of thousands of steps against a second calculation in backend/tests/integration/test_fee_ledger.py [FR-014, SC-003]
- [X] T006 [P] Extend the upgrade test and the two isolation tests with fees in backend/tests/integration/test_permission_upgrade.py, backend/tests/factories.py and backend/tests/isolation/ [FR-027, FR-028, SC-005]
- [X] T007 Define the 16 tables in fees/models.py and backend/src/erp/core/models.py, and create them in backend/migrations/versions/0014_fees.py [data-model.md]
- [X] T008 Add the seven permissions in backend/src/erp/modules/access/catalogue.py and backend/migrations/versions/0015_fee_permissions.py [FR-024, FR-028, R12]
- [X] T009 [P] Implement the pure rules in fees/rules.py [FR-010, FR-014, FR-022]
- [X] T010 Implement entries, allocations and their checks in fees/ledger.py, the only file that writes them [FR-013, FR-014, R2, R3]
- [X] T011 Publish what fees need in students/public.py, and answer academic setup in fees/registration.py [plan.md]
- [X] T012 [P] Add audit actions, hidden values, error codes and texts in backend/src/erp/modules/audit/public.py, backend/src/erp/core/request_context.py and backend/locales/en/errors.json [FR-025, FR-026]

**Checkpoint**: Foundational tests and all earlier tests pass.

## Phase 3: User Story 1 - Set up the fees of a year (Priority: P1)

- [X] T013 [P] [US1] Write tests for heads, instalments, amounts, copying and changes after charging in backend/tests/integration/test_fee_setup.py [1.1 to 1.5, FR-001, FR-002, FR-003]
- [X] T014 [US1] Implement setup in fees/setup.py and its operations in fees/schemas.py and fees/routes_setup.py [FR-001 to FR-003]
- [X] T015 [US1] Build frontend/src/features/fees/FeeSetup.tsx [1.1 to 1.4]

**Checkpoint**: Quickstart scenario 1 works.

## Phase 4: User Story 2 - Charge students (Priority: P1)

- [X] T016 [P] [US2] Write tests for preview, repeats, late joiners, class changes and optional fees in backend/tests/integration/test_fee_charging.py [2.1 to 2.5, FR-004, FR-005, FR-006]
- [X] T017 [US2] Implement fees/charging.py and its operations in fees/routes_charging.py [FR-004 to FR-006, R8]
- [X] T018 [US2] Build frontend/src/features/fees/ChargePage.tsx [2.1 to 2.5]

**Checkpoint**: Quickstart scenario 2 works.

## Phase 5: User Story 3 - Collect and give a receipt (Priority: P1)

- [X] T019 [P] [US3] Write tests for partial, exact and extra payments, families, repeats, simultaneous collectors and unbroken numbers in backend/tests/integration/test_fee_collecting.py [3.1 to 3.7, FR-007 to FR-012, SC-004, R4, R5, R6]
- [X] T020 [US3] Implement fees/collecting.py and its operations in fees/routes_collecting.py [FR-007 to FR-012]
- [X] T021 [US3] Build frontend/src/features/fees/AccountPage.tsx, frontend/src/features/fees/CollectForm.tsx and frontend/src/features/fees/ReceiptPage.tsx for printing [3.1 to 3.7, SC-001]

**Checkpoint**: Quickstart scenario 3 works.

## Phase 6: User Story 4 - See who owes what (Priority: P1)

- [X] T022 [P] [US4] Write tests for accounts, the overdue list and who sees nothing in backend/tests/integration/test_fee_accounts.py [4.1 to 4.4, FR-018, FR-023, FR-025]
- [X] T023 [US4] Implement fees/accounts.py and fees/following_up.py with their operations [FR-018, R3]
- [X] T024 [US4] Build frontend/src/features/fees/OverduePage.tsx, frontend/src/features/fees/FeesPage.tsx and the link on the student page [4.1 to 4.4]

**Checkpoint**: Quickstart scenario 4 works.

## Phase 7: User Story 5 - Give concessions (Priority: P2)

- [X] T025 [P] [US5] Write tests for concessions, later charges, paid instalments and approval in backend/tests/integration/test_fee_requests.py [5.1 to 5.3, FR-015, R7]
- [X] T026 [US5] Implement asking and deciding in fees/requests.py and fees/routes_requests.py [FR-015]
- [X] T027 [US5] Build frontend/src/features/fees/RequestsPage.tsx and frontend/src/features/fees/AskForm.tsx [5.1 to 5.3]

**Checkpoint**: Quickstart scenario 5 works.

## Phase 8: User Story 6 - Correct mistakes and return money (Priority: P2)

- [X] T028 [P] [US6] Write tests for reversals, returned cheques and refunds in backend/tests/integration/test_fee_requests.py [6.1 to 6.4, FR-013, FR-016, FR-017]
- [X] T029 [US6] Implement reversals, refunds and cheque results in fees/requests.py and fees/collecting.py [FR-013, FR-016, FR-017]
- [X] T030 [US6] Add them to frontend/src/features/fees/AskForm.tsx and frontend/src/features/fees/AccountPage.tsx [6.1 to 6.4]

**Checkpoint**: Quickstart scenario 6 works. Schools can now use the feature.

## Phase 9: User Story 7 - Close the day and report (Priority: P2)

- [X] T031 [P] [US7] Write tests for closing, closed days, and reports against the receipts in backend/tests/integration/test_fee_day_and_reports.py [7.1 to 7.4, FR-019, FR-020, FR-021, R10]
- [X] T032 [US7] Implement fees/closing.py and fees/reports.py with their operations [FR-019 to FR-021]
- [X] T033 [US7] Build frontend/src/features/fees/MyDay.tsx and frontend/src/features/fees/ReportPage.tsx [7.1 to 7.4]

**Checkpoint**: Quickstart scenario 7 works.

## Phase 10: User Story 8 - Add late fees (Priority: P3)

- [X] T034 [P] [US8] Write tests for suggested, charged and left out late fees in backend/tests/integration/test_fee_late.py [8.1 to 8.3, FR-022, R9]
- [X] T035 [US8] Implement late fees in fees/ledger.py and fees/collecting.py, and show them in frontend/src/features/fees/CollectForm.tsx [FR-022]

**Checkpoint**: Quickstart scenario 8 works, and no operation is unbuilt.

## Phase 11: Polish & Cross-Cutting Concerns

- [X] T036 [P] Time five years of 5,000 students in backend/tests/load/fee_timing.py, and solve the whole-school overdue list [SC-002, SC-007, R3]
- [X] T037 [P] Test events, hidden values and closed places for every operation in backend/tests/integration/test_fee_privacy.py [FR-025, FR-026, SC-006]
- [X] T038 Write the browser journey in e2e/tests/fees.spec.ts and check the screens in e2e/tests/accessibility.spec.ts [FR-029, SC-008]
- [X] T039 Review security, accessibility and validation in specs/005-fees/reviews/ [Principle III, IX]
- [X] T040 [P] Add fees to README.md and e2e/demo/demo.spec.ts

**Checkpoint**: All checks pass.

## Dependencies & Execution Order

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T002 | Now |
| Foundational | T003-T012 | Setup |
| US1 | T013-T015 | Foundational |
| US2 | T016-T018 | US1 |
| US3 | T019-T021 | US2 |
| US4 | T022-T024 | US3 |
| US5 | T025-T027 | US3 |
| US6 | T028-T030 | US5 |
| US7 | T031-T033 | US3 and US6 |
| US8 | T034-T035 | US3 |
| Polish | T036-T040 | All stories |

## Implementation Strategy

The first five phases can be shown. Schools must not use the feature before US6, because mistakes could not be corrected.

## Where built files differ from this list

| Task | Built in |
|---|---|
| T016 | backend/tests/integration/test_fee_setup.py |
| T017, T020, T023, T026 | fees/routes_setup.py, fees/routes_accounts.py and fees/routes_reports.py |
| T022, T034 | backend/tests/integration/test_fee_day_and_reports.py |
| T036 | Also backend/migrations/versions/0016_fee_indexes.py |

## Outside this task list

- A trial with an accountant (SC-001, SC-002), and the fee sheets of two or three schools.
- The two release gates of [plan.md](plan.md): advice from an accountant, and a restored backup.
