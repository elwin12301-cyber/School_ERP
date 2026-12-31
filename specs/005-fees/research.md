# Research: Fees

**Date**: 2026-12-31 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from features 001 to 004 stand and are not repeated. No new package is needed.

## R1. Money (FR-014, FR-029)

- **Decision**: Every amount is a whole number of paise, in the database, the API and the calculations. Percentages
  are rounded to the nearest paisa, half away from zero. Only the screen turns paise into ₹1,25,000.50.
- **Rationale**: Whole numbers never lose or gain a paisa.
- **Alternatives considered**: Decimal numbers (safe in the database, but a browser turns them into inexact ones).

## R2. Entries that cannot change (FR-013, SC-003)

- **Decision**: An account is a list of entries: charges, concessions, late fees, payments, refunds and reversals.
  Another table records which payment settles which charge. The application's database account may add rows to these
  tables, and may not change or delete them.
- **Rationale**: Even a programming mistake cannot rewrite the past.
- **Consequence**: Undoing an allocation adds a row with the opposite amount.
- **Alternatives considered**: A stored balance on each student (can drift away from the entries).

## R3. Balances are calculated (FR-014, SC-007)

- **Decision**: A balance is the sum of the entries. It is never stored.
- **Evidence**: Tested on 2026-12-31 with invented data for 5,000 students and five years: 750,000 charges, 300,000
  payments, 75,000 concessions and 735,000 allocations. One student's account took 1 ms. The overdue list of the
  whole school took **2.4 seconds**, above the target of 2 seconds.
- **Result of the build**: The background worker was not needed. Students who owe nothing are left out first, and one
  pass over a covering index replaced three joins. The whole school now takes 1.3 seconds
  ([validation](reviews/validation.md)).
- **Found while measuring**: PostgreSQL treats organization and school as unrelated, and therefore chose an index that
  read all entries of a school to check each payment. Migration 0016 starts that index with the school alone.

## R4. Two people, two clicks and lost connections (FR-011, SC-004)

- **Decision**: Recording money takes a short lock on the student's account. The request carries the balance that
  the person saw, and an identifier made when the form opened. A different balance is refused. The same identifier
  returns the first receipt.
- **Rationale**: The identifier stops doubles after a lost answer. The balance stops two collectors from settling the
  same due.

## R5. Receipt numbers without gaps (FR-009)

- **Decision**: The next number is taken from the school's settings inside the same transaction that saves the
  payment, while other collectors wait. If the save fails, the number was never used. Cancelled receipts keep their
  number.
- **Rationale**: Auditors ask about missing numbers. A database counter leaves gaps when a save fails.
- **Limit**: Receipts of one school are saved one after another. Each takes a few hundredths of a second.

## R6. What a receipt contains (FR-009)

- **Decision**: A receipt stores the names, class and amounts as they were. The page prints from the browser. Every
  printing is counted, and all after the first say "Copy".
- **Rationale**: A receipt must not change when a child changes class or name.
- **Alternatives considered**: PDF files made by the server (a new package, fonts for ten scripts, and stored files,
  for little gain now).

## R7. A second person approves (FR-015)

- **Decision**: One kind of request for concessions, reversals and refunds. Nothing changes in the account until it
  is approved. Approval checks everything again, then adds the entries. The database refuses a decision by the person
  who asked.
- **Rationale**: One screen and one rule for everything that gives money away.
- **Consequence**: An accountant cannot cancel a wrong receipt alone. Until approval, the receipt shows "cancellation
  asked for".
- **Exception**: A returned cheque needs no approval, because the bank decides it.

## R8. Plans and charges (FR-001 to FR-006)

- **Decision**: The instalments of a year are shared by all classes. A charge remembers its fee head, instalment and
  class. The database allows one unreversed charge for each student, head and instalment. Changing a plan never
  changes charges. A list shows the differences, and staff reverse or add charges.
- **Rationale**: Families were told an amount. It must not change silently.
- **Consequence**: Removing an instalment that was charged is refused.

## R9. Late fees (FR-022)

- **Decision**: The suggested late fee is calculated when an account is shown, from the rule and the days overdue. It
  becomes a charge only when a payment includes it. Leaving it out needs a reason, which the day's report lists.
- **Rationale**: No night-time job adds amounts that nobody asked for.

## R10. Closing the day (FR-019)

- **Decision**: Each payment belongs to the day it is recorded and to its collector. The date on a cheque or transfer
  is kept separately. Closing stores the expected and counted cash. After that, the collector can record nothing more
  for that day.
- **Rationale**: The cash box and the system can then be compared. Later corrections appear on the day they are made.

## R11. Students who move or leave

- **Decision**: An account belongs to a student at one school. Dues go with the student into the next year there. A
  transfer to another school of the organization starts a new account. People of the whole organization see the account
  of the latest school. Staff of the earlier school still see theirs.
- **Rationale**: Each school keeps its own money and receipts, and feature 003 hides the other school's part.

## R12. Which permissions require MFA

- **Decision**: Everything that creates or moves money, and every download, is administrative.
- **Consequence**: **Accountants must set up MFA**, as principals did with feature 003.
