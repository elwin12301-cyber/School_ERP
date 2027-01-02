# Implementation Plan: Library

**Branch**: `feature/library` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Status**: Waiting for approval by the project owner

**Input**: Feature specification from `/specs/012-library/spec.md`

## Summary

Add one backend module, `library`, for titles and copies, borrowing rules, loans, reservations, fines, stock checks,
digital items and reports. Student fines go through fees, as transport charges do. Due, overdue and ready messages go
through communication. Labels are drawn in the browser.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No new packages

**Storage**: PostgreSQL 18, existing file storage for digital items

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented people and books only

**Target Platform**: Linux containers; current browsers; the family screens for phones first, the desk for a computer

**Project Type**: Web application

**Performance Goals**: Lend or return in under 15 seconds (SC-001); search of 20,000 titles within 2 seconds (SC-002)

**Constraints**: One copy on one loan; a family sees only its own child; no charge removed without a second person; off
until a school turns it on; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 18 requirements, 10 new tables, 43 API operations, 4 permissions, about 8 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Forced row security on every table; guardians and staff see only their own |
| II. Configuration Over Hardcoding | Pass | Limits, days, fines and holidays are the school's settings |
| III. Security and Privacy | Pass | Borrower names only to the desk; no book titles in fee entries or messages |
| IV. Governed AI | Pass | No AI |
| V. Record Integrity | Pass | Loan corrections are only added; charges follow the fees rules |
| VI. Modular Monolith First | Pass | One new module using published interfaces |
| VII. Evidence Over Assumption | Pass | Retention and copyright points are marked unverified |
| VIII. Specification Before Code | Pass | Code waits for approval of this plan and the task list |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  LI[library] --> FE[fees]
  LI --> ST[students]
  LI --> HR[staff records]
  LI --> AT[attendance calendar]
  LI --> PO[portal]
  LI --> EV[core events]
  EV --> CO[communication]
  CO --> LI
```

### Changes to earlier features

| Part | Change |
|---|---|
| fees | "Managed by" gains `library`. Choosing a head for one feature must no longer clear the other's. A new public function charges a single fine |
| communication | Automatic events "book due", "book overdue", "book ready", to guardians or to the staff borrower |
| staff records, students | Public functions to find borrowers by name or number and to say who has left |
| attendance | The existing holiday calendar is read, so that holidays can be left out of fines |
| access, audit | Four permissions and their roles (the librarian role gains them); new actions |

## Project Structure

```text
specs/012-library/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/{openapi.yaml,permissions.md}
└── tasks.md               # created next by /speckit-tasks
backend/
├── migrations/versions/   # 0036_library.py, 0037_library_permissions.py
└── src/erp/modules/library/
    ├── models.py, schemas.py
    ├── reach.py           # who may see which borrower
    ├── catalogue.py       # titles, copies, import, stock checks
    ├── lending.py         # rules, loans, reservations
    ├── fines.py           # amounts and the link to fees
    ├── digital.py         # files and links
    ├── public.py          # for communication
    └── api_*.py
frontend/src/features/library/
e2e/tests/library.spec.ts
```

**Structure Decision**: Extend the existing projects. `reach.py` alone decides who sees a borrower, and `fines.py` alone
touches money.

### Screens

| For | Screens |
|---|---|
| Desk | Lend and return; borrower card; overdue, waiting and leavers; fines |
| Librarian | Catalogue and copies with import and labels; stock check; digital items; reports |
| Setup | Turn on, fee head, borrowing rules |
| Staff | My library |
| Families | Library of the child, search and reserve |

## Testing approach

| Risk | Test |
|---|---|
| Borrowing seen by the wrong person | Every operation by another guardian, staff member, campus and organization (SC-004) |
| One copy lent twice | Two loans at the same moment (SC-003) |
| Wrong fine | Holidays, highest amount, renewal, return on the due day (SC-005) |
| Wrong money | Fine charged once; waiver needs a second person; transport's fee head stays its own |
| Queue unfair | Return with a queue; hold expires; borrower leaves |
| Earlier features break | All tests of features 001 to 011 still pass |
| Accessibility | axe and phone journeys |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, settings, catalogue, import, labels | 1 |
| 2 | Loans, returns, renewals, leavers | 2 |
| 3 | Fines, lost and damaged | 3 |
| 4 | Reservations, messages, family and staff views | 4 |
| 5 | Stock check, reports, digital items | 5 |
| 6 | Accessibility, speed, reviews, demonstration data | All |

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| A school shares a file it may not | Medium | High | The person adding it confirms the right; it is recorded and can be removed at once |
| The wrong copy is recorded | Medium | Low | The desk shows title and borrower after each scan; corrections keep history |
| An old catalogue is messy | High | Medium | Import checks every row before saving anything |

## Release gates

Those of the earlier features still apply, and before real use: the school confirms its right to every digital item, a
lawyer confirms how long borrowing history may be kept, and an independent security review.

## Complexity Tracking

No constitution violations to justify.
