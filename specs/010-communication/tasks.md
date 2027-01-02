# Tasks: Communication

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

Paths are under `backend/src/erp`, `backend/tests` and `frontend/src`. **[P]**: can be done beside others.
**[US1]** to **[US5]**: the story served. Tests are written with each story.

## Phase 1: Foundation

- [x] T001 Tables of data-model.md in modules/communication/models.py and backend/migrations/versions/0032_communication.py, with row security and database locks
- [x] T002 Permissions and roles in backend/migrations/versions/0033_communication_permissions.py; audit actions; module boundaries in backend/.importlinter

## Phase 2: Story 1, circulars (P1)

- [x] T003 [US1] Tests in backend/tests/integration/test_comm_circulars.py
- [x] T004 [US1] Guardians of sections and students in modules/students/public.py; portal access in modules/portal/public.py
- [x] T005 [US1] Who may send and read in modules/communication/reach.py; who receives in audience.py
- [x] T006 [US1] Write, approve, send, withdraw, files and answers in circulars.py and routes
- [ ] T007 [US1] Screens for staff and families in frontend/src/features/communication/

## Phase 3: Stories 1 and 5, delivery by email (P1)

- [x] T008 [US5] Tests in backend/tests/integration/test_comm_delivery.py: never twice, preferences, quiet hours, failures
- [x] T009 [US5] Delivery jobs, preferences and records in delivery.py; written email in adapters/email.py
- [ ] T010 [US5] Screens: who was reached, what I receive, settings

## Phase 4: Story 2, emergency alerts (P1)

- [x] T011 [US2] Tests in backend/tests/integration/test_comm_delivery.py
- [ ] T012 [US2] Permission, identity confirmation, first in the queue, unreached with phones; screen

## Phase 5: Story 3, automatic notices (P1)

- [x] T013 [US3] Tests in backend/tests/integration/test_comm_automatic.py
- [x] T014 [US3] core/events.py; attendance, exams, leave and admissions report events; fees due and overdue
- [ ] T015 [US3] Rules, checks at sending time and nightly fee job in automatic.py; screen

## Phase 6: Story 4, conversations (P2)

- [x] T016 [US4] Tests in backend/tests/integration/test_comm_threads.py
- [ ] T017 [US4] threads.py and routes; screens for families, teachers and leaders

## Phase 7: Story 5, SMS and WhatsApp (P2)

- [x] T018 [US5] Tests in backend/tests/integration/test_comm_delivery.py
- [ ] T019 [US5] adapters/messaging/base.py and invented.py; accounts, test message, monthly limit; screen

## Phase 8: Finishing

- [ ] T020 Contract and isolation tests for all 43 operations and the new tables
- [ ] T021 [P] Browser journeys with accessibility checks in e2e/tests/communication.spec.ts
- [ ] T022 [P] Speed with 2,000 guardians in backend/tests/load/comm_timing.py
- [ ] T023 Reviews in specs/010-communication/reviews/, README and demonstration data
- [ ] T024 Full check and record in reviews/validation.md

## Order

Phase 1 first. Phase 3 needs 2; phases 4 to 7 need 3. Phase 8 last.
**First useful result**: circulars in the portal and by email (phases 1 to 3).
