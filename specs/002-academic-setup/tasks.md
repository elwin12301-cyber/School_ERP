# Tasks: Academic Setup

**Input**: Design documents from `/specs/002-academic-setup/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution. In each story, write the tests first and confirm
that they fail before implementing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US5]**: the user story served
- Names in brackets at the end are the requirements, scenarios, success criteria or research decisions
  covered. "4.2" means Story 4, scenario 2. "EC" means an edge case
- Names such as `listClasses` are operation IDs in [openapi.yaml](contracts/openapi.yaml)
- `academics/` means `backend/src/erp/modules/academics/`

Every operation must match its contract and permission, record its audit action from
[data-model.md](data-model.md), refuse closed years and suspended places where it changes something, and
have a case in the two isolation tests (T008, T009).

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: The existing project accepts a second feature.

- [X] T001 Make the contract test read the contract files of all features, refuse duplicate operations, and list unbuilt operations explicitly so that the list must shrink to empty, in backend/tests/contract/test_contract.py [R9]
- [X] T002 [P] Create the academics package and allow it to use only the published interfaces of access, identity, organizations and audit, with no module using it, in academics/__init__.py and backend/.importlinter [Principle VI]
- [X] T003 [P] Generate types from this feature's contract and add them to the web API client in frontend/package.json, frontend/src/api/academics.d.ts and frontend/src/api/client.ts [R9]

**Checkpoint**: `scripts/check.ps1` passes with all 42 operations listed as unbuilt.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Tables, permissions and shared rules used by every story.

**CRITICAL**: No user story work starts before this phase is complete.

### Tests

- [X] T004 [P] Write tests that direct database writes cannot overlap years, terms or class teachers, create two current years, or join items of different schools, in backend/tests/isolation/test_academic_tables.py [FR-003, FR-004, FR-011, FR-015, R3]
- [X] T005 [P] Write a migration test on a database that already has customers and a custom role: standard roles gain exactly the permissions in contracts/permissions.md, custom roles do not change, and forced row security is back on, in backend/tests/integration/test_permission_upgrade.py [FR-024, R6]
- [X] T006 [P] Write tests for date limits, overlaps, gaps between terms and allowed status changes in backend/tests/unit/test_academic_rules.py [FR-001, FR-003, FR-004, EC]
- [X] T007 [P] Write tests that a campus role sees the school's shared setup but cannot change it, and that `academic.manage` at a campus has no effect, in backend/tests/unit/test_access_policy.py [FR-002, FR-023]
- [X] T008 [P] Add two customers' academic data and a case for each operation to backend/tests/factories.py and backend/tests/isolation/test_all_operations.py, growing with each story [FR-023, SC-003]
- [X] T009 [P] Add cases for the wrong school and the wrong campus to backend/tests/isolation/test_school_and_campus_scope.py, growing with each story [2.4, FR-023, SC-003]

### Implementation

- [X] T010 Define the 11 tables in academics/models.py and register them in backend/src/erp/core/models.py [FR-002, FR-006]
- [X] T011 Create the tables, same-school references, overlap rules, grants and row security in backend/migrations/versions/0007_academics.py [FR-003, FR-004, FR-011, FR-015, R3]
- [X] T012 Add the six permissions and standard role changes to backend/src/erp/modules/access/catalogue.py, and update existing customers' roles in backend/migrations/versions/0008_academic_permissions.py [FR-023, FR-024, R6, R7]
- [X] T013 Add lookups for "holds this permission anywhere in the school" and "active staff whose roles cover this campus", and name the missing permissions when a role cannot be assigned, in backend/src/erp/modules/access/policy.py and backend/src/erp/modules/access/public.py [FR-016, FR-023]
- [X] T014 [P] Publish the organization's time zone in backend/src/erp/modules/organizations/public.py [FR-018]
- [X] T015 [P] Add the audit actions with their allowed fields in backend/src/erp/modules/audit/public.py [FR-025]
- [X] T016 [P] Add the new error codes, their English text and the "in use" answer for refused deletions in backend/src/erp/core/request_context.py and backend/locales/en/errors.json [FR-021]
- [X] T017 [P] Implement date, term and status rules without database access in academics/rules.py [FR-003, FR-004]
- [X] T018 Implement visible schools, the locked open year, the version check and the check for suspended or inactive places in academics/scope.py [FR-005, FR-023, R4, EC]
- [X] T019 [P] Add readable names for the new permissions and audit actions in frontend/src/features/roles/RoleEditor.tsx, frontend/src/features/audit/actions.ts and frontend/src/locales/en/common.json [FR-025, FR-026]
- [X] T020 [P] Create the shared form behaviour for 409 `changed`: show the newer values and keep what was typed, in frontend/src/components/ChangedNotice.tsx [R4, EC]

**Checkpoint**: Foundational tests pass, and feature 001's tests still pass.

## Phase 3: User Story 1 - Set up the academic year (Priority: P1)

**Goal**: A school has a current academic year with terms.

**Independent Test**: Create a year with two terms, make it current, and confirm that staff see it as the
current year.

### Tests for User Story 1

- [X] T021 [P] [US1] Write tests for creating, changing and deleting years and terms, and for messages that name the overlapping item, in backend/tests/integration/test_academic_years.py [1.1, 1.2, FR-001, FR-003]
- [X] T022 [P] [US1] Write tests for making a year current, confirming which year closes, going back after a mistake, and two simultaneous requests, in backend/tests/integration/test_academic_year_status.py [1.3, FR-004, R2, EC]
- [X] T023 [P] [US1] Write a test that runs every changing operation against a closed year and compares its full contents before and after, growing with each story, and tests for reopening with a reason, in backend/tests/integration/test_academic_closed_years.py [1.4, 1.5, FR-005, SC-005]

### Implementation for User Story 1

- [X] T024 [US1] Implement years, terms, current term, the "year has ended" flag and progress in academics/years.py [1.1, 1.2, FR-001, FR-003, EC]
- [X] T025 [US1] Implement making current, reopening and closing under the year lock in academics/years.py [1.3, 1.5, FR-004, FR-005]
- [X] T026 [US1] Create `listAcademicYears`, `createAcademicYear`, `getAcademicYear`, `updateAcademicYear`, `deleteAcademicYear`, `getYearProgress`, `makeYearCurrent`, `reopenAcademicYear` and `closeAcademicYear` in academics/schemas.py and academics/routes_years.py, and register them in backend/src/erp/main.py [FR-001, FR-004, FR-005]
- [X] T027 [US1] Create the Academic setup page with school and year choosers, remaining steps and the reminder, in frontend/src/features/academics/SetupPage.tsx, with its route in frontend/src/app/App.tsx and link in frontend/src/app/Navigation.tsx [1.1, EC]
- [X] T028 [P] [US1] Create the year screen with dates, terms, make current and reopen in frontend/src/features/academics/YearPage.tsx [1.1-1.5]

**Checkpoint**: Story 1 works alone.

## Phase 4: User Story 2 - Set up classes and sections (Priority: P1)

**Goal**: The school's classes exist under their boards, with sections at each campus.

**Independent Test**: From an empty school, create classes and the sections of two campuses, and confirm
that each campus shows only its own sections.

### Tests for User Story 2

- [X] T029 [P] [US2] Write tests for one and several boards, the same class name under two boards, the locked board, and adding a second board later, in backend/tests/integration/test_academic_classes.py [2.1, 2.6-2.8, FR-007, FR-009, FR-027, EC]
- [X] T030 [P] [US2] Write tests for adding several sections or none, unique names, one unnamed section, "in use" and deactivating, in backend/tests/integration/test_academic_sections.py [2.2, 2.3, 2.5, FR-010, FR-011, FR-021, EC]
- [X] T031 [P] [US2] Write tests that renaming a class or board changes planned and current years but not closed or reopened ones, and that Tamil, Hindi and Urdu names are kept, in backend/tests/integration/test_academic_names.py [FR-022, FR-026, R1]

### Implementation for User Story 2

- [X] T032 [P] [US2] Add unofficial board and class names in academics/suggestions.json [FR-008, FR-009, R10]
- [X] T033 [US2] Implement boards and classes, with names carried to open years, in academics/catalogue.py [FR-007, FR-009, FR-021, FR-022, FR-027]
- [X] T034 [US2] Implement sections, creating the class's row for the year when first needed, in academics/sections.py [FR-006, FR-010, FR-011, FR-021]
- [X] T035 [US2] Create `getAcademicSuggestions`, `listBoards`, `createBoard`, `updateBoard`, `deleteBoard`, `listClasses`, `createClasses`, `orderClasses`, `updateClass` and `deleteClass` in academics/routes_catalogue.py [FR-007, FR-009]
- [X] T036 [US2] Create `listSections`, `createSections`, `getSection`, `updateSection` and `deleteSection` in academics/routes_sections.py [FR-010]
- [X] T037 [US2] Create the classes screen with boards, the suggested list marked as unofficial, ordering without dragging, and deactivating, in frontend/src/features/academics/ClassesPage.tsx [2.1, 2.5-2.8, FR-008]
- [X] T038 [US2] Create the class screen with sections by campus and adding several at once in frontend/src/features/academics/ClassPage.tsx and frontend/src/features/academics/SectionForm.tsx [2.2, 2.3]

**Checkpoint**: Stories 1 and 2 work. A school can see its classes and sections for the year.

## Phase 5: User Story 3 - Set up subjects (Priority: P1)

**Goal**: Each class shows the subjects and combinations it teaches this year.

**Independent Test**: Create subjects, give Class 8 a compulsory and an optional subject, give Class 11 two
combinations, and confirm that each class shows the right subjects.

### Tests for User Story 3

- [X] T039 [P] [US3] Write tests for subjects, names kept in closed years, compulsory and optional subjects, classes without subjects, and removal that updates combinations, in backend/tests/integration/test_academic_subjects.py [3.1, 3.5, FR-012, FR-013, FR-022, EC]
- [X] T040 [P] [US3] Write tests that a preview saves nothing and equals the real result, and that copying to other classes changes all or none, in backend/tests/integration/test_academic_class_subjects.py [3.2, FR-013, R8]
- [X] T041 [P] [US3] Write tests that a combination belongs to one class and year and accepts only that class's subjects, in backend/tests/integration/test_academic_combinations.py [3.3, FR-014]

### Implementation for User Story 3

- [X] T042 [US3] Implement subjects in academics/catalogue.py [FR-012, FR-021, FR-022]
- [X] T043 [US3] Implement class subjects, copying and preview in academics/class_setup.py [FR-013, R8]
- [X] T044 [US3] Implement combinations in academics/class_setup.py [FR-014]
- [X] T045 [US3] Create `listSubjects`, `createSubjects`, `updateSubject`, `deleteSubject`, `listYearClasses`, `getYearClass`, `setClassSubjects`, `copyClassSubjects`, `createCombination`, `updateCombination` and `deleteCombination` in academics/routes_catalogue.py [FR-012, FR-013, FR-014]
- [X] T046 [P] [US3] Create the subjects screen in frontend/src/features/academics/SubjectsPage.tsx [3.1]
- [X] T047 [US3] Add subjects, copy with preview, and combinations to the class screen in frontend/src/features/academics/ClassSubjects.tsx, frontend/src/features/academics/Combinations.tsx and frontend/src/features/academics/ClassPage.tsx [3.1-3.3]

**Checkpoint**: Stories 1 to 3 work.

## Phase 6: User Story 4 - Assign teachers (Priority: P1)

**Goal**: Each section has a class teacher and subject teachers, and teachers see their own work.

**Independent Test**: Assign a class teacher and two subject teachers, then sign in as one of them and
confirm that only their own work is listed.

### Tests for User Story 4

- [X] T048 [P] [US4] Write tests for assigning, replacing from a date, shared subjects, ending, deleting before the start, and gaps, in backend/tests/integration/test_academic_teaching.py [4.1, 4.2, 4.6, FR-015, FR-019, EC]
- [X] T049 [P] [US4] Write tests that an assignment has no effect at once after the account, the role assignment or the role itself becomes inactive, and works again if restored, in backend/tests/integration/test_academic_teacher_access.py [4.4, 4.5, FR-016, R5]
- [X] T050 [US4] Write tests that an assignment gives no permission, and that a teacher sees only their own work, in backend/tests/integration/test_academic_teacher_access.py [4.3, FR-017, FR-018]
- [X] T051 [P] [US4] Write tests that removing a taught subject lists the affected teachers and ends their assignments in backend/tests/integration/test_academic_class_subjects.py [3.4]

### Implementation for User Story 4

- [X] T052 [US4] Implement assignments, effect on a date, gaps, assignable staff and own teaching in academics/teaching.py [FR-015, FR-016, FR-018, FR-019, R5]
- [X] T053 [US4] End affected assignments and report teachers when a subject is removed in academics/class_setup.py, and count gaps in academics/years.py [3.4, FR-019]
- [X] T054 [US4] Create `listSectionTeachers`, `assignTeacher`, `endTeacherAssignment`, `deleteTeacherAssignment`, `listAssignableStaff` and `listOwnTeaching` in academics/routes_teaching.py [FR-015, FR-018]
- [X] T055 [US4] Create the section screen with teachers, history, gaps and assigning in frontend/src/features/academics/SectionPage.tsx and frontend/src/features/academics/AssignTeacher.tsx [4.1, 4.2, 4.6]
- [X] T056 [P] [US4] Create "My teaching" in frontend/src/features/academics/MyTeaching.tsx and show it in frontend/src/app/Overview.tsx [4.3]
- [X] T057 [P] [US4] Show affected teachers before a subject is removed in frontend/src/features/academics/ClassSubjects.tsx [3.4]

**Checkpoint**: All P1 stories work. This is the first usable version.

## Phase 7: User Story 5 - Prepare the next year (Priority: P2)

**Goal**: Next year's setup is copied, not entered again.

**Independent Test**: Copy a complete year, change the copy, and confirm that the original is unchanged.

### Tests for User Story 5

- [ ] T058 [P] [US5] Write tests for each choice, counts equal to the preview, items left out with reasons, an unchanged original, a forced failure at each step, and the extra permissions for sections and teachers, in backend/tests/integration/test_academic_year_copy.py [5.1-5.4, FR-020]

### Implementation for User Story 5

- [ ] T059 [US5] Implement the copy and preview in one transaction in academics/year_copy.py [FR-020, R8, R11]
- [ ] T060 [US5] Create `copyAcademicYear` in academics/routes_years.py [FR-020]
- [ ] T061 [US5] Create the "Prepare next year" screen in frontend/src/features/academics/CopyYear.tsx [5.1, 5.3]

**Checkpoint**: All stories work.

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T062 [P] Add every new audit action to the coverage test, and confirm that the list of unbuilt operations is empty, in backend/tests/integration/test_audit_coverage.py and backend/tests/contract/test_contract.py [FR-025, SC-006]
- [ ] T063 [P] Test two people editing each kind of versioned item in backend/tests/integration/test_academic_versions.py [R4, EC]
- [ ] T064 [P] Test a change racing with the closing of its year in backend/tests/integration/test_academic_closed_years.py [FR-005, SC-005]
- [ ] T065 Write the browser journey for quickstart scenarios 1 to 5, on desktop and phone, in e2e/tests/academics.spec.ts [SC-001, SC-002, SC-007]
- [ ] T066 Add every new screen and dialog, and a keyboard-only setup of a year and class, to e2e/tests/accessibility.spec.ts [FR-026, SC-007]
- [ ] T067 [P] Time each screen's requests and a full copy, with 100 sections and 200 teachers, in backend/tests/load/academic_timing.py [SC-004, R11]
- [ ] T068 [P] Describe the feature and the effect on custom administrator roles in README.md [FR-024]
- [ ] T069 Record accessibility and security reviews in specs/002-academic-setup/reviews/accessibility.md and specs/002-academic-setup/reviews/security.md; the security review does not replace the independent one [SC-007, Principle III]
- [ ] T070 Upgrade a copy of a database with feature 001 customers, run every quickstart scenario, and record results in specs/002-academic-setup/reviews/validation.md [All stories]

## Dependencies & Execution Order

```mermaid
flowchart LR
  S[Setup] --> F[Foundational] --> U1[US1 Year]
  U1 --> U2[US2 Classes]
  U2 --> U3[US3 Subjects]
  U3 --> U4[US4 Teachers]
  U4 --> U5[US5 Next year]
  U5 --> P[Polish]
