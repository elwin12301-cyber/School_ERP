# Implementation Plan: Transport

**Branch**: `feature/transport` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2027-01-02

**Input**: Feature specification from `/specs/011-transport/spec.md`

## Summary

Add one backend module, `transport`, for vehicles and crew, routes and stops, allocations, trips with boarding marks,
safety events, maintenance and the last known place of a vehicle. Charges go through fees, which gets a small public
interface. Notices go through communication, which learns two new things: a route as an audience, and "did not board"
as an automatic notice. Tracking is an adapter with an invented provider.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No new packages

**Storage**: PostgreSQL 18, existing file storage. Licence numbers and provider secrets encrypted with the server's key

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented people and the invented provider only

**Target Platform**: Linux containers; current browsers; the attendant's and family screens for phones first

**Project Type**: Web application

**Performance Goals**: A trip of 40 students marked in under 2 minutes (SC-002); screens within 2 seconds; a route
notice to 50 families leaves within 2 minutes (SC-005)

**Constraints**: Never more students than seats; no charge removed without a second person; a family sees only its own
child; off until a school turns it on; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 15 requirements, 13 new tables, 39 API operations, 5 permissions, about 9 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Forced row security on every table; crew and guardians are limited to their own route and child |
| II. Configuration Over Hardcoding | Pass | Amounts, one-way share, warning days and wording are the school's settings; tracking behind an adapter |
| III. Security and Privacy | Pass | Stops and marks are confidential; no location for families; only the last position is kept |
| IV. Governed AI | Pass | No AI |
| V. Record Integrity | Pass | Marks and safety events can only be added, enforced by the database; charges follow the fees rules |
| VI. Modular Monolith First | Pass | One new module using published interfaces |
| VII. Evidence Over Assumption | Pass | Vehicle rules are marked unverified and are recorded as checks, not decided by the system |
| VIII. Specification Before Code | Pass | Code waits for approval of this plan and the task list |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  TR[transport] --> FE[fees]
  TR --> ST[students]
  TR --> HR[staff records]
  TR --> AT[attendance]
  TR --> PO[portal]
  TR --> EV[core events]
  EV --> CO[communication]
  CO --> TR
  TR --> AD[tracking adapter]
```

`transport` does not use communication. It reports that something happened; communication asks transport who rides a
route and whether a missed bus is still so.

### Changes to earlier features

| Part | Change |
|---|---|
| fees | A fee head can be "managed by transport": plan charging and the mismatch list leave it alone. `public.py` charges a student for instalments and asks for reversals |
| communication | Audience "routes"; automatic event "did not board", sent at once |
| staff records | New `public.py`: staff of a school for choosing crew |
| attendance | `public.py` already says who is absent; used when a trip is closed |
| adapters | New `tracking/` with a base and an invented provider |
| access, audit | Five permissions and their roles; new actions |

## Project Structure

```text
specs/011-transport/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/{openapi.yaml,permissions.md}
└── tasks.md               # created next by /speckit-tasks
backend/
├── migrations/versions/   # 0034_transport.py, 0035_transport_permissions.py
├── src/erp/adapters/tracking/
└── src/erp/modules/transport/
    ├── models.py, schemas.py
    ├── reach.py           # who may see which route and child
    ├── fleet.py           # vehicles, crew, papers, maintenance
    ├── routes_plan.py     # routes, stops, allocations, seats
    ├── charges.py         # amounts and the link to fees
    ├── trips.py           # trips and marks, safety events
    ├── tracking.py        # devices and last position
    └── api_*.py
frontend/src/features/transport/
e2e/tests/transport.spec.ts
```

**Structure Decision**: Extend the existing projects. `reach.py` is the only place that decides who sees a child's
transport, and `charges.py` the only place that touches money.

### Screens

| For | Screens |
|---|---|
| Transport office | Vehicles and crew with papers due; routes and stops; allocations; today's trips; events; maintenance; vehicle places |
| Accounts | Amounts for each stop; charges that do not match |
| Attendant | Today's trip on a phone |
| Families | Transport of the child |
| Setup | Turn on, fee head, one-way share, warning days, tracking account |

## Testing approach

| Risk | Test |
|---|---|
| The wrong person sees a child's stop or marks | Every operation by another guardian, crew member, campus and organization (SC-003) |
| Too many students on a vehicle | Two allocations at the same moment; a smaller vehicle put on a full route (SC-004) |
| Wrong money | Start mid-year, change of stop, end, one direction; running twice; the plan's mismatch list stays clean |
| A false "did not board" | Child absent or on leave; mark corrected before sending |
| Marks lost or doubled | The same save sent twice |
| Records rewritten | Through the program and by direct statements on the database |
| Earlier features break | All tests of features 001 to 010 still pass |
| Accessibility | axe and phone journeys |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, settings, vehicles, crew, papers | 1 |
| 2 | Routes, stops, allocations, family view | 2 |
| 3 | Amounts and charges | 3 |
| 4 | Trips and marks, missed-bus notice | 4 |
| 5 | Route notices and safety events | 5 |
| 6 | Maintenance and vehicle places | 6, 7 |
| 7 | Accessibility, speed, reviews, demonstration data | All |

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| A child is marked on board by mistake | Medium | High | Marks show time and person; the guardian sees them; corrections keep history |
| No network on the road | High | Medium | Plain message and retry; the office can enter the trip later. Working without network is not part of this release |
| A charge stays after a child stops | Medium | Medium | Reversal asked for at once and listed until approved |
| Schools rely on the system as proof of safety | Medium | High | The screens say what is recorded, not that a vehicle is safe or lawful |

## Release gates

Those of the earlier features still apply, and before real children:

1. The school checks its state's rules for school vehicles; the system does not decide them.
2. A lawyer confirms what may be recorded about a child's travel and for how long.
3. An independent security review.

## Complexity Tracking

No constitution violations to justify.
