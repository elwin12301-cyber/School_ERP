# Feature Specification: Staff and Human Resources

**Feature Branch**: `feature/staff-hr`

**Created**: 2027-01-02

**Status**: Questions answered by the project owner on 2027-01-02; to be approved together with the plan

**Input**: User description: "Start the next feature specification". The roadmap of the project brief (phase 3) puts staff
and human resources first (module 5H): staff profiles, documents, attendance, leave, payroll with Indian statutory
deductions, salary slips, and leaving. It follows features 001 to 008.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep a record of every staff member (Priority: P1)

The school keeps one record for each person who works there, whether or not they sign in.

**Why this priority**: Everything else in this feature hangs on the record.

**Independent Test**: Add a teacher who has an account and a driver who has none, and find both in the list of staff.

**Acceptance Scenarios**:

1. **Given** a school that turned the feature on, **When** staff with the permission add a person, **Then** the record
   holds name, contacts, emergency contact, type of work, campus, joining date and an employee number that is not reused.
2. **Given** a person who already has an account of feature 001, **When** their record is made, **Then** the two are
   linked and the name is not typed again. A person without an account needs none.
3. **Given** a record, **When** documents are added, **Then** they are scanned, and only people with the right for staff
   documents can open them. Each opening is recorded.
4. **Given** a staff member who signs in, **When** they open "My record", **Then** they see their own record and can ask
   for a correction, and see nobody else's.

---

### User Story 2 - Apply for leave and approve it (Priority: P1)

Staff ask for leave on a phone, and the person responsible decides.

**Why this priority**: It is the most frequent task, and salary depends on it.

**Independent Test**: Give a teacher 12 days of casual leave, apply for 2, approve them, and see 10 remaining.

**Acceptance Scenarios**:

1. **Given** leave types that the school set, with days for each year, **When** a staff member applies, **Then** the days
   are counted from the school days and holidays, half days are possible, and the balance is shown first.
2. **Given** a request, **When** it is approved or refused by another person, **Then** the balance changes only on
   approval, and the applicant sees the answer and the reason of a refusal.
3. **Given** more days than the balance, **When** it is approved, **Then** the extra days are marked as without pay, and
   the approver is told before approving.
4. **Given** approved leave of a teacher, **When** the day comes, **Then** the office sees who is away and which classes
   of feature 002 they teach.
5. **Given** a person's own request, **When** they try to approve it, **Then** it is refused.

---

### User Story 3 - Record staff attendance (Priority: P1)

The school knows who was present each day, and a month can be closed for salary.

**Why this priority**: Salary and leave without pay depend on it.

**Independent Test**: Record a week with one absence and one late arrival, correct a day, and close the month.

**Acceptance Scenarios**:

1. **Given** a working day, **When** the office records attendance, **Then** each person is present, absent, half day or
   late, and approved leave and holidays are filled in.
2. **Given** a recorded day, **When** it is corrected, **Then** a reason is needed and the earlier entry is kept.
3. **Given** a month, **When** it is closed, **Then** days without a record are listed first, and after closing a change
   needs a second person and shows as an adjustment in the next salary.

---

### User Story 4 - Pay salaries and give salary slips (Priority: P2)

The accountant prepares the month's salaries, a second person approves them, and each staff member gets a slip.

**Why this priority**: It is valuable and sensitive, but schools can run their present payroll until the record,
attendance and leave are right.

**Independent Test**: Set the salary of three people, one with two days without pay, prepare a month, compare the
amounts with a calculation by hand, approve it and open a slip.

The system calculates pay, days without pay, provident fund, state insurance and professional tax from rates that the
school sets. The accountant types in the income tax of each person.

**Acceptance Scenarios**:

1. **Given** a salary made of parts that the school names, **When** a month is prepared, **Then** each amount is
   calculated from the salary in force, days without pay, and the rates in force, and can be seen line by line.
2. **Given** a prepared month, **When** another person approves it, **Then** it cannot be changed. A mistake is corrected
   by an adjustment in a later month.
3. **Given** an approved month, **When** it is marked as paid, **Then** the date, method and reference are kept, and a
   file for the bank can be downloaded.
4. **Given** an approved month, **When** a staff member opens their slip, **Then** they see only their own.
5. **Given** a changed rate or salary, **When** earlier months are opened, **Then** they are unchanged.

---

### User Story 5 - Handle a person who leaves (Priority: P2)

**Why this priority**: Access must end on time, and the person is owed a final settlement and letters.

**Independent Test**: End the service of a teacher and confirm that sign-in ends, classes show as without a teacher, and
the experience letter holds the right dates.

**Acceptance Scenarios**:

1. **Given** a last working day, **When** it passes, **Then** the account no longer works and roles end, and the record
   and history stay.
2. **Given** a person leaving, **When** the office looks at the record, **Then** it lists classes they teach, leave
   balance, amounts owed by or to them, and items to hand back.
3. **Given** a person who left, **When** a letter of experience or relieving is made, **Then** it has a number and comes
   from the recorded dates and work. It is not issued twice under one number.
