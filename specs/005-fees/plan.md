# Implementation Plan: Fees

**Branch**: `005-fees` (not created; work is on `main`) | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2026-12-31

**Input**: Feature specification from `/specs/005-fees/spec.md`

## Summary

Add one backend module, `fees`, and its screens. Schools set up their own fees, charge students, collect at the office
with numbered receipts, follow up dues and close each day. A second person approves everything that gives money away.
Nothing new is installed, and no money passes through the system.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No additions

**Storage**: PostgreSQL 18. Accounting tables that the application can add to, but not change

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented data only

**Target Platform**: Linux containers; current browsers on phones and desktops; printing from the browser

**Project Type**: Web application

**Performance Goals**: 95% of screens within 2 seconds with 5,000 students and five years of accounts (SC-007)

**Constraints**: Balances exact to the paisa; no double payments or receipt numbers; nothing recorded is changed; WCAG
2.2 AA; all text translatable

**Scale/Scope**: 29 requirements, 16 tables, 34 API operations, 7 permissions, about 10 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. Each operation needs an isolation test |
| II. Configuration Over Hardcoding | Pass | Fee heads, plans, concessions, late fees and receipt numbers are data of each school |
| III. Security and Children's Privacy | Pass | Seven permissions, denied by default. No card data. Dues never block a child |
| IV. Governed AI | Not applicable | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Entries cannot be edited or deleted, by database rights. Corrections are linked entries. Saves are safe to repeat. No online payments, so no provider to verify yet |
| VI. Modular Monolith First | Pass | One new module, using only published interfaces |
| VII. Evidence Over Assumption | Pass | Tax and state limits are marked as unverified and not applied. Speed was measured, and one risk is open (R3) |
| VIII. Specification Before Code | Pass | Code waits for approval of the spec and this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  FE[fees] --> ST[students]
  FE --> AC[academics]
  FE --> AS[access]
  FE --> OR[organizations]
  FE --> AU[audit]
  AC -. "asks registered modules" .-> FE
  L[Later: parent portal with online payment] -.-> FE
```

### How a payment is saved

1. Check the permission, the student and that the collector's day is open.
2. Lock the account, and refuse if the balance is not the one on the screen.
3. Add late fees that were accepted, the payment and its allocations.
4. Take the next receipt number and store the receipt.
5. Save everything together with the audit event. The same request sent again returns the same receipt.

### What needs a second person

| Action | One person | Second person approves |
|---|---|---|
| Charge, collect, returned cheque, call | Yes | |
| Concession, reversal of a receipt or charge, refund | | Yes |

### Small changes to earlier features

| Part | Change |
|---|---|
| students | `public.py` also gives a student's class, admissions at a school and search for the fee office |
| academics | Fees are considered before a class, instalment year or its dates change |
| access, audit | New permissions, actions, and amounts hidden from readers without the permission |
| Student page | A link to the fee account for those who may see it |
| Contract test | Lists the operations that are not built yet |

## Project Structure

### Documentation (this feature)

```text
specs/005-fees/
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
├── migrations/versions/  # 0014_fees.py, 0015_fee_permissions.py, 0016_fee_indexes.py
├── src/erp/modules/fees/
│   ├── models.py          # the 16 tables
│   ├── rules.py           # pure rules: money, allocation, late fees, words for amounts
│   ├── ledger.py          # the only file that adds entries and allocations
│   ├── setup.py           # settings, heads, plans, concession kinds
│   ├── charging.py        # applying plans, optional fees, single charges, mismatches
│   ├── collecting.py      # payments, receipts, advances, cheques
│   ├── requests.py        # asking and approving
│   ├── following_up.py    # overdue list and calls
│   ├── closing.py         # the day of a collector
│   ├── reports.py
│   ├── registration.py    # answers for academics
│   ├── schemas.py
│   └── routes_*.py
└── tests/                 # unit, integration, isolation and load, as before
frontend/src/
├── api/fees.d.ts          # generated from this feature's contract
└── features/fees/
e2e/tests/fees.spec.ts
```

**Structure Decision**: Extend the existing projects. Only `ledger.py` writes to the accounting tables, so the rules that
keep balances right are in one place.

### Screens

| Screen | Contents |
|---|---|
| Fees | Find a student, requests waiting, my day |
| Account | Dues, collect, entries, ask for a change |
| Collect | Amount, method, what it settles, brothers and sisters |
| Receipt | For printing, with the amount in words |
| Fee setup | Heads, instalments, amounts of each class, copy, concession kinds, late fees |
| Charge a class | Preview, confirm, students that do not match |
| Requests | Waiting and decided, approve or refuse |
| Overdue | By class or campus, contacts, calls and promised dates |
| My day | Totals by method, counted cash, close |
| Reports | Period, grouping, download |

## Testing approach

| Risk | Test |
|---|---|
| A balance is wrong | Thousands of random sequences of charges, payments, concessions, reversals and refunds, compared after each step with a second, simple calculation (SC-003) |
| Someone rewrites the past | Direct database attempts to change or delete entries, receipts and closings must fail |
| Double payment or number | The same request many times, and many collectors at once; break the connection before and after saving (SC-004) |
| Gaps in receipt numbers | Fail saves at every step, then check the series |
| Money given away alone | Every role and every way to approve one's own request, also by direct database write |
| Fees shown to the wrong person | Existing operation-by-operation tests with a case for each of the 34 operations; every role on student pages, lists, files and history |
| Rounding | Percentages and instalments that do not divide evenly; totals always match |
| Reports that disagree | Every total compared with the receipts for random periods |
| Slow lists | Five years of 5,000 students (R3, SC-007) |
| Late fees | Days before, on and after the limit, maximum, and a leap day |
| Accessibility and print | axe, keyboard, phone size, long and right-to-left text; receipt on A4 and half a page |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, ledger with its random test | All |
| 2 | Fee heads, instalments and plans | 1 |
| 3 | Charging | 2 |
| 4 | Collecting and receipts | 3 |
| 5 | Accounts and overdue list | 4 |
| 6 | Requests: concessions, reversals, refunds, cheques | 5, 6 |
| 7 | Closing and reports | 7 |
| 8 | Late fees | 8 |
| 9 | Accessibility, speed and security checks | All |

The first five steps can be demonstrated. **Schools should not use it before step 6**, because mistakes could not be
corrected.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| An error in the ledger produces wrong balances | Low | High | One file, random tests against a second calculation, database rights that prevent changes |
| The overdue list of a large school is too slow | Medium | Medium | Solved during the build: 1.3 seconds for the whole school (R3) |
| Small schools have nobody to approve | Medium | Medium | Explain it at setup, and show who may approve. A principal or second administrator is enough |
| Schools' fee rules do not fit the plan model | Medium | High | Try it with the fee sheets of two or three schools before the build is finished |
| Accountants are surprised by MFA | High | Low | Release notes. The setup screens exist |
| Tax or state limits are overlooked | Medium | High | Stated in the spec, the README and the setup screen. Needs an accountant |

## Release gates

Those of the earlier features still apply. This feature adds two before real money is recorded:

1. An accountant confirms the receipt, tax questions, and how long accounts are kept.
2. A daily backup that has been restored successfully, with accounts compared before and after.

## Complexity Tracking

No constitution violations to justify.
