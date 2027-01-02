# Feature Specification: Library

**Feature Branch**: `feature/library`

**Created**: 2027-01-02

**Status**: Approved by the project owner on 2027-01-02

**Input**: User description: "start the next feature specification". Section 5L of the project brief (roadmap phase 3):
book catalogue, barcode or QR, issue and return, reservations, fines, digital library, inventory and reports. It follows
features 001 to 011. School assets and stationery (section 5M) are the next feature.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Catalogue books and copies (Priority: P1)

The librarian enters each title once and then each physical copy with its own number.

**Why this priority**: Nothing can be lent until the library knows what it has.

**Independent Test**: Add a title with three copies, search for it, and see three available.

**Acceptance Scenarios**:

1. **Given** the library is turned on for a school, **When** a title is added with author, subject and language, **Then**
   it can be found by any of them.
2. **Given** a title, **When** copies are added, **Then** each gets a number that is not used twice in the school, and a
   label with a scannable code can be printed.
3. **Given** a list of existing books in a file, **When** it is imported, **Then** it is checked first, faults are shown by
   row, and nothing is added until the librarian confirms.
4. **Given** an old or withdrawn copy, **When** it is removed with a reason, **Then** it can no longer be lent and its
   history stays.

---

### User Story 2 - Lend, return and renew (Priority: P1)

The librarian scans or types a copy number and the borrower, and the system keeps track.

**Why this priority**: This is the daily work of a library.

**Independent Test**: Lend a copy to a student, confirm it shows as out with a due date, return it, and see it available.

**Acceptance Scenarios**:

1. **Given** a student or staff member within their limit, **When** a copy is lent, **Then** the due date follows the
   school's rule for that kind of borrower.
2. **Given** a borrower at the limit or with an overdue book, **When** another is lent, **Then** it is refused unless the
   librarian gives a reason, which is recorded.
3. **Given** a loan nobody else is waiting for, **When** it is renewed, **Then** a new due date is set, up to the number of
   renewals the school allows.
4. **Given** a student who leaves the school or a staff member who leaves, **When** their leaving is processed, **Then**
   unreturned books and unpaid fines are listed for the office.

---

### User Story 3 - Fines, lost and damaged books (Priority: P2)

Late, lost and damaged books are charged by the school's rule, fairly and with a trace.

**Why this priority**: Money and disputes, but lending works without it.

**Independent Test**: Return a copy five days late and confirm the charge matches the rule.

**Acceptance Scenarios**:

1. **Given** a fine rule per day with a highest amount, **When** a book comes back late, **Then** the fine is worked out,
   not counting the days the school says do not count.
2. **Given** a lost or damaged copy, **When** it is recorded, **Then** the replacement charge is set by the rule or typed
   with a reason, and the copy is no longer available.
3. **Given** a student's fine, **When** it is charged, **Then** it appears with their other fees and is paid and receipted
   the same way.
4. **Given** a fine already charged, **When** it is to be removed, **Then** a second person approves.

---

### User Story 4 - Reserve a book and tell people (Priority: P2)

A borrower waits in turn for a book that is out, and is told when it is ready.

**Why this priority**: Makes a small collection go further.

**Independent Test**: Reserve a lent title, return the copy, and confirm it is held for the first in the queue.

**Acceptance Scenarios**:

1. **Given** all copies are out, **When** a title is reserved, **Then** the borrower joins a queue in order.
2. **Given** a queue, **When** a copy comes back, **Then** it is held for the first person for a set number of days and then
   passes to the next.
3. **Given** a book due soon, overdue or ready to collect, **When** the day comes, **Then** the family or staff member is
   told once, if the school has that message turned on.

---

### User Story 5 - Check stock, report and share digital items (Priority: P3)

The librarian checks the shelves against the records and keeps items that can be read on screen.

**Why this priority**: Yearly work and extra value; the library runs without it.

**Independent Test**: Start a stock check, scan all but one copy, and see that copy listed as missing.

**Acceptance Scenarios**:

1. **Given** a stock check, **When** copies are scanned, **Then** those not seen and not on loan are listed, and marking
   them lost needs approval.
2. **Given** a period, **When** a report is opened, **Then** it shows loans, overdue books, fines and popular titles for
   the campus.