4. **Given** a former staff member who returns, **When** they are added, **Then** the earlier record is used again.

---

### User Story 6 - See reports (Priority: P3)

**Independent Test**: Compare the month's attendance and leave report and the salary register with the records.

**Acceptance Scenarios**:

1. **Given** records, **When** a report is opened, **Then** it shows staff by type and campus, attendance and leave by
   month, balances, and the salary register, each only to those with the right.
2. **Given** documents that run out, such as a police check or driving licence, **When** the date is near, **Then** they
   are listed.

### Edge Cases

- Leave across a holiday, across two leave years, or for someone who joins or leaves in the middle of a year.
- Joining or leaving in the middle of a month, and a salary change in the middle of a month.
- A salary smaller than the deductions and recoveries.
- One person works at two campuses.
- The only person who can approve asks for leave.
- The same person is entered twice.
- A person is both a staff member and the parent of a student. The two sides stay apart.

## Requirements *(mandatory)*

### Functional Requirements

#### Records and documents

- **FR-001**: The system MUST keep one record for each staff member with an employee number, with or without an account.
- **FR-002**: A record MUST hold: name, date of birth, gender, contacts, address, emergency contact, type of work
  (teaching or not), designation, department, campus, joining date, employment type, qualifications and earlier work.
  Aadhaar numbers, biometric and medical data, religion and caste MUST NOT be asked. PAN, bank account, and the numbers
  of provident fund and state insurance are asked only for payroll and shown only to those who run it.
- **FR-003**: Documents MUST be scanned before use, opened only with a separate permission, and every opening logged.
- **FR-004**: A staff member with an account MUST see their own record, attendance, leave and slips, and ask for
  corrections, which another person accepts or refuses.

#### Leave and attendance

- **FR-005**: The school MUST set leave types, days for each year, the leave year, carry-over and whether half days are
  allowed. The system MUST NOT assume an entitlement.
- **FR-006**: A leave balance MUST be the sum of entries that are only added: grants, approvals, cancellations and
  adjustments with a reason.
- **FR-007**: Nobody MUST approve their own leave, attendance change or salary.
- **FR-008**: Attendance MUST use the school days of feature 004, with weekly offs that can differ for non-teaching staff.
- **FR-009**: A closed month MUST change only by a second person's approval, with the earlier entry kept.

#### Payroll

- **FR-010**: The school MUST define the parts of a salary. Each person's salary MUST keep its history with the date it
  takes effect.
- **FR-011**: Rates and limits for deductions MUST be settings with a date of effect, entered or confirmed by the school.
  No rate may be fixed in the program, and the system MUST NOT claim that a result complies with the law.
- **FR-021**: Income tax of a person for a month MUST be entered by a permitted person. The system MUST NOT calculate it.
- **FR-012**: A month MUST be prepared by one person and approved by another. An approved month MUST NOT be changed or
  deleted.
- **FR-013**: Advances and loans MUST be recorded and recovered in monthly parts.
- **FR-014**: Salary information MUST be visible only to those with the payroll permission and to the person concerned,
  and MUST require a fresh confirmation of identity to approve or download.

#### Leaving and shared rules

- **FR-015**: A last working day MUST end sign-in and roles of the staff account on the day after.
- **FR-016**: Letters MUST have numbers, keep the text as issued, and be recorded.
- **FR-017**: Every action MUST require a permission at the school or campus concerned, every change, approval, opened
  document and download MUST be logged, and organizations MUST be kept apart.
- **FR-018**: The system MUST NOT score, rank or decide about a staff member, and MUST NOT use AI or track location.
- **FR-019**: All text MUST be translatable. Screens for staff's own use MUST be made for phones first and meet WCAG 2.2
  level AA.
- **FR-020**: The feature MUST be off until a school turns it on.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Accountant | Any staff member |
|---|---|---|---|---|---|
| Set up leave types and rules | Yes | Yes | No | No | No |
| See and change staff records | Yes | Yes | See only | No | Own, see only |
| Open staff documents | Yes | Yes | No | No | Own |
| Record attendance | Yes | Yes | Yes | No | No, sees own |
| Approve leave | Yes | Yes | Yes | No | Ask and cancel own |
| Set salaries and prepare a month | Yes | No | No | Yes | No |
| Approve a month | Yes | No | Yes | No | No |
| See salaries and slips | Yes | No | Yes, to approve them | Yes | Own |

A school can make custom roles. A role given at one campus covers only the staff of that campus.

### Requirement Attributes

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-004 | P1 | Features 001, 002 | 1.1-1.4, SC-003 | Private details of adults exposed |
| FR-005 to FR-007 | P1 | Feature 004 | 2.1-2.5, SC-001 | Favour or self-approval |
| FR-008, FR-009 | P1 | Feature 004 | 3.1-3.3 | Records changed to change pay |
| FR-010 to FR-014, FR-021 | P2 | FR-009 | 4.1-4.5, SC-002, SC-004 | Money paid wrongly or to the wrong person |
| FR-015, FR-016 | P2 | Feature 001 | 5.1-5.4, SC-005 | A former employee keeps access |
| FR-017, FR-018, FR-020 | P1 | Feature 001 | SC-003 | Undetected misuse |
| FR-019 | P1 | Feature 001 | SC-006 | None specific |

