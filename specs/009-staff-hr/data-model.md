# Data Model: Staff and Human Resources

**Date**: 2027-01-02 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

Conventions of features 001 to 008 apply. Every table is a customer table with forced row security. Amounts are whole
paise. **Add only** tables give the application no right to change or delete rows.

```mermaid
erDiagram
  STAFF ||--o{ STAFF_DOCUMENT : has
  STAFF ||--o{ LEAVE_REQUEST : asks
  STAFF ||--o{ LEAVE_ENTRY : balance
  STAFF ||--o{ STAFF_DAY : attends
  STAFF ||--o{ SALARY : earns
  STAFF ||--o{ ADVANCE : owes
  PAYROLL_MONTH ||--o{ SLIP : holds
  STAFF ||--o{ SLIP : gets
  STAFF ||--o{ LETTER : receives
```

| Table | Fields | Rules |
|---|---|---|
| hr_settings (versioned) | school_id, enabled, leave_year_month, number_prefix, next_number, teaching_offs, other_offs, day_basis | Off until turned on |
| staff (versioned) | school_id, campus_id, user_id, employee_number, full_name, born_on, gender, phone, email, address, emergency_name, emergency_phone, teaching, designation, department, employment_type, joined_on, qualifications, earlier_work, weekly_offs, left_on, leaving_reason, hand_back | Number unique in the school. `user_id` unique when set |
| staff_private (versioned) | staff_id, pan, bank_account, bank_code, fund_number, insurance_number | Encrypted |
| staff_corrections | staff_id, text, asked_at, decided_by, accepted, note | Not decided by the asker |
| staff_documents | staff_id, kind, file_key, media_type, size, expires_on, added_by | At most 30 |
| leave_types (versioned) | school_id, name, days_per_year, carry_over, half_days, paid, active | |
| leave_requests_staff (versioned) | staff_id, type_id, first_day, last_day, half, days, unpaid_days, reason, status (`waiting`, `approved`, `refused`, `withdrawn`, `cancelled`), asked_by, decided_by, note | No two that overlap. `decided_by` is another person |
| leave_entries (add only) | staff_id, type_id, leave_year, days (hundredths), kind (`grant`, `carried`, `taken`, `returned`, `adjusted`), request_id, reason, by | The balance is their sum |
| staff_days (versioned) | staff_id, on, status (`present`, `absent`, `half`, `late`), recorded_by | One for a person and day. Leave and holidays are worked out, not stored |
| staff_day_changes (versioned) | staff_id, on, old, new, reason, asked_by, decided_by, approved | Decided once, by another person |
| attendance_months | school_id, campus_id, month, closed_by, at | A change then needs `approved_by` |
| salary_parts (versioned) | school_id, name, kind (`earning`, `deduction`), wage, active | `wage`: counts for the wage base |
| salaries (add only) | staff_id, from_day, lines, by, at | The latest row not after a day is in force |
| rate_sets (add only) | school_id, kind (`fund`, `insurance`, `professional_tax`), from_day, values, confirmed_by, at | |
| advances (versioned) | staff_id, amount, monthly, given_on, reason, closed | Recovered amounts are read from approved slips |
| payroll_months (versioned) | school_id, month, status (`draft`, `approved`, `paid`), prepared_by, approved_by, paid_on, method, reference | One for a school and month. Approver is not the preparer |
| month_inputs | month_id, staff_id, income_tax, adjustments, advance_amount | Only while `draft` |
| slips | month_id, staff_id, days, lines, gross, deductions, net, employer | Locked by the database once approved |
| letters (add only) | staff_id, kind (`experience`, `relieving`), number, content, by, at | Number unique in the school |

## States of a month

```mermaid
stateDiagram-v2
  [*] --> draft: prepare
  draft --> draft: prepare again
  draft --> approved: another person approves
  approved --> paid: date and reference
```
