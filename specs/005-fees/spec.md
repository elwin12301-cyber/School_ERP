# Feature Specification: Fees

**Feature Branch**: `005-fees` (not created)

**Created**: 2026-12-31

**Status**: Approved by the project owner on 2026-12-31, together with the plan

**Input**: User description: "specification start" for the fifth of seven MVP features, fees: fee structures by
class and term, optional fees, concessions and scholarships, late fees, collection, receipts, refunds, dues and
reports, for the students of feature 003, with the roles, audit and tenant isolation of feature 001. Source:
'SCHOOL ERP SAAS PLATFORM.docx' (sections 5G and 11). Exams and the parent portal are separate later specs.

## Terms

- **Fee head**: a kind of fee, such as tuition, books or transport.
- **Fee plan**: the fee heads and amounts for a class in one academic year, divided into instalments.
- **Instalment**: a part of the year's fees with a due date.
- **Charge**: an amount that one student owes for a fee head and instalment.
- **Concession**: a reduction of a charge, for a reason such as a scholarship or a brother or sister at the school.
- **Payment**: money that the school received for a student.
- **Receipt**: the numbered proof of a payment.
- **Reversal**: an entry that cancels an earlier entry, which itself stays visible.
- **Balance**: charges, less concessions, less payments, plus refunds.
- **Day closing**: the count of the money that one person collected in a day.

