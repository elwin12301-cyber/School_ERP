# Implementation Plan: Exams and Report Cards

**Branch**: `feature/exams` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2026-12-31

**Input**: Feature specification from `/specs/006-exams-report-cards/spec.md`

## Summary

Add one backend module, `exams`, and its screens. Schools describe their own exams and grades, teachers enter marks, the
principal checks and publishes, and staff print report cards. Published results are stored as finished copies that cannot
change. A second person approves every correction. Nothing new is installed.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No additions

**Storage**: PostgreSQL 18. Published results in tables that the application can add to, but not change

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented data only

**Target Platform**: Linux containers; current browsers on phones and desktops; printing from the browser

**Project Type**: Web application

**Performance Goals**: 95% of screens within 2 seconds with 5,000 students and five years of results (SC-007); report cards
of a section in under 1 minute (SC-004)

**Constraints**: Results exact and repeatable; published results never change; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 36 requirements, 19 tables, 39 API operations, 11 permissions, about 11 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. Each operation needs an isolation test |
| II. Configuration Over Hardcoding | Pass | Exams, weights, pass marks and grades are data of each school. Published results keep the rules they used |
| III. Security and Children's Privacy | Pass | Eleven permissions, denied by default. Teachers reach only their own subjects. Ranks off at first |
| IV. Governed AI | Pass | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Corrections keep person, time, reason, old and new value. Issued cards cannot be changed, by database rights |
| VI. Modular Monolith First | Pass | One new module, using only published interfaces |
| VII. Evidence Over Assumption | Pass | Board rules could not be confirmed, so none are built in (R14). Speed and storage are estimates until measured |
| VIII. Specification Before Code | Pass | Code waits for approval of the spec and this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  EX[exams] --> ST[students]
  EX --> AT[attendance]
  EX --> AC[academics]
  EX --> AS[access]
  EX --> OR[organizations]
  EX --> AU[audit]
  AC -. "asks registered modules" .-> EX
  L[Later: parent portal] -.-> EX
```

### How results are published

1. Check the permission, and that every required sheet is submitted.
2. Calculate every student's result and show it with notices.
3. When the principal confirms, lock the marks and calculate again. Refuse if anything differs from the preview.
4. Store the rules and one finished report card for each student.
5. Save everything together with the audit event, or nothing.

### Who changes a mark, and when

| State | Teacher | Principal | Second person needed |
|---|---|---|---|
| In progress | Changes it | Looks | No |
| Submitted | No | Returns it | No |
| Published | Asks for a correction | Approves it | Yes |

### Small changes to earlier features

| Part | Change |
|---|---|
| students | `public.py` also gives the students of a section who take a subject, on a day |
| academics | `public.py` also gives terms and the subject of a teacher's own work. Exams are asked before a subject, section or date of a year changes |
| attendance | A new `public.py` gives attended and held days. Until now nothing used attendance |
| access, audit | New permissions and actions, and marks hidden from readers without the permission |
| Student page | A link to report cards for those who may see them |
| Contract test | Lists the operations that are not built yet |

## Project Structure

### Documentation (this feature)

```text
specs/006-exams-report-cards/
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
├── migrations/versions/  # 0017_exams.py, 0018_exam_permissions.py
├── src/erp/modules/exams/
│   ├── models.py          # the 19 tables
│   ├── rules.py           # pure rules: percentages, weights, rounding, grades, passing, ranks
│   ├── setup.py           # settings, scales, areas, exams
│   ├── plans.py           # assessment plans, copying, what a change affects
│   ├── timetable.py
│   ├── reach.py           # who may see and enter what
│   ├── sheets.py          # marks, submitting, returning
│   ├── assessments.py     # areas and remarks
│   ├── calculation.py     # collects marks and applies the rules
│   ├── publishing.py      # the only file that adds report cards
│   ├── corrections.py
│   ├── results.py         # result sheets, report cards, download
│   ├── registration.py    # answers for academics
│   ├── schemas.py
│   └── routes_*.py
└── tests/                 # unit, integration, isolation and load, as before
frontend/src/
├── api/exams.d.ts         # generated from this feature's contract
└── features/exams/
e2e/tests/exams.spec.ts
```

**Structure Decision**: Extend the existing projects. `rules.py` has no database access, so every calculation can be tested
by itself. Only `publishing.py` issues report cards, for first issues and revisions alike.

### Screens

| Screen | Contents |
|---|---|
| Exams | The person's own next steps: sheets to fill, sections to publish, corrections waiting |
| Exam setup | Exams of the year, scales, areas, report card options |
| Assessment plan | Subjects, parts, maximum and pass marks, weights, copy |
| Timetable | Papers by class, for printing |
| Mark sheet | Fast entry by keyboard or phone, absent and exempt, submit |
| Areas and remarks | One section, for the class teacher |
| Progress | Sections and subjects, what is missing, return |
| Preview and publish | Results with notices, how each is calculated |
| Report cards | One student or a section, for printing |
| Result sheet | Averages, grades, download |
| Corrections | Waiting and decided, old and new, approve or refuse |

## Testing approach

| Risk | Test |
|---|---|
| A wrong result | Tables of cases worked out by hand, and thousands of random plans and marks compared with a second, separately written calculation (SC-003) |
| Rounding and grade edges | Every figure around each edge, for 0, 1 and 2 decimals |
| Absent, exempt, joined late, moved | One case for each edge case of the spec, in an exam, a term and a year |
| An issued card changes | Direct database attempts must fail. Print again after changing every scale, name and setting (SC-009) |
| Marks changed secretly | Every role and state, also by direct database write; approving one's own request |
| Lost or overwritten marks | Two people on one sheet; break the connection before and after saving |
| Published differs from the preview | Change a mark, attendance and the plan between preview and publishing |
| Marks shown to the wrong person | Existing operation-by-operation tests with a case for each of the 39 operations; teachers of other subjects and sections; before and after publishing |
| Slow pages | Five years of 5,000 students, and a section with 15 subjects (SC-007) |
| Accessibility and print | axe, keyboard, phone size, long and right-to-left text; cards with 15 subjects on A4 |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, calculation rules with their tests | All |
| 2 | Scales, exams and assessment plans | 1 |
| 3 | Mark sheets | 2 |
| 4 | Preview and publishing | 3 |
| 5 | Report cards | 4 |
| 6 | Corrections | 5 |
| 7 | Areas and remarks | 6 |
| 8 | Timetable | 7 |
| 9 | Result sheets and download | 8 |
| 10 | Accessibility, speed and security checks, demonstration data | All |

The first five steps can be demonstrated. **Schools should not use it before step 6**, because a published mistake could
not be corrected.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| A school's rules do not fit, such as "best of three" or grace marks (R2) | High | High | Try it with real plans of two or three schools, without student data, before the build is finished |
| A wrong plan is noticed only after publishing (R8) | Medium | High | The preview shows the calculation. Publish one section first |
| A calculation error reaches families | Low | High | Two independent calculations in the tests; preview by a person |
| Entering marks on a phone is slow | Medium | Medium | Number keyboard, saving while typing, trial with teachers (SC-001) |
| Small schools have nobody to approve corrections | Medium | Medium | Show who may approve. An organization administrator is enough |
| Report cards differ from what a state or board expects | Medium | Medium | Stated in the spec and the setup screen. Options for what appears |

## Release gates

Those of the earlier features still apply. This feature adds two before real marks are entered:

1. Each school confirms its plan, pass marks and grades with its board's official document.
2. A school checks at least one section's results by hand against the system.

## Complexity Tracking

No constitution violations to justify.
