# Data Model: Library

All tables have `id`, `organization_id` with forced row security, and the usual times and version where changed.

| Table | Holds | Rules in the database |
|---|---|---|
| `library_settings` | school: enabled, fee_head_id, student and staff rules (books, days, renewals, fine per day, highest fine), skip_holidays, hold_days | one per school |
| `library_titles` | school, name, authors, subject, language, isbn, publisher | |
| `library_copies` | title_id, campus_id, number, state (available, on_loan, held, lost, damaged, withdrawn), price, reason | number unique in the school |
| `library_loans` | copy_id, student_id or staff_id, lent_on, due_on, renewals, returned_on, ended_as | one borrower; one open loan per copy |
| `library_loan_changes` | loan_id, what, earlier value, reason, by | only added |
| `library_reservations` | title_id, campus_id, student_id or staff_id, asked_at, copy_id, held_until, state | one live request per borrower and title |
| `library_charges` | loan_id, kind (late, lost, damaged), amount, state (open, charged, paid, waiting, waived), fee_entry_id, asked_by, decided_by | decider differs from asker |
| `library_stock_checks` | campus_id, started_on, closed_at | one open per campus |
| `library_stock_seen` | check_id, copy_id | once each |
| `library_digital` | school, name, subject, file_key or link, staff, families, confirmed_by, removed_at | file or link, at least one audience |

## Changes

- `fee_heads.managed_by`: also `library`.
- `comm`: events `book_due`, `book_overdue`, `book_ready`.

## States

- Copy: available, on loan, held. Lost, damaged and withdrawn copies cannot be lent; a lost copy may be found again.
- Charge of a student: charged, then waived only by the fees reversal. Of a staff member: open, then paid, or waiting
  and waived.