Student, admission, guardian and place are defined in [feature 003](../003-student-records/spec.md); class, campus
and academic year in [feature 002](../002-academic-setup/spec.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Set up the fees of a year (Priority: P1)

A school administrator defines fee heads, amounts for each class, and instalments with due dates.

**Why this priority**: Nothing can be owed or collected without it.

**Independent Test**: Set up tuition in three instalments for two classes and an optional transport fee, and check
the totals of each class.

**Acceptance Scenarios**:

1. **Given** an academic year, **When** an administrator adds fee heads and amounts by class and instalment,
   **Then** the yearly total of each class is shown.
2. **Given** a fee that only some students pay, **When** it is marked optional, **Then** it is charged only to
   students chosen for it.
3. **Given** a fee only for students who join this year, **When** it is marked so, **Then** others are not charged.
4. **Given** last year's plan, **When** it is copied to the next year with an increase in percent, **Then** new
   amounts are shown for checking before saving.
5. **Given** a plan already charged to students, **When** an amount is changed, **Then** the administrator sees how
   many students are affected, and existing entries are corrected by new ones, not overwritten.

---

### User Story 2 - Charge students (Priority: P1)

The plan is applied to students, so that each has the right amounts to pay.

**Why this priority**: It turns a plan into what each family owes.

**Independent Test**: Charge a class of 30, add a student who joins in the middle of the year, and check both.

**Acceptance Scenarios**:

1. **Given** a finished plan, **When** it is applied to a class, **Then** a preview shows the number of students and
   the total, and confirming charges everyone or no one.
2. **Given** the plan was already applied, **When** it is applied again, **Then** only students who lack charges
   receive them. Nobody is charged twice.
3. **Given** a student who joins during the year, **When** they get a place, **Then** staff choose which instalments
   apply, and earlier ones are not charged by themselves.
4. **Given** a student who moves to another class, **When** the move is recorded, **Then** staff are told that the
   charges differ, and decide on the change.
5. **Given** optional fees, **When** a student is chosen for one or taken off it, **Then** only instalments not yet
   due change, unless staff decide otherwise with a reason.

---

### User Story 3 - Collect and give a receipt (Priority: P1)

An accountant records money received and gives a receipt at once.

**Why this priority**: This is the daily work of the fee office.

**Independent Test**: Collect part of an instalment in cash, then the rest by cheque, and check both receipts and
the balance.

**Acceptance Scenarios**:

1. **Given** a student found by name, admission number or phone, **When** the accountant opens fees, **Then** what
   is owed is shown, oldest first, with what is overdue.
2. **Given** an amount received, **When** it is saved with its method, **Then** a receipt with the next number is
   made, the oldest dues are settled first, and the accountant may choose others.
3. **Given** a partial payment, **When** it is saved, **Then** the remaining balance is shown on the receipt.
4. **Given** more money than is owed, **When** it is saved, **Then** the rest stays as an advance and is used for the
   next charges after staff confirm.
5. **Given** brothers and sisters at the same school, **When** a family pays together, **Then** they can be collected
   in one step, with a receipt for each student.
6. **Given** a lost connection while saving, **When** the accountant saves again, **Then** only one payment and one
   receipt exist.
7. **Given** a receipt, **When** it is printed again, **Then** it is marked as a copy.

---

### User Story 4 - See who owes what (Priority: P1)

Staff see the account of a student and the list of overdue families.

**Why this priority**: Following up dues is why schools want the system.

**Independent Test**: Create paid, partly paid and overdue students, and check the list and its total by hand.

**Acceptance Scenarios**:

1. **Given** a student, **When** their account is opened, **Then** every charge, concession, payment, refund and
   reversal is listed in order, with the balance after each.
2. **Given** a date, **When** the overdue list is opened, **Then** students are shown with amount, days overdue and
   main contact, by class, and the total matches the accounts.
3. **Given** a family called about dues, **When** the result or a promised date is recorded, **Then** it shows in the
   list.
4. **Given** a teacher, **When** they open a student, **Then** no fee information is shown.

---

### User Story 5 - Give concessions (Priority: P2)

A reduction is recorded with its reason and who allowed it.

**Why this priority**: Most schools give some, and undocumented ones cause disputes and loss.

**Independent Test**: Give one student 50% off tuition and another a fixed amount, and check the balances and the
report.

**Acceptance Scenarios**:

1. **Given** a kind of concession defined by the school, **When** it is given to a student for chosen fee heads, as a
   percentage or amount, **Then** the balance falls and the full amount stays visible.
2. **Given** an instalment already paid, **When** a concession is given for it, **Then** the difference becomes an
   advance or a refund, as staff choose.
3. **Given** a concession with a last date, **When** it passes, **Then** later charges are in full.

---

### User Story 6 - Correct mistakes and return money (Priority: P2)

Wrong receipts, returned cheques and refunds are handled without deleting anything.

**Why this priority**: Mistakes happen daily. Hiding them destroys trust in the accounts.

**Independent Test**: Reverse a receipt, record a returned cheque and refund a leaving student, and check that all
entries remain.

**Acceptance Scenarios**:

1. **Given** a wrong receipt, **When** it is reversed with a reason, **Then** the dues are open again, the receipt
   shows as cancelled, and its number is not used again.
2. **Given** a cheque that the bank returned, **When** it is recorded, **Then** the payment is reversed, and a charge
   for it can be added if the school has set one.
3. **Given** money to return, **When** a refund is recorded, **Then** it can never exceed what was paid, and it gets
   its own number.
4. **Given** a student who leaves, **When** leaving is recorded in feature 003, **Then** the open balance or advance
   is shown to staff.

---

### User Story 7 - Close the day and report (Priority: P2)

Each collector counts their money, and the school sees what came in.

**Why this priority**: It finds errors and losses the same day.

**Independent Test**: Collect by three methods, close the day with cash 100 rupees short, and check the report.

**Acceptance Scenarios**:

1. **Given** a day's receipts, **When** the collector closes the day, **Then** expected amounts by method are shown,
   the counted cash is entered, and a difference needs a note.
2. **Given** a closed day, **When** anyone tries to add or change a payment for it, **Then** it is refused.
   Corrections are dated on the day they are made.
3. **Given** a period, **When** a report is opened, **Then** it shows collections by day, method, fee head, class and
   collector, with dues and concessions, and matches the receipts.
4. **Given** the export permission, **When** a report is downloaded, **Then** the file matches the screen, and the
   download is audit logged.

---

### User Story 8 - Add late fees (Priority: P3)

A school that charges late fees sets its own rule.

**Why this priority**: Only some schools do so, and rules differ. Some states restrict them.

**Independent Test**: Set 50 rupees after 10 days, and check dates before, on and after the limit.

**Acceptance Scenarios**:

1. **Given** no rule, **When** a payment is late, **Then** nothing is added.
2. **Given** a rule with days of grace, a fixed or daily amount and a maximum, **When** a payment is late, **Then**
   the late fee is shown before collecting, and is charged only when staff confirm.
3. **Given** a good reason, **When** an authorized person waives it, **Then** the reason is kept.

### Edge Cases

- Amounts that do not divide equally into instalments: the last instalment takes the difference. Nothing is lost by
  rounding.
- A payment by cheque counts as received on its date, and shows as not yet cleared until staff confirm it.
- Two people collect for one student at once: the second sees the new balance before saving.
- A student with dues is promoted, changes campus or leaves: the dues stay with the student and school, and carry
  into the next year.
- A student moves to another school of the organization: each school keeps its own account.
- A plan amount of zero, or a concession larger than the charge: refused.
- An academic year is closed: its unpaid charges can still be collected.
- The date of a payment is in the future, or before the student joined: refused.
- A receipt number series for each school, with no gaps that cannot be explained.
- A payment that belongs to nobody known: not recorded here in this release.
- The only person who may approve is also the one who asks: it waits until the school gives the permission to a
  second person.
- A returned cheque is reported by the bank, so it needs no approval.
- What was asked for no longer fits when it is approved, such as a refund larger than the advance left: refused, with
  the reason.

## Requirements *(mandatory)*

### Functional Requirements

#### Setup and charges

- **FR-001**: Authorized administrators MUST be able to define fee heads for a school, and for each year the amounts
  by class, instalments and due dates. All MUST be data of the school, not fixed in the system.
- **FR-002**: A fee head MUST be markable as for everyone, for students joining this year, or optional.
- **FR-003**: A plan MUST be copyable to another year with changed amounts, shown before saving.
- **FR-004**: Applying a plan MUST show counts and totals first, MUST charge all chosen students or none, and MUST
  NOT charge anyone twice for the same head and instalment.
- **FR-005**: Staff MUST be able to add a single charge to a student, such as for a lost book, with a reason.
- **FR-006**: The system MUST tell staff about students whose charges do not match their class, joining date or
  optional fees. It MUST NOT change charges by itself.

#### Collection and receipts

- **FR-007**: Authorized staff MUST be able to record a payment with amount, date, method (cash, cheque or demand
  draft, UPI, card machine, bank transfer) and the reference that the method needs.
- **FR-008**: The system MUST record only payments that staff receive. It MUST NOT take payments online in this
  release. Online payment by families comes together with the parent portal.
- **FR-009**: Each payment MUST produce a receipt with a number unique in the school, in unbroken order, that is never
  used again, with the student, amounts by head, method, balance and collector.
- **FR-010**: Payments MUST settle the oldest dues first unless staff choose others. Money above the dues MUST be kept
  as an advance.
- **FR-011**: Saving again after a lost connection MUST NOT create a second payment.
- **FR-012**: Full card numbers, card security codes, UPI PINs and passwords MUST NOT be asked for or stored.

#### Money that is already recorded

- **FR-013**: Saved charges, concessions, payments, receipts and refunds MUST NOT be edited or deleted. Corrections
  MUST be new entries linked to the first, with person, time and reason.
- **FR-014**: The balance MUST always equal the sum of the entries, to the paisa.
- **FR-015**: Concessions, reversed receipts, reversed charges and refunds MUST be asked for with a reason and MUST
  take effect only when a second person with the approval permission agrees. Nobody may approve their own request.
  A late fee that staff leave out needs a reason and MUST show in the day's report.
- **FR-016**: A refund MUST NOT exceed what was paid and not yet returned.
- **FR-017**: A returned cheque MUST reverse its payment.

#### Following up and reports

- **FR-018**: Authorized staff MUST be able to see a student's account, a list of overdue dues with contacts, and
  record follow-up calls and promised dates.
- **FR-019**: Each collector MUST be able to close their day with the counted cash. A closed day MUST NOT change.
- **FR-020**: Reports MUST show collections, dues, concessions, reversals and refunds for a period, and MUST match the
  entries.
- **FR-021**: Accounts, lists and reports MUST be downloadable only with the export permission, and each download MUST
  be audit logged.
- **FR-022**: Late fees MUST be off until a school sets its own rule. Nothing MUST be charged without staff confirming.
- **FR-023**: The system MUST NOT send messages to families in this release, and MUST NOT block a student from
  attendance, examinations or certificates because of dues.

#### Shared rules

- **FR-024**: Every action MUST require a permission at the school or campus concerned, as shown below. People who
  collect, approve, reverse or refund MUST use two-step verification.
- **FR-025**: Fee information MUST be hidden from everyone without a fee permission, including on student pages, in
  files and in the history.
- **FR-026**: Every entry, approval, day closing, setup change and download MUST be audit logged with the details
  required by feature 001 (its FR-034).
- **FR-027**: Data MUST remain separate between organizations, including receipts, files and background work.
- **FR-028**: New permissions MUST be added to standard roles as shown below. Custom roles MUST NOT change.
- **FR-029**: All text MUST be translatable. Amounts MUST be in Indian rupees and written the Indian way, such as
  ₹1,25,000.50. Screens MUST work on phones and desktops and meet WCAG 2.2 level AA.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Accountant | Teacher and other roles |
|---|---|---|---|---|---|
| Set up heads, plans and rules | Yes | Yes | No | No | No |
| Charge students | Yes | Yes | No | Yes | No |
| Collect, give receipts, close the day | Yes | Yes | No | Yes | No |
| Ask for concessions, reversals and refunds | Yes | Yes | Yes | Yes | No |
| Approve them | Yes | Yes | Yes | No | No |
| See accounts, dues and reports | Yes | Yes | Yes | Yes | No |
| Download | Yes | Yes | Yes | Yes | No |

A role given at one campus covers only the students of that campus.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-003 | P1 | Feature 002 | 1.1-1.5 | Changed amounts without notice |
| FR-004 to FR-006 | P1 | Feature 003 | 2.1-2.5 | Double or missing charges |
| FR-007 to FR-012 | P1 | FR-004 | 3.1-3.7, EC | Money taken without a receipt; card data |
| FR-013, FR-014 | P1 | FR-004 | 4.1, 6.1, SC-003 | Hidden changes to accounts |
| FR-015 to FR-017 | P2 | FR-007 | 5.1-5.3, 6.1-6.4 | Theft through false refunds or concessions |
| FR-018 | P1 | FR-004 | 4.1-4.4 | Families' money matters shown to the wrong staff |
| FR-019 to FR-021 | P2 | FR-007 | 7.1-7.4 | Missing cash found too late |
| FR-022 | P3 | FR-004 | 8.1-8.3 | None specific |
| FR-023 | P1 | None | Review | Harm to a child because of dues |
| FR-024 to FR-028 | P1 | Feature 001 | 4.4, SC-005, SC-006 | Undetected misuse |
| FR-029 | P2 | Feature 001 | SC-008 | None specific |

### Key Entities *(include if feature involves data)*

- **Fee head**: a kind of fee of a school, and for whom it is.
- **Fee plan**: amounts of the heads for a class and year, by instalment.
- **Charge**: what one student owes for a head and instalment.
- **Concession kind** and **Concession**: a school's reasons for reductions, and one given to a student.
- **Payment**: money received, with date, method and reference, and the charges it settles.
- **Receipt**: the number and content given to the family.
- **Refund** and **Reversal**: money returned, and entries that cancel earlier ones.
- **Request**: a concession, reversal or refund, who asked, who decided and why.
- **Follow-up**: a call about dues, and a promised date.
- **Day closing**: expected and counted money of one collector on one day.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Accounts, payments, receipts, refunds | Confidential, about a family | Accounts of the school | As tax and accounting rules require, at least 8 years |
| Concessions and reasons | Restricted. Can show hardship | Explain reductions | With the accounts |
| Cheque and transfer references | Confidential | Match with the bank | With the accounts |
| Follow-up notes | Confidential | Collect dues | The academic year, plus 1 year |
| Plans and heads | Internal | Setup | With the accounts |

Retention periods are proposals. They are **unverified** and need advice from an accountant and a lawyer.

## Legal and Regulatory Notes

Checked on 2026-12-31. This is not legal or tax advice, and no compliance is claimed.

| Subject | What was found | Kind | Certainty |
|---|---|---|---|
| GST on school fees | Services of schools up to higher secondary to their students are listed as exempt ([GST Council leaflet](https://www.gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/GST_Education_Services.pdf)). Not everything a school sells is covered | Statutory | Read in a search summary. **Unverified** against the current notification |
| Limits on fees | Several states regulate private school fees. Delhi passed an Act in 2025 with committees and limits ([Act 4 of 2025](https://prsindia.org/files/bills_acts/acts_states/delhi/2025/Act4of2025DL.pdf)) | Depends on the state | Read in search summaries. Other states not researched |
| Capitation fees | Reported as prohibited in Delhi. The national rule was not found in this check | Statutory | **Unverified** |
| Online payments | Companies that collect money for others are regulated ([RBI directions of 2025](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12896)). This matters if the platform ever handles money itself | Statutory | Read in a search summary. **Unverified** |

The system therefore calculates no tax, and does not judge whether a fee is allowed. Each school's accountant decides.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An accountant can collect a payment and print its receipt in under 1 minute.
- **SC-002**: A school can set up a year's fees for 12 classes in under 1 hour, and charge 1,000 students in under 5
  minutes.
- **SC-003**: In 100% of tests, balances, receipts and reports agree with the entries to the paisa, including after
  reversals, refunds and concessions.
- **SC-004**: In 100% of tests, repeated saves and simultaneous collections create neither double payments nor double
  receipt numbers.
- **SC-005**: 100% of attempts to see or change fees outside one's permission, campus, school or organization are
  denied.
- **SC-006**: 100% of entries, approvals and downloads appear in the audit history within 1 minute.
- **SC-007**: 95% of screens show results within 2 seconds in a school with 5,000 students and five years of accounts.
- **SC-008**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2 level AA
  failures found in review.

## Assumptions

- Features 001 to 003 provide accounts, roles, audit, isolation, years, classes, students and contacts.
- All amounts are in Indian rupees. The system adds no tax.
- Fees belong to a school. Receipt numbers run separately for each school.
- Transport and hostel fees are optional fee heads here. Routes and rooms belong to later features.
- The school keeps its own books in accounting software. This feature gives it figures, and is not a general ledger.
- Money received by UPI, card machine or bank transfer at the office is checked by the accountant, not by the system.
- Real data will not be entered before the release gates of the earlier features are met.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Families paying online or seeing dues themselves | Parent portal feature, with a payment provider |
| Messages and reminders | Later feature for messages |
| Salaries, purchases, bank accounts and a general ledger | Finance feature, after the MVP |
| Sending entries to accounting software such as Tally | After the MVP |
| GST invoices for taxable sales | After advice from an accountant |
| Registration and entrance fees of applicants | Admissions feature |
| Checking fees against state limits | Rules differ by state and need legal research |
| Loading balances from an earlier system | Later in this feature's life, if schools need it. An opening balance can be added as a single charge (FR-005) |
| AI fee assistant | After the AI gateway exists |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2026-12-31 | The office records payments. Online payment comes with the parent portal (FR-008) | Payment links now | Useful soonest, and families need a login to pay safely |
| 2026-12-31 | A second person approves concessions, reversals and refunds (FR-015) | One person with a reason; each school chooses | Protects against mistakes and theft |
| 2026-12-31 | Entries are never changed or deleted (FR-013) | Editing recent entries | Required by the constitution, and accounts must stay provable |
| 2026-12-31 | Dues never block a child (FR-023) | Blocking exams or certificates | Protects children. Some rules may forbid it |
| 2026-12-31 | Late fees are off at first (FR-022) | A usual rule | Schools and states differ |

## Open Questions

None that block planning.

1. How long must accounts be kept, and is any fee of these schools taxable? An accountant must confirm this before
   real use.
2. Which states limit fees or late fees for the first schools? This needs checking before they set their rules.
