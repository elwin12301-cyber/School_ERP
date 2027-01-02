# Implementation Plan: Admissions

**Branch**: `feature/admissions` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2027-01-02

**Input**: Feature specification from `/specs/008-admissions/spec.md`

## Summary

Add one backend module, `admissions`, for rounds, enquiries, applications, decisions and admitting. Families use a few
public pages of the school, without an account, and come back with an application number and a code. Applicants are kept
apart from students until admitted. Money of applicants is held by the `fees` module, so that receipt numbers, the day of
a collector and the reports stay correct.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No new packages

**Storage**: PostgreSQL 18, existing file storage. Money and draws in tables that the application can add to, but not change

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe, the invented payment provider. Invented data only

**Target Platform**: Linux containers; current browsers on phones first, then desktops

**Project Type**: Web application

**Performance Goals**: 95% of screens within 2 seconds with 2,000 applications in a round and 200 families sending in 10
minutes (SC-010)

**Constraints**: Seats never exceeded unnoticed; nothing about an application without its code; each payment once; WCAG
2.2 AA; all text translatable

**Scale/Scope**: 42 requirements, 18 new tables, 57 API operations, 8 permissions, about 16 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. An applicant's session belongs to one organization and one application |
| II. Configuration Over Hardcoding | Pass | Ages, documents, fees and dates are settings of each school. The one fixed rule, no screening for classes 1 to 8, is law, and staff say which classes these are |
| III. Security and Children's Privacy | Pass | Notice first, least data, hashed codes, limits on public pages, scanned files, deletion after a set period. Names are kept out of the activity history |
| IV. Governed AI | Pass | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Applicant money is add-only, confirmed only by the provider, and carried to the student once |
| VI. Modular Monolith First | Pass | One new module using published interfaces |
| VII. Evidence Over Assumption | Pass | Legal facts cite their source in the specification. Lawyer's questions are listed |
| VIII. Specification Before Code | Pass | Code waits for approval of the spec and this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  AD[admissions] --> AC[academics]
  AD --> ST[students]
  AD --> FE[fees]
  AD --> PA[payments]
  AD --> ID[identity]
  PA --> FE
```

Nothing else uses `admissions`.

### How a family applies

```mermaid
sequenceDiagram
  participant F as Family's phone
  participant S as System
  F->>S: Open the admission page
  S-->>F: Classes, dates, fees, privacy notice
  F->>S: Send the form
  S-->>F: Application number and code, shown once
  F->>S: Add documents, pay the fee
  F->>S: Later: number and code
  S-->>F: State, what is missing, offer
```

### Changes to earlier features

| Part | Change |
|---|---|
| core | New access rule `applicant`, for a signed-in application |
| students | `public.py` can make a student from given details, guardians and files |
| fees | Applicant money: receipts, refunds with a second person, carrying over, totals in the day and reports |
| payments | An attempt can belong to an application instead of a student |
| access | Eight permissions |
| Web server | Admission payment page may send a form to the provider; larger uploads for documents |

## Project Structure

```text
specs/008-admissions/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/{openapi.yaml,permissions.md}
└── tasks.md               # created next by /speckit-tasks
backend/
├── migrations/versions/   # 0022_admissions.py, 0023_admission_permissions.py, 0024_applicant_stay.py, 0025_applicant_money.py
├── src/erp/modules/admissions/
│   ├── models.py
│   ├── rounds.py
│   ├── applying.py        # the public side
│   ├── reach.py           # the only way from a code to an application
│   ├── applications.py    # the office side, and checks
│   ├── deciding.py        # decisions, seats, waiting list, draw
│   ├── steps.py           # tests and interviews
│   ├── admitting.py
│   ├── enquiries.py
│   ├── money.py
│   ├── reports.py
│   ├── cleanup.py         # deletion after the period
│   ├── schemas.py
│   └── routes_*.py
├── src/erp/modules/fees/applicants.py
└── tests/
frontend/src/features/
├── apply/                 # public pages, loaded only there
└── admissions/            # staff screens
e2e/tests/admissions.spec.ts
```

**Structure Decision**: Extend the existing projects. `reach.py` and `deciding.py` are each the only place for their risk:
who sees an application, and who gets a seat.

### Screens

| For | Screens |
|---|---|
| Families | Admission page; enquiry form; application form; number and code; my application; documents; pay; print |
| Office | Rounds; enquiries; applications; one application; steps and results; admit; refunds |
| Leaders | Decide, waiting list and draw; overview and report |

## Testing approach

| Risk | Test |
|---|---|
| A stranger sees an application | Every applicant operation without a session, with another application's, after expiry, from another organization. Wrong codes are limited (SC-004) |
| Public pages are misused | Limits on sending, opening and uploading; harmful, large and wrong files |
| Too many seats given | Offers at the same moment; expired and declined offers (SC-003) |
| Screening young children | Every way of adding a step to a confirmed class of 1 to 8 |
| Money lost or double | Pay before and after admitting, messages repeated and late, refund both ways; day totals and reports add up (SC-005) |
| Half a student | Failure injected at each step of admitting; two people admit at once (SC-006) |
| Details kept too long | Cleanup run with a moved clock; search of tables, files and history for names (SC-008) |
| Earlier features break | All tests of features 001 to 007 still pass |
| Speed and accessibility | Load script; axe, keyboard, small phone, long and right-to-left names |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, settings, rounds | 1 |
| 2 | Public pages, applying, codes, documents | 2 |
| 3 | Checking | 3 |
| 4 | Decisions, offers, waiting list, draw | 4 |
| 5 | Admitting | 5 |
| 6 | Applicant fees at the office and online, refunds | 6 |
| 7 | Tests and interviews | 7 |
| 8 | Enquiries | 8 |
| 9 | Overview, reports, deletion | 9 |
| 10 | Accessibility, speed, security review, demonstration data | All |

Steps 1 to 5 are usable admissions without fees.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| Public pages attract abuse | Medium | High | Limits, no anonymous files, scanning. A human check (CAPTCHA) can be added if needed |
| Changes to fees break accounts | Medium | High | Applicant money in its own tables; all fee tests kept; totals compared |
| A family loses the code | High | Low | The office gives a new one |
| Law on consent is stricter | Medium | High | Legal review before real use; statement and notice version are recorded |
| A school enters unlawful age rules | Medium | Medium | Note on the screen; the system never refuses by itself |

## Release gates

Those of the earlier features still apply, and before families use it:

1. A lawyer confirms the privacy notice, how consent is checked, and the school's way of choosing.
2. An independent security review of the public pages.
3. The school confirms that its fees and checks are lawful in its state.

## Complexity Tracking

No constitution violations to justify.
