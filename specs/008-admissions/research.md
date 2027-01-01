# Research: Admissions

**Date**: 2027-01-02 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from features 001 to 007 stand. Legal facts and their sources are in the specification.

## R1. How a family comes back (FR-005, FR-011)

- **Decision**: The number, such as `ADM-2027-0001`, and a code of 12 characters without look-alikes. Only a hash of the
  code is kept. Together they open an applicant session: a cookie for one application that ends after 30 minutes without
  use. Five wrong tries on a number block it for an hour, and one address that fails on many numbers is slowed down. The
  answer is the same for a wrong number and a wrong code.
- **A lost answer**: Sending the same form again returns the same application with a **new** code, because the old one
  cannot be read back.
- **Alternatives considered**: Sending number and code with every request (the secret travels often); an account (not
  chosen by the owner).

## R2. Public pages (FR-012, FR-033)

- **Decision**: The existing access rule `public` for the admission page, enquiry and sending; `applicant` for the rest.
  Changes need the same origin, as everywhere. Limits per address: 20 forms and 10 enquiries an hour; per school 300 forms
  an hour. Files can be added only after an application exists, at most 12 per application.
- **Alternatives considered**: CAPTCHA from an outside service (sends families' data elsewhere; added only if abused).

## R3. Applicants are not students (FR-029)

- **Decision**: Own tables. Admitting calls one function of `students`, in one transaction, which follows the rules of
  feature 003 for duplicates, numbers and readmission. The application keeps the student's number, and a unique link makes
  a second admission impossible. Admitting needs `student.manage` as well.

## R4. Money of applicants (FR-026, FR-027)

- **Decision**: `fees` keeps it in add-only tables of its own. Receipts take their number from the school's one series. It
  counts in the collector's day and in collection reports on the day it was received.
- **At admission**: The admission fee becomes a payment entry in the student's account with a receipt that has the same
  number. The entry is marked as carried over, and day totals and reports leave it out, so that money counts once.
- **Refunds before admission**: Asked and approved by two people, as in feature 005.
- **Alternatives considered**: A student record from the start (keeps data of children who never join); fee entries
  without a student (weakens the rules of every account).

## R5. Online payment of applicants (FR-026)

- **Decision**: The attempts of feature 007 get `application_id` as an alternative to a student. Only the provider's own
  answer counts, as before. Settlements need no change.
- **A payment that arrives late** is entered, takes no seat by itself and is shown to staff (FR-028).

## R6. Seats (FR-018)

- **Decision**: Making an offer locks the row of the class in the round and counts admitted, accepted and open offers.
  An offer after its last day does not count; this is worked out when read, without a timer.

## R7. The draw (FR-016)

- **Decision**: The server shuffles the eligible applications with the operating system's secure random source. The
  participants and the order are saved in one add-only row. The order fills offers and then the waiting list, which a
  person confirms.
- **Alternatives considered**: A published seed that anyone can repeat (useful for disputes, not needed yet).

## R8. No screening for classes 1 to 8 (FR-024)

- **Decision**: Each class of a round has a confirmed answer to "Is this one of classes 1 to 8?", because schools name
  classes freely. If yes, the database refuses a selection step. The answer can be changed only while the class has no
  step and no applications.

## R9. Deletion (FR-038)

- **Decision**: A nightly job. Applications not admitted lose names, dates, guardians, documents, files, remarks and
  reasons after the school's period (default 12 months, at most 24). Number, class, dates and states stay for figures.
  Closed enquiries are deleted the same way. The activity history never holds names of applicants, only the application
  number and which fields changed, because it cannot be deleted.

## R10. Public address and code entry

- **Decision**: The pages are at `/admissions` on the school's existing address. With several schools in one
  organization, the page first asks which school.

## R11. Speed (SC-010)

- **Estimate**: 200 families in 10 minutes with about 10 requests each are about 3 requests a second, far below what
  feature 001 was measured at. Lists are paged and counts indexed.
