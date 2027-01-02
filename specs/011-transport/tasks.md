# Tasks: Transport

Input: [plan.md](plan.md), [spec.md](spec.md), [data-model.md](data-model.md), [contracts/](contracts/)

## Phase 1: Setup

- [ ] T001 Tables and database rules in backend/migrations/versions/0034_transport.py and modules/transport/models.py
- [ ] T002 Permissions and roles in backend/migrations/versions/0035_transport_permissions.py and access/catalogue.py
- [ ] T003 Module boundaries, audit actions, table list and error texts

## Phase 2: Earlier features

- [ ] T004 Fees: heads managed by transport, and public charging and reversal requests in modules/fees/
- [ ] T005 Staff records public list in modules/hr/public.py
- [ ] T006 Tracking adapter and invented provider in backend/src/erp/adapters/tracking/

## Phase 3: Vehicles and crew (US1)

- [ ] T007 [US1] Settings, vehicles, crew, papers and the nightly due job in modules/transport/
- [ ] T008 [US1] Tests in backend/tests/integration/test_transport_fleet.py

## Phase 4: Routes and students (US2)

- [ ] T009 [US2] Routes, stops, allocations, seats and the family view in modules/transport/
- [ ] T010 [US2] Tests in backend/tests/integration/test_transport_routes.py

## Phase 5: Money (US3)

- [ ] T011 [US3] Amounts, charging, reversal requests and mismatches in modules/transport/charges.py
- [ ] T012 [US3] Tests in backend/tests/integration/test_transport_charges.py

## Phase 6: Trips and trouble (US4, US5)

- [ ] T013 [US4] Trips, marks and closing in modules/transport/trips.py
- [ ] T014 [US4] "Did not board" notice and route audience in modules/communication/
- [ ] T015 [US5] Safety events in modules/transport/
- [ ] T016 [US4] Tests in backend/tests/integration/test_transport_trips.py

## Phase 7: Vehicles' upkeep and places (US6, US7)

- [ ] T017 [US6] Maintenance
- [ ] T018 [US7] Devices and last position
- [ ] T019 Isolation and contract checks in backend/tests/isolation and tests/contract

## Phase 8: Screens

- [ ] T020 Office and accounts screens in frontend/src/features/transport/
- [ ] T021 Attendant's and family screens

## Phase 9: Finish

- [ ] T022 Browser journey with accessibility checks in e2e/tests/transport.spec.ts
- [ ] T023 Reviews, README and demonstration data
- [ ] T024 Full check, all browser tests, reviews/validation.md

## Order

Phases 1 and 2 first. Phase 3 before 4; 5 to 7 need 4; screens after the server; 9 last.
