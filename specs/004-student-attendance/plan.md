# Implementation Plan: Student Attendance

**Branch**: `004-student-attendance` (not created; work is on `main`) | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2026-12-31

**Input**: Feature specification from `/specs/004-student-attendance/spec.md`

## Summary

Add one backend module, `attendance`, and its screens. Class teachers mark their section once each school day. The
office follows up absences, and schools see registers and percentages. Nothing new is installed.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No additions

**Storage**: PostgreSQL 18, with `btree_gist` already in use

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented data only

**Target Platform**: Linux containers; current browsers. Marking is designed for phones first

**Project Type**: Web application

**Performance Goals**: 95% of saves and screens within 2 seconds while 100 sections are marked in the same 10
minutes (SC-004)

**Constraints**: No lost or doubled marks; closed years never change; no access across customers, schools, campuses
or sections; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 30 requirements, 10 tables, 22 API operations, 6 permissions, about 7 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. Each operation needs an isolation test |
| II. Configuration Over Hardcoding | Pass | Days off, time limit and low percentage are settings of each school. No board rule is in the code |
| III. Security and Children's Privacy | Pass | Six permissions, denied by default. No medical details, biometric data or card readers. Nothing is stored on phones |
| IV. Governed AI | Not applicable | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Earlier marks stay visible, later changes need a reason, closed years are unchanged |
| VI. Modular Monolith First | Pass | One new module, using only published interfaces |
| VII. Evidence Over Assumption | Pass | Board rules are marked as unverified and are not applied. Speed was tested |
| VIII. Specification Before Code | Pass | Spec accepted 2026-12-31. Code waits for approval of this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  AT[attendance] --> ST[students]
  AT --> AC[academics]
  AT --> AS[access]
  AT --> OR[organizations]
  AT --> AU[audit]
  ST --> AC
  AC -. "asks registered modules" .-> AT
  L[Later: parents, exams] -.-> AT
```

### Who does what

The [permission contract](contracts/permissions.md) gives the exact rules.

| Role | Sections | May |
|---|---|---|
| Class teacher | Own section | Mark until the time limit, record leave and calls |
| Principal | All in scope | The same, and correct later, and download |
| Administrators | All in scope | Everything, including school days |
| Subject teachers and other roles | None | Nothing |

### How a register is saved

1. Check the permission, the section and that the date is a school day.
2. Take the lock that closing a year also takes, and refuse closed years.
3. Compare the version and the list of students. Exactly the same marks sent again count as success.
4. After the time limit, require the correction permission and a reason.
5. Save the register, the marks, the changes and the audit event together.

### Small changes to earlier features

| Part | Change |
|---|---|
| students | A `public.py`: who had a place in a section, and what the person may see of them |
| academics | Reads the class teachers of sections. Registers are considered before a section or a year's dates change |
| access, audit | New permissions, actions, and values hidden from readers without the permission |
| Student page and "My teaching" | Links to attendance |
| Contract test | Lists the operations that are not built yet |

## Project Structure

### Documentation (this feature)

```text
specs/004-student-attendance/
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
├── migrations/versions/  # 0012_attendance.py, 0013_attendance_permissions.py
├── src/erp/modules/students/public.py
├── src/erp/modules/attendance/
│   ├── models.py          # the 10 tables
│   ├── rules.py           # pure rules: school days, time limit, percentages
│   ├── reach.py           # which sections and students a person reaches
│   ├── school_days.py     # settings, days off, holidays
│   ├── registers.py       # marking, corrections, history
│   ├── leaves.py
│   ├── overview.py        # today, absences, contacts, low attendance
│   ├── reports.py         # month, student, download
│   ├── registration.py    # answers for academics
│   ├── schemas.py
│   └── routes_*.py
└── tests/                 # unit, integration, isolation and load, as before
frontend/src/
├── api/attendance.d.ts    # generated from this feature's contract
└── features/attendance/
e2e/tests/attendance.spec.ts
```

**Structure Decision**: Extend the existing projects. `attendance` gets a `public.py` when the parent portal or exams
need it.

### Screens

| Screen | Contents |
|---|---|
| Overview | "Mark attendance" for class teachers, with today's state |
| Register | One large button row for each student, counts, save. Made for one thumb |
| Today | Counts, unmarked sections, absent students with contacts |
| Month | Register of a section, with download |
| Student | Attendance and leave, on the student page |
| Low attendance | By class, or for the whole campus |
| School days | Weekly days off, holidays, time limit and low percentage |

## Testing approach

| Risk | Test |
|---|---|
| Leak between customers, schools, campuses or sections | Existing operation-by-operation tests, with a case for each of the 22 operations; subject teachers and former class teachers |
| A wrong percentage | Cases calculated by hand: joining, moving, leaving, holidays, half days, leave, unmarked days, limits such as 74.96% (SC-005) |
| Unmarked looks like present | Sections without a register, and students added after marking, in every screen and file |
| Lost or doubled marks | Break the connection before and after the server saves; two people at once (SC-007) |
| Old records quietly changed | Time limit at midnight in the school's time zone; leave used on old absences; holidays over marked days |
| A closed year changes | Compare a full copy before and after every changing operation |
| Health details or marks in the history | Read it as someone without the permission |
| Existing customers miss permissions | Migrate a database with customers and custom roles |
| Slow at the start of the school day | 100 sections saved within 10 minutes, and one campus and year of 1.1 million marks (SC-004) |
| Accessibility and language | axe, keyboard journey, phone size, long and right-to-left text |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, reach, `students.public` | All |
| 2 | School days and settings | 2 |
| 3 | Marking on the phone | 1 |
| 4 | Today and absences | 3 |
| 5 | Corrections and history | 4 |
| 6 | Leave | 5 |
| 7 | Month, percentages, low attendance, download | 6 |
| 8 | Accessibility, speed and security checks | All |

The first four steps give a usable version. School days come before marking, because marking depends on them.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| Teachers find marking slower than paper | Medium | High | Only exceptions need a tap. Try it with teachers on their own phones early |
| Poor connection in classrooms | High | Medium | Small requests, safe repeats, clear state. Working offline can follow if a trial shows the need |
| Teachers save without looking, because everyone starts as present | Medium | High | Counts are shown before saving. The office sees and calls about absences the same day |
| Schools count attendance differently | Medium | High | The definition is shown beside the number. Check with schools on different boards before exams use it |
| Low attendance of a whole campus becomes slow | Low | Medium | Start with one class. Measured before release (R2) |

## Release gates

Those of features 001 and 003 still apply. Nothing in this feature adds a new one.

## Complexity Tracking

No constitution violations to justify.
