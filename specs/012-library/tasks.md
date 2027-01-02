# Tasks: Library

Input: [plan.md](plan.md), [spec.md](spec.md), [data-model.md](data-model.md), [contracts/](contracts/)

## Phase 1: Setup

- [X] T001 Tables and database rules in backend/migrations/versions/0036_library.py and modules/library/models.py
- [X] T002 Permissions and roles in backend/migrations/versions/0037_library_permissions.py and access/catalogue.py
- [X] T003 Module boundaries, audit actions and error texts

## Phase 2: Earlier features

- [X] T004 Fees: heads managed by one feature each, a single fine and its reversal, in modules/fees/
- [X] T005 Public borrower lookups in modules/students/ and modules/hr/public.py

## Phase 3: Catalogue (US1)

- [X] T006 [US1] Settings, titles, copies, labels and import in modules/library/catalogue.py
- [X] T007 [US1] Tests in backend/tests/integration/test_library_catalogue.py

## Phase 4: Desk (US2, US3)

- [X] T008 [US2] Loans, returns, renewals, corrections and leavers in modules/library/lending.py
- [X] T009 [US3] Fines, lost and damaged, waivers in modules/library/fines.py
- [X] T010 [US2] Tests in backend/tests/integration/test_library_lending.py

## Phase 5: Queue and people (US4)

- [X] T011 [US4] Reservations and the daily job in modules/library/lending.py
- [X] T012 [US4] Due, overdue and ready messages in modules/communication/
- [X] T013 [US4] Staff and family views
- [X] T014 [US4] Tests in backend/tests/integration/test_library_family.py

## Phase 6: Stock, reports, digital (US5)

- [X] T015 [US5] Stock checks, report and digital items
- [X] T016 [US5] Tests, isolation and contract checks

## Phase 7: Screens

- [ ] T017 Desk, catalogue and setup screens in frontend/src/features/library/
- [ ] T018 Staff and family screens

## Phase 8: Finish

- [ ] T019 Browser journey with accessibility checks in e2e/tests/library.spec.ts
- [ ] T020 README and demonstration data
- [ ] T021 Full check, all browser tests, reviews/validation.md

## Order

Phases 1 and 2 first. Phase 3 before 4; 5 and 6 need 4; screens after the server; 8 last.
