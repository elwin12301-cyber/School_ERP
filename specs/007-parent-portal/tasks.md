# Tasks: Parent Portal and Online Payment

**Input**: Design documents from `/specs/007-parent-portal/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US8]**: the user story served. Names in brackets at the end are what the task covers
- `portal/`, `payments/`, `fees/`, `exams/`, `attendance/`, `students/`, `identity/` and `access/` mean the folders in
  `backend/src/erp/modules/`

Every operation must match its contract and permission, record its audit event, refuse suspended places where it changes
something, and have a case in the two isolation tests. Use invented data and the invented provider only.

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 [P] Try PDF files with Indian scripts on Python 3.14, and record the result in specs/007-parent-portal/research.md [R5]
- [x] T002 Add WeasyPrint and fonts in backend/pyproject.toml, backend/uv.lock and backend/Dockerfile, and make files in backend/src/erp/adapters/pdf.py [R5]
- [x] T003 [P] Create both packages with their import rules in portal/__init__.py, payments/__init__.py and backend/.importlinter [Principle VI]
- [x] T004 [P] Generate types in frontend/package.json, frontend/src/api/portal.d.ts and frontend/src/api/client.ts

**Checkpoint**: The checks pass with all 42 operations listed as unbuilt.

## Phase 2: Foundational (Blocking Prerequisites)

**CRITICAL**: No user story work starts before this phase is complete.

- [x] T005 [P] Write tests that direct database writes cannot give a guardian a role, change the kind of an account, enter a provider's payment twice, change a confirmed payment or cross-link rows in backend/tests/isolation/test_portal_tables.py [FR-005, FR-019, FR-032]
- [x] T006 [P] Extend the upgrade test, the contract test and the two isolation tests in backend/tests/integration/test_permission_upgrade.py, backend/tests/contract/test_contract.py, backend/tests/factories.py and backend/tests/isolation/ [FR-032, FR-033, SC-004]
- [x] T007 Define tables in portal/models.py, payments/models.py, attendance/models.py, exams/models.py, identity/models.py and fees/models.py, and create them in backend/migrations/versions/0019_portal.py and 0020_payments.py [data-model.md]
- [x] T008 Add the four permissions in access/catalogue.py and backend/migrations/versions/0021_portal_permissions.py [FR-030, FR-033]
- [x] T009 Add the access rules guardian and provider, and background work without a person, in backend/src/erp/core/request_context.py [FR-005, R1, R12]
- [x] T010 [P] Leave guardians out of staff lists and refuse them roles in identity/users.py, identity/accounts.py and access/public.py [FR-005, R1]
- [x] T011 [P] Add audit actions, hidden values, error codes and texts in backend/src/erp/modules/audit/public.py and backend/locales/en/errors.json [FR-031]

**Checkpoint**: Foundational tests and all earlier tests pass.

## Phase 3: User Story 1 - Give guardians access (Priority: P1)

- [x] T012 [P] [US1] Write tests for giving, withdrawing, sections, restricted notes, letters, digits, limits, forgotten passwords and the notice in backend/tests/integration/test_portal_access.py [1.1 to 1.6, FR-001 to FR-006, FR-034, R2, R3, R16]
- [x] T013 [US1] Publish guardian links and a child's basic facts in students/public.py, and check access in portal/reach.py [FR-001, FR-006, R3]
- [x] T014 [US1] Implement portal/giving.py, portal/letters.py and portal/notices.py with their operations in portal/schemas.py and portal/routes_access.py [FR-001 to FR-004, FR-034]
- [x] T015 [US1] Build frontend/src/features/portal-access/ with access of a student and a section, letters and the notice, and frontend/src/features/family/LetterPage.tsx [1.1 to 1.6, SC-001]

**Checkpoint**: Quickstart scenario 1 works.

## Phase 4: User Story 2 - See how my child is doing (Priority: P1)

- [x] T016 [P] [US2] Write tests for children, attendance, released and unreleased results, corrected cards, papers, files and the exact fields of every answer in backend/tests/integration/test_portal_family.py [2.1 to 2.6, FR-008 to FR-011, R4]
- [x] T017 [US2] Answer families in attendance/public.py and exams/public.py, and implement exams/releases.py [FR-008 to FR-011, R3, R4]
- [x] T018 [US2] Implement portal/family.py with its operations in portal/routes_family.py [FR-008 to FR-011]
- [x] T019 [US2] Build the family pages in frontend/src/features/family/ and the release time in frontend/src/features/exams/PreviewPage.tsx [2.1 to 2.6]

**Checkpoint**: Quickstart scenario 2 works.

## Phase 5: User Story 3 - See fees and receipts (Priority: P1)

- [x] T020 [P] [US3] Write tests for dues, receipts, files, fee access turned off and dues that hide nothing in backend/tests/integration/test_portal_fees.py [3.1 to 3.4, FR-011, FR-012]
- [x] T021 [US3] Answer families in fees/public.py and implement the views in portal/money.py [FR-008, FR-011, FR-012]
- [x] T022 [US3] Build frontend/src/features/family/FeesPage.tsx and frontend/src/features/family/ReceiptPage.tsx [3.1 to 3.4]

**Checkpoint**: Quickstart scenario 3 works. The portal is useful without payment.

## Phase 6: User Story 5, first part - Connect the payment account (Priority: P1)

- [x] T023 [P] [US5] Write tests for Razorpay's signatures, orders, refunds and settlements against recorded examples in backend/tests/unit/test_razorpay.py [FR-018, FR-019, R6, R7]
- [x] T024 [P] [US5] Write tests for connecting, wrong and test keys, secrets, and turning payment on in backend/tests/integration/test_payment_setup.py [5.1, 5.2, 5.5, FR-015, FR-027, FR-029, SC-005]
- [x] T025 [US5] Implement the adapter in backend/src/erp/adapters/payments/base.py, razorpay.py and invented.py [FR-028, R6, R14]
- [x] T026 [US5] Implement payments/setup.py with its operations in payments/schemas.py and payments/routes_staff.py [FR-015, FR-027, FR-029]
- [x] T027 [US5] Build frontend/src/features/payments/PaymentSetupPage.tsx [5.1, 5.2, 5.5]

**Checkpoint**: The first part of quickstart scenario 5 works.

## Phase 7: User Story 4 - Pay fees online (Priority: P1)

- [x] T028 [P] [US4] Write tests for amounts, part payments, repeated, late, false and wrongly ordered messages, two workers at once, lost connections, changed dues and random accounts in backend/tests/integration/test_online_payments.py [4.1 to 4.8, FR-016 to FR-023, SC-003]
- [x] T029 [US4] Enter provider money in fees/online.py and fees/ledger.py, with entries without a person [FR-021, R8]
- [x] T030 [US4] Implement payments/attempts.py, payments/confirming.py, payments/messages.py and payments/jobs.py with their operations in payments/routes_provider.py [FR-016 to FR-020, R7, R12]
- [x] T031 [US4] Build frontend/src/features/family/PayPage.tsx and frontend/src/features/family/PaymentPage.tsx, and allow a form to the provider on that page only in infra/proxy/Caddyfile [4.1 to 4.8, FR-022, R11]

**Checkpoint**: Quickstart scenario 4 works.

## Phase 8: User Story 5, second part - Check the money (Priority: P1)

- [x] T032 [P] [US5] Write tests for settlements, missing, different and unknown lines in backend/tests/integration/test_settlements.py [5.3, 5.4, FR-024, R10]
- [x] T033 [US5] Implement payments/settlements.py and payments/problems.py with their operations [FR-024]
- [x] T034 [US5] Build frontend/src/features/payments/OnlinePaymentsPage.tsx and frontend/src/features/payments/SettlementsPage.tsx [5.3, 5.4]

**Checkpoint**: Quickstart scenario 5 works.

## Phase 9: User Story 7 - Return an online payment (Priority: P2)

- [x] T035 [P] [US7] Write tests for two people, limits, refusal by the provider, chargebacks and partial amounts in backend/tests/integration/test_online_refunds.py [7.1 to 7.3, FR-025, FR-026, R9]
- [x] T036 [US7] Implement payments/refunds.py, and refunds of one payment in fees/requests.py and fees/ledger.py [FR-025, FR-026]
- [x] T037 [US7] Offer the refund of an online payment in frontend/src/features/fees/ [7.1, 7.2]

**Checkpoint**: Quickstart scenario 7 works. Schools could now take payments, after the release gates.

## Phase 10: User Story 6 - Ask for leave (Priority: P2)

- [x] T038 [P] [US6] Write tests for asking, accepting, refusing and withdrawing in backend/tests/integration/test_leave_requests.py [6.1 to 6.4, FR-013, R15]
- [x] T039 [US6] Implement attendance/requests.py with its operations [FR-013]
- [x] T040 [US6] Build frontend/src/features/family/LeavePage.tsx and frontend/src/features/attendance/LeaveRequestsPage.tsx [6.1 to 6.4]

**Checkpoint**: Quickstart scenario 6 works.

## Phase 11: User Story 8 - Follow portal use (Priority: P3)

- [x] T041 [US8] Show states and counts, and make new letters for those who wait, in frontend/src/features/portal-access/SectionAccessPage.tsx, with tests in backend/tests/integration/test_portal_access.py [8.1, 8.2]

**Checkpoint**: Quickstart scenario 8 works, and no operation is unbuilt.

## Phase 12: Polish & Cross-Cutting Concerns

- [ ] T042 [P] Test events, hidden values and closed places for every operation in backend/tests/integration/test_portal_privacy.py [FR-031, SC-005, SC-006]
- [ ] T043 [P] Time 1,000 guardians in 10 minutes in backend/tests/load/portal_timing.py [SC-007, SC-009, R17]
- [ ] T044 Write the browser journeys in e2e/tests/portal.spec.ts and e2e/tests/payments.spec.ts, and check the screens in e2e/tests/accessibility.spec.ts [FR-035, SC-001, SC-002, SC-008]
- [ ] T045 Try payment, refund and settlement with Razorpay's test mode, and record it in specs/007-parent-portal/reviews/validation.md. Needs a test account of the project owner [R6, R11]
- [ ] T046 Review security, accessibility and validation in specs/007-parent-portal/reviews/ [FR-014, FR-036, Principle III, V, IX]
- [ ] T047 [P] Add the portal to README.md and e2e/demo/demo.spec.ts

**Checkpoint**: All checks pass.

## Dependencies & Execution Order

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T004 | Now |
| Foundational | T005-T011 | Setup |
| US1 | T012-T015 | Foundational |
| US2 | T016-T019 | US1 |
| US3 | T020-T022 | US1 |
| US5, first part | T023-T027 | Foundational |
| US4 | T028-T031 | US3 and US5, first part |
| US5, second part | T032-T034 | US4 |
| US7 | T035-T037 | US4 |
| US6 | T038-T040 | US1 |
| US8 | T041 | US1 |
| Polish | T042-T047 | All stories. T045 also needs the test account |

Parallel example: after US1, results (exams/public.py), fees (fees/public.py) and leave (attendance/requests.py) touch
different files.

## Implementation Strategy

US1 to US3 are the first useful release: a portal without payment. Schools must not take online payments before US7.

## Outside this task list

- Trials with parents, a screen reader and real phones.
- The five release gates of [plan.md](plan.md).
