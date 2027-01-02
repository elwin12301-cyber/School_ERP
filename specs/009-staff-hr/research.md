# Research and Decisions: Staff and Human Resources

**Date**: 2027-01-02

## R1. A staff record is not an account

- **Decision**: `staff` records with an optional, unique link to a user of feature 001.
- **Rationale**: Many school workers never sign in, and accounts of guardians must stay apart.
- **Alternatives**: Extend the user table (would need accounts for everyone); require an account.

## R2. One module

- **Decision**: One module `hr`.
- **Rationale**: Attendance and leave only exist to serve each other and pay.
- **Alternatives**: Separate payroll module: more interfaces with no present need.

## R3. Calculation without a database

- **Decision**: `calculation.py` takes salary, days, rates and typed amounts and returns lines. Amounts in paise.
- **Order**: Earnings by days employed; days without pay; wage base with the half rule; provident fund on the base up to
  the limit; state insurance if within the limit; professional tax by slab; typed income tax; recovery of advances.
- **Days**: A day without pay is the monthly amount divided by the school's choice: days of the month, 30, or 26.
- **Rounding**: Each deduction to a whole rupee. The school chooses nearest or upwards for each kind.
- **State insurance**: Once a person is covered in April to September or October to March, cover goes on to the end of
  that period. This rule is **unverified**.
- **Too little salary**: Advances are recovered only as far as the net stays zero or more; the rest stays owed.

## R4. Rates are rows with a date

- **Decision**: Add-only rate sets for provident fund, state insurance and professional tax, each confirmed by a person.
  Forms start empty. The legal figures of the specification are shown as unverified hints only.
- **Rationale**: FR-011. A wrong built-in figure would be trusted.

## R5. Locking a month

- **Decision**: A month is `draft`, `approved`, `paid`. Draft slips are made again at will. The database refuses any
  change to slips of an approved month, and the month keeps the rates and inputs it used.
- **Alternatives**: Check only in the program: one mistake would change history.

## R6. Identity and bank numbers

- **Decision**: PAN, bank account and the fund and insurance numbers are encrypted with the key already used for
  secrets, shown masked, and shown whole only to those who run payroll after a fresh confirmation.

## R7. Working days of staff

- **Decision**: Holidays come from the school calendar of feature 004. Weekly days off are set for teaching and other
  staff in this module, and can be changed for one person.
- **Rationale**: Drivers and guards often work when classes do not.

## R8. Ending access

- **Decision**: Saving a last working day queues a job for the start of the next day. The job checks the date again,
  then ends the account, its sessions and roles and its teaching. The last organization administrator cannot be given a
  last day.
- **Alternatives**: A nightly sweep: depends on somebody signing in.

## R9. Documents

- **Decision**: The file storage, scanning and picture redrawing of feature 003. PDF or picture up to 10 MB.

## R10. Bank file

- **Decision**: A spreadsheet with name, account, bank code and net amount. Each bank has its own layout, so no bank's
  layout is claimed.

## R11. Retention

- **Decision**: Nothing of staff is deleted automatically in this release. The periods in the specification are proposals
  that need advice, and deleting records of pay too early cannot be undone.
- **Open**: Automatic deletion after legal advice, before 8 years have passed for anyone.

## R12. Speed

- **Estimate**: 500 staff give about 13,000 attendance rows a month. Preparing a month is 500 slips in one request, and
  needs no background job. To be measured.
