# Implementation Plan: Academic Setup

**Branch**: `002-academic-setup` (not created; work is on `main`) | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2026-12-30

**Input**: Feature specification from `/specs/002-academic-setup/spec.md`

## Summary

Add one backend module, `academics`, and its screens to the application built in feature 001. It holds
academic years, terms, boards, classes, sections, subjects, combinations and teacher assignments. Nothing
new is installed: login, roles, audit, customer isolation and the test tools are reused.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As feature 001. No additions

**Storage**: PostgreSQL 18, with its bundled `btree_gist` extension for date-overlap rules (R3)

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe

**Target Platform**: Linux containers; current Chrome, Edge, Safari and Firefox on phones and desktops

**Project Type**: Web application

**Performance Goals**: 95% of setup screens show content within 2 seconds with 100 sections and 200
teachers (SC-004)

**Constraints**: Closed years never change; no access across customers, schools or campuses; WCAG 2.2 AA;
all text translatable

**Scale/Scope**: 27 requirements, 11 tables, 42 API operations, about 8 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every new table has `organization_id` and forced row security. The existing cross-customer test fails if a new operation has no case |
| II. Configuration Over Hardcoding | Pass | Boards, classes and subjects are data. Suggestions are a data file. No code depends on a board |
| III. Security and Children's Privacy | Pass | Six new permissions, denied by default. No student data. Teacher assignments are classified in the spec |
| IV. Governed AI | Not applicable | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Closed years are read-only and keep their names. Reopening needs a reason and is audited |
| VI. Modular Monolith First | Pass | One new module that uses only the published interfaces of the others |
| VII. Evidence Over Assumption | Pass | Suggested boards and classes are marked as unofficial. Database behaviour was tested on 2026-12-30 |
| VIII. Specification Before Code | Pass | Spec accepted 2026-12-30. Code waits for approval of this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  AC[academics] --> AS[access]
  AC --> ID[identity]
  AC --> OR[organizations]
  AC --> AU[audit]
  L[Later: students, attendance, exams] -.-> AC
```

No existing module may use `academics`. The import check in the build enforces this.

### Who sees and changes what

| Data | Belongs to | View | Change |
|---|---|---|---|
| Years, terms, boards, classes, subjects | School | `academic.view` anywhere in the school | `academic.manage` for the whole school |
| Sections | Campus | `academic.view` covering the campus | `section.manage` covering the campus |
| Teacher assignments | Campus | `teaching.view` covering the campus; a teacher's own through `/me/teaching` | `teaching.assign` covering the campus |

Items outside a person's view get the same "not found" answer as missing ones, as in feature 001.

### How closed years are protected

Every change to a year goes through one function. It checks the permission, takes one short lock for the
school's academic setup and refuses if the year is closed. Making a year current and renaming shared classes
take the same lock, so a change cannot slip in while a year is closing. A test runs every changing operation
against a closed year.

### Small changes to feature 001

| Module | Change |
|---|---|
| access | New permissions in the standard roles; the refusal to assign a role names the missing permissions; a lookup for "holds this permission anywhere in the school"; a lookup for "staff whose roles cover this campus" |
| organizations | The published organization details include the time zone, to know today's date |
| audit | New actions and their allowed fields |
| core | New error codes; "still in use" for refused deletions |
| Contract test | Reads the contract files of all features |

## Project Structure

### Documentation (this feature)

```text
specs/002-academic-setup/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── openapi.yaml
│   └── permissions.md
├── checklists/requirements.md
└── tasks.md               # created next by /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── migrations/versions/  # 0007_academics.py, 0008_academic_permissions.py
├── src/erp/modules/academics/
│   ├── models.py          # the 11 tables
│   ├── rules.py           # pure rules: dates, terms, status changes
│   ├── scope.py           # visible schools, and the locked, open year
│   ├── years.py           # years, terms, status changes, progress
│   ├── catalogue.py       # boards, classes, subjects
│   ├── suggestions.json   # unofficial board and class names
│   ├── class_setup.py     # class subjects and combinations
│   ├── sections.py
│   ├── teaching.py
│   ├── year_copy.py
│   ├── schemas.py
│   └── routes_*.py        # years, catalogue, sections, teaching
└── tests/
    ├── unit/test_academic_rules.py
    ├── integration/test_academic_*.py
    └── isolation/         # new cases in the existing tests
frontend/src/
├── api/academics.d.ts     # generated from this feature's contract
└── features/academics/    # years, classes, subjects, sections, teachers, copy, my teaching
e2e/tests/academics.spec.ts
```

**Structure Decision**: Extend the existing `backend`, `frontend` and `e2e` projects. The module has no
`public.py` yet, because nothing uses it. The student records feature adds what it needs.

### Screens

| Screen | Contents |
|---|---|
| Academic setup | School and year chooser, remaining steps, current term, reminder when the year has ended |
| Year | Dates, terms, make current, reopen, copy |
| Classes | Boards, classes in order, suggested list |
| Subjects | Subjects, and those taught in each class |
| Class | Its subjects, combinations and sections |
| Section | Details, class teacher and subject teachers, gaps shown |
| Prepare next year | Choices, counts, items left out, confirm |
| My teaching | A teacher's own sections and subjects, also shown on the overview |

A person who can see only one school never sees the school chooser.

## Testing approach

| Risk | Test |
|---|---|
| Leak between customers, schools or campuses | Existing operation-by-operation tests, with a case for each of the 42 operations |
| A closed year changes | Compare a full copy of a closed year before and after every changing operation, and after renaming its classes and subjects |
| Two years made current at once | Run both together; exactly one succeeds |
| A change saved while its year closes | Run both together; the change is either complete before closing or refused |
| Overlapping years, terms or class teachers | Boundary dates in code tests; direct database writes must also fail |
| Former staff keep an assignment | Deactivate the account, remove the role and deactivate the role; check the effect at once |
| An assignment grants access | A teacher with an assignment and no permission is refused |
| Copying a year fails partway | Force a failure at each step; nothing remains |
| Existing customers miss the new permissions | Migrate a database that has customers and custom roles; compare the roles before and after |
| Two people edit one item | The second save is refused and shows the new values |
| Accessibility and language | axe, keyboard journey, phone size, right-to-left and long text; names in Tamil, Hindi and Urdu |
| Slow screens | Time each screen's requests with 100 sections and 200 teachers |

SC-001 and SC-002 measure people, so they need a trial with school staff.

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions for new and existing customers, isolation cases | All |
| 2 | Years, terms, boards | 1 |
| 3 | Classes and sections | 2 |
| 4 | Subjects and combinations | 3 |
| 5 | Teacher assignments and "My teaching" | 4 |
| 6 | Prepare the next year | 5 |
| 7 | Accessibility, speed and security checks | All |

The first five steps give a usable version.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| A person with a custom administrator role can no longer assign standard roles, because those roles now contain permissions the person lacks | Medium | Medium | Keep the rule, since it prevents gaining access. Show which permissions are missing, and describe the change in the release notes |
| Updating existing customers' roles briefly lifts a database protection | Low | High | Done inside one locked transaction, and a test confirms the protection is back (R6) |
| Schools need something the class and subject model cannot hold | Medium | High | Try the setup with two or three real schools on different boards before building exams |
| Setup feels long for a new school | Medium | Medium | Suggested classes, adding several items at once, copying subjects between classes, a list of remaining steps |

## Release gates

Those of feature 001 still apply. Nothing in this feature adds a new one.

## Complexity Tracking

No constitution violations to justify.
