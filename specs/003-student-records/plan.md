# Implementation Plan: Student Records

**Branch**: `003-student-records` (not created; work is on `main`) | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2026-12-31

**Input**: Feature specification from `/specs/003-student-records/spec.md`

## Summary

Add one backend module, `students`, and its screens. It holds students, guardians, admissions, places in
classes, documents, consents and houses, and it loads students from a spreadsheet. Login, roles, audit,
customer isolation, academic setup and the background worker are reused. Two small packages are added to read
and write spreadsheet files.

This is the first feature with children's data, so access rules are built and tested before any screen.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before, plus `openpyxl` and `defusedxml` (R10)

**Storage**: PostgreSQL 18 with `btree_gist`, already in use; uploaded files in the existing file storage

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented data only

**Target Platform**: Linux containers; current Chrome, Edge, Safari and Firefox on phones and desktops

**Project Type**: Web application

**Performance Goals**: 95% of searches within 2 seconds with 5,000 present and 20,000 former students
(SC-004)

**Constraints**: Import and promotion save everything or nothing; closed years never change; no access
across customers, schools, campuses or unrelated teachers; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 37 requirements, 15 tables, 56 API operations, 10 permissions, about 12 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. Files and jobs carry the organization. Each operation needs an isolation test |
| II. Configuration Over Hardcoding | Pass | Number pattern, reporting details, consent purposes and houses are settings of each school |
| III. Security and Children's Privacy | Pass | Ten permissions, denied by default. Restricted details are stored apart, and viewing them is audited. Files are scanned. No medical, biometric or Aadhaar data |
| IV. Governed AI | Not applicable | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Closed years stay unchanged. Changes to identity and certificate records need a reason and keep earlier values |
| VI. Modular Monolith First | Pass | One new module, using only published interfaces |
| VII. Evidence Over Assumption | Pass | Unconfirmed official formats are not enforced (R15). Database and spreadsheet behaviour was tested |
| VIII. Specification Before Code | Pass | Spec accepted 2026-12-30. Code waits for approval of this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations. Encrypted storage and legal review of retention stay release gates.

## Architecture

```mermaid
flowchart LR
  ST[students] --> AC[academics]
  ST --> AS[access]
  ST --> OR[organizations]
  ST --> AU[audit]
  AC -. "asks registered modules" .-> ST
  W[worker] --> ST
  L[Later: attendance, fees, exams, parents] -.-> ST
```

The dotted arrow from `academics` is a registration made when the application starts (R5). The import check
in the build still forbids `academics` from using `students`.

### Who sees what

The [permission contract](contracts/permissions.md) gives the exact rules. In short:

| Role | Students | Details |
|---|---|---|
| Organization and school administrators | All in scope | Everything |
| Principal | All in scope | Everything, without changing it |
| Teacher | Only those they teach today | Name, photograph, class, roll number, birthday; guardian contacts as class teacher |
| Accountant | All in scope | Name, photograph, class, roll number, guardian contacts |
| Other standard roles | None | Nothing |

One function decides which students a person may see. Every list, search, record, photograph, file and
download uses it. A second function removes details the person may not see before anything is sent.

### How an import runs

1. The file is scanned, stored and queued.
2. The worker checks every row and saves only the findings.
3. The administrator corrects the file and starts again, or reviews guardian matches and confirms.
4. The worker checks again and saves everything in one transaction.
5. The file is deleted after saving, and after 24 hours in any case.

### Small changes to earlier features

| Part | Change |
|---|---|
| academics | A `public.py` for this module, and the registration of R5 |
| Feature 002 contract | Making a year current reports undecided students and needs confirmation. The preview of class subjects names how many students are affected |
| access | New permissions in the standard roles; `teaching.assign` becomes administrative (R7) |
| audit | New actions; values hidden from readers without the permission (R8) |
| core | A start time for jobs, and larger uploads for three operations, at most four at a time |
| File storage | Delete a file |
| Proxy | 11 MB limit for the same three operations. All others keep 2 MB |
| Contract test | Lists the operations that are not built yet. The list shrinks with each step |

## Project Structure

### Documentation (this feature)

