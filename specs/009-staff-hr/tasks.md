# Tasks: Staff and Human Resources

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

Paths are under `backend/src/erp`, `backend/tests` and `frontend/src`. **[P]**: can be done beside others.
**[US1]** to **[US6]**: the story served. Tests are written with each story.

## Phase 1: Foundation

- [x] T001 Tables of data-model.md in backend/src/erp/modules/hr/models.py and backend/migrations/versions/0029_staff.py, with row security and locks
- [x] T002 Permissions and standard roles in backend/migrations/versions/0030_staff_permissions.py; audit actions; module boundaries in backend/.importlinter
- [x] T003 Who may see whom in backend/src/erp/modules/hr/reach.py and settings in modules/hr/settings.py

## Phase 2: Story 1, records (P1)

- [x] T004 [US1] Tests in backend/tests/integration/test_hr_records.py [1.1-1.4, SC-003]
- [x] T005 [US1] Records, accounts, corrections and documents in modules/hr/records.py and routes_records.py [FR-001 to FR-004]
- [x] T006 [US1] Screens: staff list, one record, my record, settings in frontend/src/features/hr/ [FR-019, FR-020]

## Phase 3: Story 2, leave (P1)

- [x] T007 [US2] Tests in backend/tests/integration/test_hr_leave.py [2.1-2.5, SC-001]
- [x] T008 [US2] Holidays in modules/attendance/public.py, teaching in modules/academics/public.py; modules/hr/leave.py and routes_leave.py [FR-005 to FR-008]
- [x] T009 [US2] Screens: my leave, approve, who is away, leave types

## Phase 4: Story 3, attendance (P1)

- [x] T010 [US3] Tests in backend/tests/integration/test_hr_attendance.py [3.1-3.3]
- [x] T011 [US3] modules/hr/attendance.py and routes_attendance.py [FR-008, FR-009]
- [x] T012 [US3] Screens: day, month, changes, my attendance

## Phase 5: Story 4, salaries (P2)

- [ ] T013 [P] [US4] Sums done by hand in backend/tests/unit/test_hr_calculation.py [SC-004]
- [ ] T014 [US4] modules/hr/calculation.py [FR-010, FR-011, FR-021, research R3]
- [ ] T015 [US4] Tests in backend/tests/integration/test_hr_payroll.py [4.1-4.5]
- [ ] T016 [US4] modules/hr/payroll.py and routes_payroll.py, slips as PDF, bank file [FR-012 to FR-014, R5, R6, R10]
- [ ] T017 [US4] Screens: parts, rates, salary of a person, month, my slips

## Phase 6: Story 5, leaving (P2)

- [ ] T018 [US5] Tests in backend/tests/integration/test_hr_leaving.py [5.1-5.4, SC-005]
- [ ] T019 [US5] Ending an account in modules/identity/public.py; modules/hr/leaving.py and routes_leaving.py, letters as PDF [FR-015, FR-016, R8]
- [ ] T020 [US5] Screens: last day and letters

## Phase 7: Story 6, reports (P3)

- [ ] T021 [US6] Tests in backend/tests/integration/test_hr_reports.py [6.1, 6.2]
- [ ] T022 [US6] modules/hr/reports.py and routes_reports.py, and the report screen

## Phase 8: All stories

- [ ] T023 Isolation and contract cases for every operation in backend/tests/factories.py and tests/isolation/ [FR-017]
- [ ] T024 [P] Browser journeys with accessibility checks in e2e/tests/hr.spec.ts [SC-001, SC-006]
- [ ] T025 [P] Speed script in backend/tests/load/hr_timing.py [SC-002, SC-007]
- [ ] T026 README, demonstration data, reviews in specs/009-staff-hr/reviews/
- [ ] T027 Run every check and the browser tests, and record them in reviews/validation.md

## Dependencies and order

Phase 1, then 2. Stories 2 and 3 need 2. Story 4 needs 2 and 3. Stories 5 and 6 need 2. Phase 8 is last, though
isolation cases are added with each story. Stories 1 to 3 are usable without salaries.
