# Implementation Plan: Inventory and assets

**Branch**: `feature/inventory` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Status**: Waiting for approval by the project owner

**Input**: Feature specification from `/specs/013-inventory-assets/spec.md`

## Summary

Add one backend module, `inventory`, for stores and stock, suppliers and purchasing with two levels of approval, assets
with their history, maintenance, disposal, verification and reports. It uses staff records for the people who receive
things and hold assets. No money moves and no fees are charged.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No new packages

**Storage**: PostgreSQL 18

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented people and things only

**Target Platform**: Linux containers; current browsers; storekeeper screens for a computer, all usable on a phone

**Project Type**: Web application

**Performance Goals**: Issue five items in under a minute (SC-001); search 10,000 assets within 2 seconds (SC-004)

**Constraints**: No balance below zero; entries only added; no one decides their own request; off until a school turns it
on; WCAG 2.2 AA; all text translatable

**Scale/Scope**: 20 requirements, 19 new tables, 53 API operations, 7 permissions, 1 new role, about 10 screens

There are no unresolved clarifications. Decisions are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Forced row security on every table; campus reach on every operation |
| II. Configuration Over Hardcoding | Pass | Approval limit, categories, units and reorder levels are the school's |
| III. Security and Privacy | Pass | No supplier bank details; staff see only their own issues and assets |
| IV. Governed AI | Pass | No AI |
| V. Record Integrity | Pass | Stock and asset history are only added; corrections give a reason |
| VI. Modular Monolith First | Pass | One new module using published interfaces |
| VII. Evidence Over Assumption | Pass | Tax, audit, disposal and retention rules are marked unverified |
| VIII. Specification Before Code | Pass | Code waits for approval of this plan and the task list |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Project Structure

```text
specs/013-inventory-assets/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/{openapi.yaml,permissions.md}
└── tasks.md               # created next
backend/
├── migrations/versions/   # 0038_inventory.py, 0039_inventory_permissions.py
└── src/erp/modules/inventory/
    ├── models.py, schemas.py, api.py
    ├── reach.py           # who may see and change what
    ├── stock.py           # the only code that changes a balance
    ├── purchasing.py      # requests, orders, receipts, invoices
    ├── assets.py          # register, moves, work, disposal
    ├── checks.py          # counts and scans
    └── report.py
frontend/src/features/inventory/
e2e/tests/inventory.spec.ts
```

**Structure Decision**: Extend the existing projects. `stock.py` alone changes balances.

### Changes to earlier features

| Part | Change |
|---|---|
| access | Seven permissions, the Storekeeper role, and additions to standard roles |
| staff records | A public list of department names; staff found by name or number (already present) |
| audit | New actions |
| frontend | The label drawing of the library is moved to shared components; menu and home page gain inventory |

### Screens

| For | Screens |
|---|---|
| Storekeeper | Stores and stock, issue and return; items; suppliers; orders and receiving; assets; checks |
| Approver | Requests, disposals and count differences waiting |
| Accountant | Invoices |
| All staff | Ask to buy; my issued things |
| Setup | Turn on and approval limit |

## Testing approach

| Risk | Test |
|---|---|
| Balance below zero or wrong | Two issues of the last item at the same moment; balance equals entries (SC-002) |
| Self-approval | Requester, first and second approver must differ (SC-003) |
| Money beyond approval | Order above the approved total; changed request |
| Seen by the wrong person | Every operation by another campus, school and organization |
| Earlier features break | All tests of features 001 to 012 still pass |
| Accessibility | axe and a journey through buying, issuing and an asset |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, role, settings, items, stores, opening stock, issue and return | 1 |
| 2 | Suppliers, requests, approvals, orders, receipts, invoices | 2 |
| 3 | Assets, labels, moves, leavers | 3 |
| 4 | Faults, work, disposal | 4 |
| 5 | Counts, scans, reports, own page | 5 |
| 6 | Screens checked for accessibility, demonstration data, reviews | All |

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| Opening stock is entered wrongly | High | Medium | Import checks every row; corrections keep history; first count finds the rest |
| A small school has no second approver | Medium | Medium | The limit can be set high; the two-person rule stays |
| The feature is large (53 operations) | High | Medium | Deliver and commit step by step; stock and buying work before assets |

## Release gates

Those of the earlier features still apply, and before real use: an auditor confirms which purchase and disposal records
must be kept, and an independent security review.

## Complexity Tracking

No constitution violations to justify.