```text
specs/003-student-records/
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
├── migrations/versions/  # 0009_students.py, 0010_student_permissions.py
├── src/erp/adapters/spreadsheet.py   # the only user of openpyxl
├── src/erp/modules/academics/public.py
├── src/erp/modules/students/
│   ├── models.py          # the 15 tables
│   ├── rules.py           # pure rules: names, phones, numbers, dates, proposals
│   ├── visibility.py      # which students, and which of their details
│   ├── people.py          # students, photographs
│   ├── restricted.py
│   ├── guardians.py
│   ├── admissions.py      # numbers, leaving, readmission, transfer, certificates
│   ├── places.py          # enrolment, moves, roll numbers
│   ├── choices.py         # combinations and optional subjects
│   ├── promotion.py
│   ├── search.py
│   ├── imports.py
│   ├── import_jobs.py     # background checking, saving and file deletion
│   ├── exports.py
│   ├── documents.py
│   ├── consents.py
│   ├── settings.py        # number pattern, reporting details
│   ├── houses.py
│   ├── registration.py    # answers for academics (R5)
│   ├── schemas.py
│   └── routes_*.py
└── tests/
    ├── unit/test_student_rules.py
    ├── integration/test_student_*.py
    ├── isolation/         # new cases in the existing tests
    └── load/              # search and import with invented students
frontend/src/
├── api/students.d.ts      # generated from this feature's contract
└── features/students/
e2e/tests/students.spec.ts
```

**Structure Decision**: Extend the existing `backend`, `frontend` and `e2e` projects. `students` gets a
`public.py` when the attendance feature needs it.

### Screens

| Screen | Contents |
|---|---|
| Students | Search, filters, download |
| Add a student | Details, guardians, place, duplicate warning |
| Student | Details, guardians, places and admissions; restricted details open separately |
| Documents and consents | Part of the student, for those with permission |
| Section list | Students on a date, enrol, roll numbers, houses |
| Move, leave, readmit, transfer | Short forms with the effect shown before saving |
| Subject choices | One student after another in a section |
| Promote a section | Proposal for each student, counts, confirm |
| Import | Template, upload, problems, matches, confirm |
| My students | A teacher's own sections, from "My teaching" |
| Student settings | Number pattern, reporting details, consent purposes, houses |
| Make a year current | Existing screen, now with the undecided students |

## Testing approach

| Risk | Test |
|---|---|
| Leak between customers, schools or campuses | Existing operation-by-operation tests, with a case for each of the 56 operations |
| A detail reaches the wrong role | Every kind of detail against every standard role, in record, list, search, file, download and history (SC-003) |
| A teacher sees other students | Assignment ended, not started, other section, optional subject not taken; also by direct address |
| A former school learns new details | Transfer, change everything, then compare what the former school receives |
| The duplicate warning tells too much | A match outside scope gives the same answer whatever the other record holds |
| Two places or two equal numbers | Simultaneous requests, and direct database writes; both must fail |
| Import or promotion saves a part | Force a failure at each stage, stop the worker while saving, and confirm twice (SC-007) |
| Harmful files | EICAR, wrong type, oversized, unpacking bomb, formulas, XML entities, PDF renamed as a picture |
| Forgotten import files | Move the clock 24 hours and check storage |
| A closed year changes | Compare a full copy before and after every changing operation |
| Personal data in logs or addresses | Run the main journeys and search the logs for the invented names and phone numbers |
| Missing audit events | Every changing operation, viewing, import and download leaves one (SC-006) |
| Existing customers miss permissions | Migrate a database with customers and custom roles; compare before and after |
| Slow screens | Search with 25,000 students, a section list, an import of 5,000 rows and the email delay meanwhile |
| Accessibility and language | axe, keyboard journey, phone size, right-to-left and long text; names in Tamil, Hindi and Urdu |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, visibility rules, changes to earlier features | All |
| 2 | Students, guardians, admission numbers, duplicate warning | 1 |
| 3 | Places, moves, roll numbers, subject choices | 2 |
| 4 | Search, teachers' view, restricted details, history, download | 3 |
| 5 | Import | 4 |
| 6 | Promotion | 5 |
| 7 | Leaving, readmission, transfer, certificates | 6 |
| 8 | Documents and consents | 7 |
| 9 | Houses | 8 |
| 10 | Accessibility, speed and security checks | All |

The first five steps give a usable version. Attendance needs only steps 1 to 4.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| Real children's data is entered before the legal and security reviews | Medium | High | Keep the release gates, and say so in the guide and the template |
| Principals are surprised by MFA at their next sign-in | High | Low | Describe it in the release notes. The setup screens exist |
| Schools' files are messier than the import expects | High | Medium | Clear messages for each row. Try it with two or three schools' column layouts, using invented rows |
| Subject choices are not recorded, so teachers of optional subjects see nobody | Medium | Medium | The section list shows how many choices are missing |
| A mistake in the visibility rules exposes many children | Low | High | One shared function, tests for every role and detail, independent security review before release |
| `openpyxl` stops being maintained | Medium | Low | It is used in one file, and could be replaced |

## Release gates

Those of feature 001 still apply. This feature adds two before real student data is entered:

1. Legal review of the retention periods, the school exemption and the consents.
2. A backup, including uploaded files, that has been restored successfully.

Permanent deletion and full export are still separate, and needed before 13 May 2027 or the first real
customer, as the spec says.

## Complexity Tracking

No constitution violations to justify.