3. **Given** a digital item the school may share, **When** it is added with its audience, **Then** only that audience can
   open it. The audience is staff, families, or both.

### Edge Cases

- Two people at two desks lend the same copy at the same moment.
- A copy is returned that the records show as available or lost.
- A fine was charged and the book marked lost is later found.
- A child and a parent who is also staff borrow in the same family.
- A school has several campuses with separate libraries.
- A due date falls on a holiday.
- A guardian's portal access is withdrawn during the year.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A school MUST turn the library on before anything else of this feature is available.
- **FR-002**: The system MUST keep titles and their copies per campus, each copy with a number unique in the school.
- **FR-003**: The system MUST search titles by name, author, subject, language and number, and show how many are free.
- **FR-004**: The system MUST import a catalogue from a file with a check before anything is saved.
- **FR-005**: The system MUST print labels with a scannable code, and accept a code from a scanner or typed by hand.
- **FR-006**: Members MUST be the students and staff already recorded; no separate list of people is kept.
- **FR-007**: The school MUST set, for each kind of borrower, how many books, for how long and how many renewals.
- **FR-008**: One copy MUST NOT be on loan to two borrowers at once.
- **FR-009**: Loan records MUST NOT be deleted; a correction keeps the earlier value and a reason.
- **FR-010**: The system MUST work out late fines from the school's rule, and record lost and damaged copies.
- **FR-011**: Student fines MUST go through the fees of feature 005. Removing a charged fine MUST need a second person.
  A staff fine MUST be recorded and then marked paid by the office, or waived with a second person's approval. Salary is
  not changed.
- **FR-012**: The system MUST keep a queue of reservations and hold a returned copy for the first in it.
  The librarian can reserve for anyone, and a guardian for their own child from the family portal.
- **FR-013**: Due, overdue and ready-to-collect messages MUST use feature 010, with its consent and delivery records.
- **FR-014**: The system MUST run stock checks and list copies not seen.
- **FR-015**: A guardian MUST see the loans, due dates and fines of their own children only.
- **FR-016**: What a person borrowed MUST be visible only to library staff, the borrower and the child's guardians.
  Reports for others MUST NOT name borrowers.
- **FR-018**: A digital item MUST be a file or a link that the person adding it confirms the school may share, and MUST
  open only for its audience.
- **FR-017**: Access MUST follow the roles of feature 001, by organization, school and campus, and changes to the
  catalogue, loans, fines and rules MUST be in the activity history.

### Key Entities *(include if feature involves data)*

- **Title and copy**: a work, and each physical book of it with its number and state.
- **Borrowing rule**: limits, loan length and fines for a kind of borrower.
- **Loan**: one copy, one borrower, dates and how it ended.
- **Reservation**: one borrower's place in the queue for a title.
- **Charge**: a late, lost or damage amount and its approval.
- **Stock check**: a round of scanning and what was missing.
- **Digital item**: a file or link with who may open it.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Catalogue and copies | Internal | Run the library | While the school keeps them |
| Who borrowed what | Confidential | Get books back | 1 year after return |
| Fines and replacement charges | Confidential | Accounts | As fees of feature 005 |

Retention periods are proposals and are **unverified**.

## Legal and Regulatory Notes

No legal research was done for this draft. Copyright decides which digital items a school may share: the school
confirms that it may share each one, and the system does not check it. Board affiliation rules may ask for a minimum
collection; this is **unverified** and the system does not check it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The librarian can lend or return a book in under 15 seconds with a scanner.
- **SC-002**: A search in a catalogue of 20,000 titles shows results within 2 seconds.
- **SC-003**: In 100% of tests, no copy is on loan to two borrowers.
- **SC-004**: In 100% of tests, no family sees another child's borrowing.
- **SC-005**: A late fine matches the school's rule in 100% of tests.

## Decisions

Made by the project owner on 2027-01-02.

1. The digital library holds files and links the school confirms it may share, for staff, families or both.
2. Staff fines are recorded and marked paid or, with a second person, waived. Salary is not touched.
3. The librarian reserves for anyone; parents reserve for their own children.

## Assumptions

- Books are catalogued by hand or by file; details are not fetched from an outside service.
- Any barcode scanner that types into a box works; no special device is connected.
- Buying books and vendors belong to the inventory feature.
- AI help for the library belongs to the later AI phase.
- Only invented data is used to build and test.