### Key Entities *(include if feature involves data)*

- **Staff record**: the person, work, dates, and a link to an account if there is one.
- **Staff document**: a scanned file with its kind and the date it runs out.
- **Leave type, leave request and leave entry**: rules, what was asked and decided, and the entries of a balance.
- **Staff attendance**: one person on one day, with earlier entries.
- **Salary and rate**: parts of a person's pay and rates of deductions, each from a date.
- **Payroll month and salary slip**: who prepared and approved it, and the lines of each person.
- **Advance**: money lent and its recoveries.
- **Letter**: kind, number, text as issued.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Staff record | Personal | Employment | 8 years after leaving |
| Identity numbers and bank account | Restricted | Pay and statutory returns | 8 years after leaving |
| Documents, police checks | Restricted | Right to work with children | 8 years after leaving |
| Attendance and leave | Personal | Pay and planning | 8 years |
| Salary, slips, advances | Confidential | Pay and accounts | 8 years |

Retention periods are proposals. They are **unverified** and need advice from an accountant and a lawyer.

## Legal and Regulatory Notes

Checked on 2027-01-02. This is not legal advice, and no compliance is claimed. The sources are mostly unofficial pages,
so every figure is **unverified** until an accountant confirms it. No source found speaks about schools in particular.

| Subject | What was found | Effect on this feature |
|---|---|---|
| Labour Codes | In force from 21 November 2025. If parts left out of "wages" are more than half of total pay, the excess counts as wages ([Ministry FAQ](https://www.labour.gov.in/static/uploads/2026/03/a4ccf4c6d97c4f1f36a6d83f8c64213d.pdf), seen in a search summary) | The wage base is shown, and salary parts are marked as counting or not |
| Provident fund | Employee and employer 12%. The wage limit is reported as raised from ₹15,000 to ₹25,000 from September 2026 ([report](https://www.zeniahr.com/social-security/epf-wage-ceiling-change/)). One source disagrees | Rates and limits are settings with dates (FR-011) |
| State insurance | Employee 0.75%, employer 3.25%, up to wages of ₹21,000 a month ([summary](https://shardhanconsultants.com/updates/esi-2026-ceilings-contribution-periods.html)) | The same |
| Income tax | From 1 April 2026 under the Income-tax Act, 2025. The yearly certificate Form 16 became Form 130 ([article](https://taxgarden.in/blog/tds-on-salary-section-192-392-employer-guide-india)) | The amount is typed in (FR-021). No certificate is made |
| Professional tax | Charged by some states with their own slabs. Not checked | A setting by school |
| Teachers | A circular of CBSE states that teachers of classes 1 to 8 must have passed the eligibility test | Qualifications are recorded; nothing is decided by the system |
| Police checks | No rule for all schools was found | A document with a date, not required by the system |
| Staff data | The Digital Personal Data Protection Act applies from 13 May 2027 | Needs legal advice on notice to staff |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A staff member can apply for leave on a phone in under 1 minute.
- **SC-002**: A month's salaries for 100 people can be prepared and checked in under 30 minutes.
- **SC-003**: 100% of attempts to see another person's record, document or salary without permission are denied.
- **SC-004**: In 100% of tests, slip totals equal the register and the sum of their lines, to the rupee.
- **SC-005**: 100% of accounts of people who left cannot sign in from the day after their last day.
- **SC-006**: All journeys for staff's own use can be completed on a phone and by keyboard, with no WCAG 2.2 AA failure
  found in review.
- **SC-007**: 95% of screens show results within 2 seconds for a school with 500 staff.

## Assumptions

- Features 001 to 004 provide accounts, roles, audit, isolation, campuses, teaching and school days.
- Money is in Indian rupees, and salaries are monthly.
- The school pays through its bank. The system moves no money.
- Returns to government portals are filed by the school or its accountant.
- Real data of staff is not used before the release gates of the earlier features and legal review.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Recruitment and performance management | A later feature |
| Calculating income tax | The accountant types it in |
| Staff marking their own attendance | Later, if schools ask |
| Fingerprint or face attendance devices | Hardware feature, after legal review |
| Filing returns and Form 130 | The accountant. Later, if wanted |
| Moving money or connecting to a bank | Accounting integration, later |
| SMS, WhatsApp and email news | Messages feature |
| Timetables and substitute teachers | Timetable feature |
| AI | After the AI gateway exists |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2027-01-02 | Recruitment and performance management are a later feature | Include them now | A smaller release, sooner. Chosen by the project owner |
| 2027-01-02 | The office records attendance for everyone | Each person marks their own; both | Simple, and works without an account or location. Chosen by the project owner |
| 2027-01-02 | Deductions from the school's rates, income tax typed in (FR-011, FR-021) | Only slips; also calculate income tax | A wrong tax calculation costs staff money. Chosen by the project owner |

## Open Questions

- The figures under Legal and Regulatory Notes need an accountant before real salaries are paid.
