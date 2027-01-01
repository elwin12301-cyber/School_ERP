# Implementation Plan: Parent Portal and Online Payment

**Branch**: `feature/parent-portal` | **Date**: 2027-01-01 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2027-01-01, with Razorpay as the first provider

**Input**: Feature specification from `/specs/007-parent-portal/spec.md`

## Summary

Add two backend modules. `portal` gives guardians accounts and shows each of them only their own children. `payments`
connects each school's own provider account and enters money only after asking the provider itself. Families use a small,
phone-first part of the same web application. Razorpay is the first provider, and an invented one serves tests and demonstrations.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before, plus WeasyPrint and Noto fonts for PDF files, after a trial (R5)

**Storage**: PostgreSQL 18. Confirmed payments in tables that the application can add to, but not change. PDF files in the
existing file storage

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe, an invented provider. Invented data only

**Target Platform**: Linux containers; current browsers on phones first, then desktops

**Project Type**: Web application

**Performance Goals**: 95% of portal screens within 2 seconds with 1,000 guardians in 10 minutes (SC-007); receipt within 1
minute after confirmation (SC-009)

**Constraints**: One entry for each confirmed payment; access ends within 1 minute; no card data; WCAG 2.2 AA; all text
translatable

**Scale/Scope**: 36 requirements, 14 new tables, 42 API operations, 4 permissions, about 19 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Every table has `organization_id` and forced row security. Provider messages are tied to one account and proved with its secret. Each operation needs an isolation test |
| II. Configuration Over Hardcoding | Pass | Provider behind an adapter. Payment, part payments and lowest amount are settings of each school |
| III. Security and Children's Privacy | Pass | Access is given by staff for each child and checked on every request. A notice comes first. Secrets encrypted |
| IV. Governed AI | Pass | No AI in this feature |
| V. Financial and Academic Record Integrity | Pass | Only the provider's own answer confirms. Messages are signature-checked. The database makes a second entry impossible. Entries are never changed. No card data |
| VI. Modular Monolith First | Pass | Two modules, using only published interfaces. No new service |
| VII. Evidence Over Assumption | Pass | Provider facts cite their source. What was not confirmed is named (R5, R6, R11) and tried in the build |
| VIII. Specification Before Code | Pass | Code waits for approval of the spec and this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  PO[portal] --> ID[identity]
  PO --> ST[students]
  PO --> AT[attendance]
  PO --> EX[exams]
  PO --> FE[fees]
  PO --> PA[payments]
  PA --> FE
  PA --> AD[provider adapter]
  AD --> RZ[(Razorpay)]
  AD --> IN[(Invented provider)]
```

### How a payment is made

```mermaid
sequenceDiagram
  participant G as Guardian's phone
  participant S as System
  participant P as Provider
  G->>S: Pay these dues
  S->>S: Work out the amount from the account
  S->>P: Start an order
  S-->>G: Payment page
  G->>P: Pays on the provider's own form
  P-->>G: Back to the portal (not trusted)
  P->>S: Signed message (only a hint)
  S->>P: What is the state of this order?
  P-->>S: Captured, amount
  S->>S: Entry, allocations and receipt together, once
  G->>S: State? Confirmed, with the receipt