```

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T003 | Now |
| Foundational | T004-T020 | Setup |
| US1 | T021-T028 | Foundational |
| US2 | T029-T038 | US1, because sections belong to a year |
| US3 | T039-T047 | US2, because subjects are chosen for classes |
| US4 | T048-T057 | US3. Class teachers alone need only US2 |
| US5 | T058-T061 | US4, to copy teacher assignments |
| Polish | T062-T070 | All stories |

The stories build on one another, so they are done in order. Each can still be tested alone, because the
test factories create the data that it needs.

### Within Each User Story

Tests, then logic, then API operations, then screens. Tasks that edit the same file, such as
`catalogue.py`, `class_setup.py` or `ClassPage.tsx`, must not run at the same time.

### Parallel Opportunities

- The foundational tests T004 to T009 can be written together, and so can T014 to T017.
- In every story, tests in different files can be written together.
- Once a story's operations exist, its screens can be built while the next story's tests are written.

## Parallel Example: User Story 2

```text
Together: test_academic_classes.py, test_academic_sections.py,
          test_academic_names.py, suggestions.json
Then in order: catalogue.py, sections.py, their routes
Then in order: ClassesPage.tsx, ClassPage.tsx
```

## Implementation Strategy

1. **Demonstration (US1 and US2)**: finish T001-T038, then run quickstart scenarios 1 and 2 and stop to
   review with a school if possible. The class model is hard to change later.
2. **First usable version (all P1 stories)**: finish T039-T057.
3. **Complete feature**: finish T058-T070.

Commit after each phase. Mark a task complete only when its tests pass.

## Outside this task list

- A trial with school staff for SC-001 and SC-002, and with schools on different boards.
- Checking suggested board and class names against official sources.
- The release gates of feature 001.
