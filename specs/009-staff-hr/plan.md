# Implementation Plan: Staff and Human Resources

**Branch**: `feature/staff-hr` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2027-01-02

**Input**: Feature specification from `/specs/009-staff-hr/spec.md`

## Summary

Add one backend module, `hr`, for staff records, documents, leave, attendance, salaries, leaving and reports. A staff
record is separate from a sign-in account, so that drivers and cleaners are covered too. Everything that decides an
amount of money is in one file that has no database access, so that it can be tested with sums done by hand. An approved
month of salaries cannot be changed, and the database enforces that.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No new packages

**Storage**: PostgreSQL 18, existing file storage. Identity and bank numbers encrypted with the server's key

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented data only

**Target Platform**: Linux containers; current browsers, staff's own screens for phones first

**Project Type**: Web application

**Performance Goals**: 95% of screens within 2 seconds for a school with 500 staff (SC-007)

**Constraints**: Nobody approves their own leave, change or salary; an approved month never changes; money in whole paise;
no rate fixed in the program; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 21 requirements, 19 new tables, 61 API operations, 9 permissions, about 14 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. Own-record operations take the person from the session, never from the request |
| II. Configuration Over Hardcoding | Pass | Leave types, weekly offs, salary parts, rates and limits are the school's settings with dates |
| III. Security and Privacy | Pass | Least data, encrypted identity and bank numbers, separate permissions for documents and salaries, every opening logged |
| IV. Governed AI | Pass | No AI |
| V. Financial Record Integrity | Pass | Leave entries, salaries, rates and letters are add-only. Approved slips are locked by the database |
| VI. Modular Monolith First | Pass | One new module using published interfaces |
| VII. Evidence Over Assumption | Pass | Legal figures are marked unverified and are not built in |
| VIII. Specification Before Code | Pass | Code waits for approval of the spec and this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  HR[hr] --> ID[identity]
  HR --> AC[academics]
  HR --> AT[attendance]
  HR --> AX[access]
  HR --> AU[audit]
```

Nothing else uses `hr`. The school can use the system without it.

### Changes to earlier features

| Part | Change |
|---|---|
| identity | `public.py` can end an account because its holder left |
| academics | `public.py` can list what a person teaches and end it on a date |
| attendance | `public.py` gives the holidays of a school and campus between two dates |
| access | Nine permissions and their standard roles |
| audit | New actions |

## Project Structure

```text
specs/009-staff-hr/
â”œâ”€â”€ spec.md, plan.md, research.md, data-model.md, quickstart.md
â”œâ”€â”€ contracts/{openapi.yaml,permissions.md}
â””â”€â”€ tasks.md               # created next by /speckit-tasks
backend/
â”œâ”€â”€ migrations/versions/   # 0029_staff.py, 0030_staff_permissions.py
â”œâ”€â”€ src/erp/modules/hr/
â”‚   â”œâ”€â”€ models.py
â”‚   â”œâ”€â”€ reach.py           # who may see whom, and "my record"
â”‚   â”œâ”€â”€ records.py         # staff records, corrections, documents
â”‚   â”œâ”€â”€ leave.py
â”‚   â”œâ”€â”€ attendance.py      # days and closing a month
â”‚   â”œâ”€â”€ calculation.py     # pay, no database
â”‚   â”œâ”€â”€ payroll.py         # prepare, approve, pay, advances
â”‚   â”œâ”€â”€ leaving.py         # last day, account, letters
â”‚   â”œâ”€â”€ reports.py
â”‚   â”œâ”€â”€ schemas.py
â”‚   â””â”€â”€ routes_*.py
frontend/src/features/hr/
e2e/tests/hr.spec.ts
```

**Structure Decision**: Extend the existing projects. `reach.py` and `calculation.py` are each the only place for their
risk: who sees a person's details, and how much is paid.

### Screens

| For | Screens |
|---|---|
| Any staff member | My record; my leave; my attendance; my salary slips |
| Office and leaders | Staff list; one staff record; leave to approve and who is away; day's attendance; month; letters |
| Payroll | Salary parts and rates; one person's salary and advances; a month; register and bank file |

## Testing approach

| Risk | Test |
|---|---|
| A person sees another's salary or documents | Every operation by another staff member, another campus and another organization (SC-003) |
| Approving one's own | Leave, attendance change, month |
| Wrong pay | Sums by hand: part month, joining, leaving, salary change, no pay days, limits, the half rule, professional tax slabs, too little salary for a recovery (SC-004) |
| An approved month changes | Every way through the program and direct statements on the database |
| Wrong balance | Holidays, half days, leave across two years, cancelling, two approvals at once |
| A person who left keeps access | Run the job with a moved clock; session open at the time (SC-005) |
| Earlier features break | All tests of features 001 to 008 still pass |
| Speed and accessibility | Load script with 500 staff; axe and keyboard journeys |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, settings, staff records and documents | 1 |
| 2 | Leave | 2 |
| 3 | Attendance and closing a month | 3 |
| 4 | Salary parts, rates, calculation, months and slips | 4 |
| 5 | Leaving and letters | 5 |
| 6 | Reports | 6 |
| 7 | Accessibility, speed, security review, demonstration data | All |

Steps 1 to 3 are usable without payroll.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| A rate or rule is wrong | High | High | Rates are confirmed by the school, every slip shows its base and rate, an accountant compares a month before use |
| The law changes during the year | Medium | Medium | Settings with dates; earlier months unchanged |
| Salary details leak | Low | High | Separate permissions, encryption, fresh confirmation, logging |
| Records do not match reality at the start | High | Medium | Opening leave balances and advances can be entered with a reason |

## Release gates

Those of the earlier features still apply, and before real salaries:

1. An accountant confirms the calculation with the school's figures for one full month, beside the present payroll.
2. A lawyer confirms the notice to staff and the retention periods.
3. An independent security review.

## Complexity Tracking

No constitution violations to justify.
