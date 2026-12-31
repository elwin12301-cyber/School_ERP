# Data Model: Fees

**Date**: 2026-12-31 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

Those of features 001 to 004 apply. Every table is a customer table with forced row security. Amounts are whole
numbers of paise. Tables marked **add only** give the application no right to change or delete rows.

```mermaid
erDiagram
  SCHOOL ||--o{ FEE_HEAD : defines
  ACADEMIC_YEAR ||--o{ FEE_INSTALMENT : "divided into"
  FEE_HEAD ||--o{ FEE_AMOUNT : "costs"
  FEE_INSTALMENT ||--o{ FEE_AMOUNT : "due with"
  STUDENT ||--o{ FEE_ENTRY : owes
  FEE_ENTRY ||--o{ FEE_ALLOCATION : "settled by"
  FEE_ENTRY ||--o| RECEIPT : "proved by"
  STUDENT ||--o{ FEE_REQUEST : about
  FEE_REQUEST ||--o{ FEE_ENTRY : "adds when approved"
  USER ||--o{ DAY_CLOSING : closes
```

## Setup

| Table | Fields | Rules |
|---|---|---|
| fee_settings (versioned) | school_id, receipt_prefix, next_receipt, cheque_return_charge, late rule | One row for each school |
| fee_heads (versioned) | school_id, name, applies_to (`everyone`, `new_students`, `optional`), status | Name unique in the school. `applies_to` never changes |
| fee_plans (versioned) | year_id | One version for the plan of a year |
| fee_instalments | year_id, name, due_on | Name and date unique in the year |
| fee_amounts | year_id, class_id, fee_head_id, instalment_id, amount | Unique together, same school. Above zero |
| concession_kinds (versioned) | school_id, name, status | Name unique in the school |
| optional_fees | student_id, school_id, year_id, fee_head_id | Chosen optional fees |

"New students" are those whose admission at the school began in the academic year.

## Accounts

### fee_entries (add only)

| Field | Rules |
|---|---|
| school_id, campus_id, student_id | The campus of the student on that day |
| kind | `charge`, `late_fee`, `concession`, `payment`, `refund` or `reversal` |
| amount | Not zero. Positive for charges, late fees and refunds; negative for concessions and payments. A reversal has the opposite of its entry |
| on | The day it was recorded. Today, never a closed day of the person |
| fee_head_id, year_id, class_id, instalment_id, due_on | For charges and late fees |
| charge_id | The charge that a concession or late fee belongs to |
| reverses_id | The entry that a reversal cancels. Unique, so nothing is reversed twice |
| method, reference, instrument_date, bank, payer, received_on | For payments and refunds |
| request_id, reason, recorded_by, recorded_at | Reason required for single charges and everything approved |

The database allows one charge for each student, fee head and instalment, unless the earlier one was reversed.

### fee_allocations (add only)

`payment_id`, `charge_id`, `amount` (negative when undone), `recorded_by`, `recorded_at`. Both entries belong to the
same student and school.

Always true, checked with the account locked:

- What is left of a charge = charge + concessions - allocations, and is never below zero.
- What is left of a payment = payment - allocations - refunds, and is never below zero. This is the advance.
- Balance = sum of all entries of the student at the school.

### receipts (add only) and receipt_prints (add only)

`school_id`, `number` (unique in the school, unbroken), `payment_id` (unique) and the content as printed: names, class,
lines, method, balance and collector. A receipt is cancelled when its payment is reversed. `receipt_prints` counts
printings.

### cheque_results (add only)

`payment_id` (unique), `result` (`cleared` or `returned`), `on`, `note`. A returned cheque adds a reversal, and the
charge of the school if chosen.

## Requests

### fee_requests (versioned)

| Field | Rules |
|---|---|
| student_id, school_id, kind | `concession`, `reversal` or `refund` |
| details | Kind of concession, charges, percent or amount, later charges, last date, entry, method |
| reason, asked_by, asked_at | Required |
| status | `waiting`, `approved`, `refused` or `withdrawn` |
| decided_by, decided_at, note | Never the person who asked. A refusal needs a note |

```mermaid
stateDiagram-v2
  [*] --> waiting: ask
  waiting --> approved: second person, entries are added
  waiting --> refused: second person, with a note
  waiting --> withdrawn: the person who asked
```

### concession_grants

An approved concession that also applies to later charges: `student_id`, `year_id`, `fee_head_id`, `percent` or
`amount`, `until`, `request_id`. When a later charge is made, its concession is added with it.

## Following up and closing

| Table | Fields | Rules |
|---|---|---|
| fee_follow_ups (add only) | student_id, school_id, result, note, promised_on, recorded_by, recorded_at | |
| day_closings (add only) | school_id, user_id, on, expected by method, counted_cash, note | Unique for person and day. A difference needs a note |

## Which charges a payment settles

Unless staff choose, allocation goes by due date, then instalment, then fee head name. A late fee is settled with the
charge it belongs to. Money that is left stays on the payment as an advance.

## Requirement coverage

| Requirements | Where |
|---|---|
| FR-001 to FR-003 | fee_heads, fee_instalments, fee_amounts |
| FR-004 to FR-006 | fee_entries, optional_fees |
| FR-007 to FR-012 | fee_entries, receipts. No field for card numbers or PINs |
| FR-013, FR-014 | Add-only tables; balance as a sum |
| FR-015 to FR-017 | fee_requests, cheque_results |
| FR-018 | Overdue calculation, fee_follow_ups |
| FR-019 to FR-021 | day_closings; reports from the entries |
| FR-022 | fee_settings, late fee entries |
| FR-024 to FR-028 | [permissions.md](contracts/permissions.md); audit events; row security |