```

If the message never comes, a timer asks the same question.

### Changes to earlier features

| Part | Change |
|---|---|
| identity | Kind of account; letters; staff lists without guardians |
| access | New permissions; guardian accounts can hold no role |
| core | Access rules `guardian` and `provider`; background work without a person |
| students | Guardian links and a child's basic facts for families |
| attendance | Leave requests; a child's month for families |
| exams | A first `public.py`; release time; released cards and papers for families |
| fees | A first `public.py`; method `online`; refunds of one payment; chargebacks; entries without a person |
| Web server | Only the payment page may send a form to the provider (R11) |
| Contract test | Lists the operations that are not built yet |

## Project Structure

### Documentation (this feature)

```text
specs/007-parent-portal/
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
├── migrations/versions/  # 0019_portal.py, 0020_payments.py, 0021_portal_permissions.py
├── src/erp/adapters/
│   ├── pdf.py
│   └── payments/          # base.py, razorpay.py, invented.py
├── src/erp/modules/portal/
│   ├── models.py
│   ├── reach.py           # the only check of a guardian's access
│   ├── giving.py          # access for one guardian or a section
│   ├── letters.py
│   ├── notices.py
│   ├── family.py          # children, overview, attendance, results, papers
│   ├── money.py           # dues, receipts, starting a payment
│   ├── schemas.py
│   └── routes_*.py
├── src/erp/modules/payments/
│   ├── models.py
│   ├── setup.py           # account, secrets, settings
│   ├── attempts.py        # starting and following
│   ├── confirming.py      # the only file that turns a provider's answer into money
│   ├── refunds.py
│   ├── settlements.py
│   ├── problems.py
│   ├── messages.py
│   ├── jobs.py
│   ├── public.py
│   ├── schemas.py
│   └── routes_*.py
├── src/erp/modules/attendance/requests.py
├── src/erp/modules/exams/{public,releases}.py
├── src/erp/modules/fees/{public,online}.py
└── tests/                 # unit, integration, isolation and load, as before
frontend/src/
├── api/portal.d.ts        # generated from this feature's contract
├── features/family/       # loaded only for guardians
├── features/portal-access/
└── features/payments/
e2e/tests/{portal,payments}.spec.ts
```

**Structure Decision**: Extend the existing projects. `reach.py` and `confirming.py` are each the only place for their risk:
who sees a child, and what becomes money.

### Screens

| For | Screens |
|---|---|
| Families | Open the letter; privacy notice; overview of a child; attendance; results and card; exam papers; fees and receipts; choose what to pay; payment page; state of a payment; leave |
| School office | Access of a student and of a section; letters for printing; privacy notice; leave requests |
| Money | Connection and settings; online payments; settlements; differences |

## Testing approach

| Risk | Test |
|---|---|
| A guardian sees another child | Every family operation with: another child, withdrawn access, removed guardian, a child who left, another organization, a staff account (SC-004) |
| A guardian reaches staff screens | Every staff operation with a guardian account; giving a role by direct database write |
| Unpublished results leak | Every state and release time, also in counts, overview and files |
| More is shown than allowed | The complete content of every family answer is compared with a fixed list of fields |
| Double, lost or false payments | Messages repeated, late, in every order, unsigned, for another account; two workers at once; connection broken at every step (SC-003) |
| Wrong amount | Random accounts and payments, with dues changed meanwhile. The account must add up each time |
| Refund errors | Two people; more than paid; refused by the provider; refund and chargeback of the same payment |
| Secrets leak | Search of database, history, logs and answers for known test secrets (SC-005) |
| Letters guessed or stolen | Wrong code and digits, limits, expiry, use twice at the same moment |
| Fee rules broken | All tests of feature 005 still pass unchanged |
| Many visitors at once | 1,000 guardians in 10 minutes, with files (SC-007) |
| Accessibility | axe, keyboard, small phone, long and right-to-left names |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Trial of PDF files; tables, permissions, access rules | All |
| 2 | Access, letters, notice, guardian sign-in | 1 |
| 3 | Overview, attendance, results, papers, release time | 2 |
| 4 | Fees, receipts and files | 3 |
| 5 | Provider adapter, invented provider, connection and settings | 5 (first part) |
| 6 | Paying and confirming | 4 |
| 7 | Settlements and differences | 5 |
| 8 | Refunds and chargebacks | 7 |
| 9 | Leave requests | 6 |
| 10 | Use of the portal by class | 8 |
| 11 | Razorpay in test mode; accessibility, speed and security checks; demonstration data | All |

Steps 1 to 4 are a useful portal without payment. **Schools should not take online payments before step 8**, because a double
payment could not be returned the same way.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| The wrong adult gets a letter | Medium | High | Phone digits, given for each child, warning on restricted notes, handed over by staff |
| Razorpay works differently from its documentation | Medium | High | Everything about it is in one file. Tried in test mode before real use |
| No test account when step 11 starts | Medium | Medium | Everything else is built and tested with the invented provider. What was not tried is reported |
| PDF program does not work with Python 3.14 | Low | Medium | Trial first. Otherwise the print page |
| A form on the payment page leads somewhere else | Low | High | Only the provider's address is allowed, and only there. No program of the provider runs |
| Parents find it hard to open the account | Medium | Medium | Three fields, trial with parents, office sees who is waiting |
| The law requires more for children's data from May 2027 | Medium | High | Legal review before real use. Notice and access are already recorded |

## Release gates

Those of the earlier features still apply. This feature adds five before families use it:

1. A lawyer confirms the privacy notice and the legal basis for showing children's data to guardians.
2. An independent security review of access and payments.
3. The school has its own contract with the provider, and its accountant agrees with the settlement view.
4. Scenarios 4, 5 and 7 pass with the provider's test mode.
5. One small real payment and its refund, by the school itself.

## Complexity Tracking

No constitution violations to justify.
