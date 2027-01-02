# Research and Decisions: Library

**Date**: 2027-01-02

## R1. One module

- **Decision**: One module `library`. Communication may use it; it does not use communication.

## R2. Student fines go through fees

- **Decision**: The school names one optional fee head for library charges, marked "managed by library". A fine is a
  single charge with no instalment, in the current year, with no concession. Its text never names the book.
- **Finding**: `fees.transport.use_head` clears the mark on every other head, so it must be limited to its own.
- **Removing**: A reversal is asked for and a second person decides, as for any charge. A paid fine is refunded with the
  fees screens.

## R3. Staff fines stay in the library

- **Decision**: Kept on the library charge: open, paid (with who and when), or waived after a second person approves.

## R4. One copy, one loan

- **Decision**: The database allows one open loan for a copy. The copy row is locked while lending and returning.

## R5. Reservations

- **Decision**: A queue for a title at a campus, in the order asked. A returned copy is held for the first for the set
  number of days; a daily job passes lapsed holds on. A held copy can be lent only to that person.

## R6. Labels

- **Decision**: Code 128 barcodes of the copy number, drawn in the browser and printed. Common laser scanners and camera
  scanners both read them. No new package.
- **Alternatives**: QR codes (the package is present, but simple laser scanners cannot read them).

## R7. Import

- **Decision**: One file of up to 5,000 rows. Sent once to check and again to save; the same checks run both times.
  Nothing is saved if any row has a fault.

## R8. Messages

- **Decision**: "Due" the day before, "overdue" the day after, "ready" when a copy is held. Once each. The school turns
  each on. Messages give the date, not the title, because other staff can see message records.

## R9. Digital items

- **Decision**: A PDF or image file within the existing upload limit, or an `https` link. Files are served only through
  the system after a check of the audience. The adder confirms the right to share.
