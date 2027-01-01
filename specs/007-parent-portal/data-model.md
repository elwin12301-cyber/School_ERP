# Data Model: Parent Portal and Online Payment

**Date**: 2027-01-01 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

Those of features 001 to 006 apply. Every table is a customer table with forced row security. Amounts are whole paise.
**Add only** tables give the application no right to change or delete rows.

```mermaid
erDiagram
  USER ||--o{ PORTAL_ACCESS : "guardian account"
  GUARDIAN ||--o{ PORTAL_ACCESS : receives
  STUDENT ||--o{ PORTAL_ACCESS : "is seen"
  STUDENT ||--o{ LEAVE_REQUEST : about
  PUBLICATION ||--o| RESULT_RELEASE : "shown from"
  SCHOOL ||--o{ PAYMENT_ACCOUNT : connects
  PAYMENT_ACCOUNT ||--o{ PAYMENT_ATTEMPT : receives
  PAYMENT_ATTEMPT ||--o{ ONLINE_PAYMENT : "confirmed as"
  ONLINE_PAYMENT ||--|| FEE_ENTRY : "entered as"
  ONLINE_PAYMENT ||--o{ ONLINE_REFUND : returns
  PAYMENT_ACCOUNT ||--o{ SETTLEMENT : pays
  SETTLEMENT ||--o{ SETTLEMENT_LINE : contains
  PAYMENT_ACCOUNT ||--o{ PAYMENT_PROBLEM : reports
```

## Changes to existing tables

| Table | Change |
|---|---|
| users | `kind` (`staff`, `guardian`), `staff` for all existing. Cannot change |
| role_assignments | A database rule refuses guardian accounts |
| user_tokens | New purpose `guardian_letter`, and a count of wrong tries |
| fee_entries | Method `online`. Without collector and recording person only when it came from the provider. A refund can be cancelled only by the provider's refusal |
| fee_allocations, receipts | Recording person may be missing under the same rule |
| fee_requests | Method `online`, then `entry_id` names the payment to return |

## Portal (module `portal`)

| Table | Fields | Rules |
|---|---|---|
| portal_access (versioned) | guardian_id, student_id, user_id, fees, status (`active`, `withdrawn`), given_by, given_at, ended_at | Unique for guardian and student. One account for each guardian. The account is of kind `guardian` |
| portal_notices (add only) | school_id, number, text, written_by, at | Number unique in the school. The highest is shown |
| portal_notice_readings (add only) | notice_id, user_id, at | Unique together |

**Shown state**: `no_access`, `waiting` (never activated), `active`, `withdrawn`, `ended` (left more than 90 days ago). Worked
out when read.

## Attendance and exams

| Table | Fields | Rules |
|---|---|---|
| leave_requests (versioned) | student_id, school_id, first_day, last_day, kind, note, status, asked_by, decided_by, decided_at, answer, leave_id | At most 366 days. `leave_id` only when accepted. A refusal needs an answer |
| result_releases (versioned) | publication_id, release_at, set_by | One for each publication. Fixed once the time has passed |

```mermaid
stateDiagram-v2
  [*] --> waiting: guardian asks
  waiting --> accepted: staff, leave is recorded
  waiting --> refused: staff, with a reason
  waiting --> withdrawn: guardian
```

## Payments (module `payments`)

| Table | Fields | Rules |
|---|---|---|
| payment_accounts (versioned) | school_id, provider, key_id, encrypted secrets, earlier message secret and its end, test, status (`unchecked`, `working`, `replaced`), checked_at | One that is not `replaced` for each school. Replaced ones stay for refunds |
| payment_settings (versioned) | school_id, online, part_payments, lowest_amount | `online` needs a working account |
| payment_attempts | account_id, school_id, student_id, user_id, amount, lines (dues and amounts), status, tried (the provider knows a payment without a result yet), order_id, next_check_at, expires_at | Order unique in the account. Amount above 0 and equal to its lines |
| provider_messages | account_id, event_id, kind, order_id, received_at, done_at | Event unique in the account. Only proved ones are stored. No card or contact details |
| online_payments (add only) | attempt_id, account_id, provider_payment_id, entry_id, amount, way (such as `upi`), paid_at, confirmed_at | Provider's number unique in the account. One entry each |
| online_refunds (versioned) | online_payment_id, request_id, kind (`refund`, `chargeback`), entry_id, amount, status, provider_refund_id, sent_at, done_at | The sum not cancelled is not above the payment |
| settlements | account_id, provider_settlement_id, bank_reference, settled_on, payments, refunds, charges, tax, amount | Provider's number unique in the account |
| settlement_lines | settlement_id, kind, provider number, amount, charge, tax, online_payment_id, online_refund_id | Provider's number unique in the settlement and kind |
| payment_problems (versioned) | account_id, kind, attempt_id, provider number, amount, found_at, status (`open`, `done`), note, done_by | One open problem of a kind for the same thing |

### Attempt

```mermaid
stateDiagram-v2
  [*] --> started: order made at the provider
  started --> confirmed: provider says captured
  started --> failed: cancelled, or provider says failed
  started --> expired: 3 days without an answer
  failed --> confirmed: provider says captured later
  expired --> confirmed: found by settlements
```

`confirmed` never changes. The guardian sees `started` as "being checked" after returning.

### Refund

```mermaid
stateDiagram-v2
  [*] --> sending: approved by a second person, entered in the account
  sending --> sent: provider accepted it
  sent --> done: provider returned the money
  sending --> refused
  sent --> refused: linked entry cancels the refund
```

## Always true

1. Every `online_payments` row has one fee entry, and every `online` payment entry has one row here.
2. The entry, its allocations, the receipt and the row are saved together, or not at all.
3. A balance is still the sum of its entries (feature 005).
4. No table holds a card number, UPI address, bank account of a family, or a readable secret.
5. Every guardian request goes through one check of access (R3).
