# Feature Specification: Admissions

**Feature Branch**: `feature/admissions`

**Created**: 2027-01-02

**Status**: Complete. Waiting for approval by the project owner

**Input**: User description: "Start the admissions specification" for the eighth feature, the first after the MVP:
enquiries with follow-up, admission rounds with seats, online applications and entry at the office, documents,
eligibility checks, optional tests and interviews, decisions, waiting list, offers, admission fees, turning an applicant
into a student without typing again, and reports. It uses the roles, audit and tenant isolation of feature 001 and the
data of features 002, 003, 005 and 007. Source: 'SCHOOL ERP SAAS PLATFORM.docx' (section 5B).

## Terms

- **Enquiry**: a family that asks about admission and has not applied yet. Some schools call it a lead.
- **Admission round**: a period in which a school takes applications for chosen classes of one academic year.
- **Application**: a request by a family for one child, one class and one round.
- **Applicant**: the child named in an application. An applicant is not yet a student.
- **Application code**: a secret code which, with the application number, lets the family open its application.
- **Selection steps**: a test, an interview or both, where the school uses them and the law allows them.
- **Draw**: a random choice among applicants when there are more of them than seats.
- **Offer**: a place held for an applicant until a last date.
- **Admitting**: turning an applicant with an accepted offer into a student of feature 003.

Academic year, class and seats are defined in [feature 002](../002-academic-setup/spec.md); student, guardian and
admission number in [feature 003](../003-student-records/spec.md); charge, receipt, advance and refund in
[feature 005](../005-fees/spec.md); payment provider and confirmed in [feature 007](../007-parent-portal/spec.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open admissions for a year (Priority: P1)

The school decides for which classes it takes applications, how many seats there are, and what it asks for.

**Why this priority**: Nothing can be applied for before a round exists.

**Independent Test**: Open a round for two classes with different seats, age limits and documents, and confirm that only
these classes can be chosen, and only between the two dates.

**Acceptance Scenarios**:

1. **Given** an academic year with classes, **When** an administrator makes a round with dates, classes and seats,
   **Then** it stays hidden from families until it is opened.
2. **Given** a class in a round, **When** age limits with a reference date, a required previous class and required
   documents are set, **Then** every application to that class is compared with them.
3. **Given** an open round, **When** its last date passes, **Then** families can no longer send applications, and staff
   can still enter a late one with a reason.
4. **Given** applications in a round, **When** the seats or checks are changed, **Then** the change is kept in the
   history, and decisions already made do not change.
5. **Given** a round that is no longer needed, **When** it has applications, **Then** it can be closed but not deleted.

---

### User Story 2 - Apply for a child (Priority: P1)

A family sends an application from a phone, or the office enters it for them.

**Why this priority**: The application carries everything that follows.

**Independent Test**: Send one application from a phone with two documents, and enter another at the office, then
compare both in the list of the school.

**Acceptance Scenarios**:

1. **Given** an open round, **When** a family opens the school's admission page, **Then** it sees the classes, dates,
   requirements and fees, and the school's privacy notice before it enters anything.
2. **Given** a completed form, **When** it is sent, **Then** the family gets an application number and an application
   code once, to save or print.
3. **Given** the number and the code, **When** they are entered, **Then** the family sees the state of its application,
   what is missing, dates and offers, and nothing about other applicants.
4. **Given** a family without the internet, **When** staff enter the application at the office, **Then** it is treated
   like every other, and it shows who entered it.
5. **Given** a file that is too large, of a wrong kind or harmful, **When** it is added, **Then** it is refused with a
   reason, and the rest of the form is kept.
6. **Given** an application that was sent, **When** the family wants to change it, **Then** it can add missing
   documents and withdraw. Other changes are made by the office.
7. **Given** the same child in the same round and class, **When** a second application is sent, **Then** staff are told
   about a probable duplicate, and the family learns nothing about the first one.

---

### User Story 3 - Check applications (Priority: P1)

Staff go through applications, check documents and ask for what is missing.

**Why this priority**: Decisions need complete and checked facts.

**Independent Test**: Check one complete application, one with a missing document and one outside the age limits, and
confirm the state and reason of each.

**Acceptance Scenarios**:

1. **Given** new applications, **When** the list is opened, **Then** it can be filtered by round, class, state and what
   is missing.
2. **Given** an application, **When** it is opened, **Then** each check shows as met, not met or not known, with the
   figures compared.
3. **Given** a check that is not met, **When** staff continue anyway, **Then** a reason is required and kept. The system
   never refuses an application by itself.
4. **Given** a missing or unreadable document, **When** staff ask for it, **Then** the family sees the request with its
   application.
5. **Given** a child without proof of age or a transfer certificate, **When** the application is checked, **Then** it
   can continue, and the missing document is listed until it arrives.

---

### User Story 4 - Decide and offer places (Priority: P1)

An authorised person decides, places are offered, and a waiting list fills the places that become free.

**Why this priority**: It is the purpose of admissions, and the step that families dispute.

**Independent Test**: In a class with three seats and six applicants, make the choice, let one offer expire, and
confirm that the next on the waiting list can be offered the place, and that the seats are never exceeded unnoticed.

**Acceptance Scenarios**:

1. **Given** checked applications, **When** an authorised person decides, **Then** each is offered a place, put on the
   waiting list with a number, or not selected, with a reason that staff can see.
2. **Given** more applicants than seats, **When** a draw is held, **Then** the system chooses at random, and the list of
   those who took part, the result, the time and the person are kept and cannot be changed or repeated unnoticed.
3. **Given** an offer, **When** the family opens its application, **Then** it sees the place, the last date and the
   fees, and can accept or decline.
4. **Given** an offer that is declined or not accepted by its last date, **When** that happens, **Then** the seat is
   free again, and staff see who is next on the waiting list. No offer is made without a person.
5. **Given** a class whose seats are all offered or taken, **When** one more offer is made, **Then** staff are warned,
   and a reason is required.
6. **Given** a decision, **When** it is changed, **Then** the earlier one stays visible with who changed it, when and why.

---

### User Story 5 - Turn an applicant into a student (Priority: P1)

After the offer is accepted, the school admits the child without typing the details again.

**Why this priority**: It saves the most work and prevents mistakes in the student record.

**Independent Test**: Admit an applicant who has a sister at the school, and compare the new record, guardians, documents
and fee account with the application.

**Acceptance Scenarios**:

1. **Given** an accepted offer, **When** staff admit the applicant, **Then** a student with an admission number,
   guardians and documents is made from the application, and staff can correct details first.
2. **Given** a guardian who is already known to the school, **When** the applicant is admitted, **Then** staff are shown
   the match and choose whether it is the same person.
3. **Given** a child who was a student before, **When** they are admitted, **Then** the earlier record is used again, as
   feature 003 requires.
4. **Given** an admission that fails halfway, **When** it is looked at, **Then** there is either a complete student or
   none, and never two.
5. **Given** a class with sections, **When** the applicant is admitted, **Then** a section can be chosen at once or later.

---

### User Story 6 - Take application and admission fees (Priority: P2)

The school takes its notified fees from applicants, online or at the office.

**Why this priority**: Most schools ask for an admission fee, but the earlier steps work without it.

**Independent Test**: Pay an application fee online and an admission fee at the office, admit the child, and confirm that
both appear once in the right accounts, with receipts.

**Acceptance Scenarios**:

1. **Given** a round with an application fee, **When** a family applies, **Then** the amount is shown before the form is
   filled in, and the application counts as sent without it only if the school allows that.
2. **Given** a payment online, **When** the provider confirms it, **Then** it is entered once, with a receipt. What the
   phone shows never counts as paid.
3. **Given** an admission fee that was paid before admitting, **When** the child becomes a student, **Then** it stands in
   the child's fee account with the same receipt, without being entered again.
4. **Given** a family that withdraws, **When** money is returned, **Then** a second person approves it, as in feature 005,
   and online money goes back the way it came.
5. **Given** any fee for applicants, **When** it is set up, **Then** it has a name and an amount that families see. There
   is no field for donations.

---

### User Story 7 - Hold tests and interviews where allowed (Priority: P2)

For classes where it is allowed, the school plans tests and interviews and records the results.

**Why this priority**: Many schools need it for classes 9 and 11, but not for younger children.

**Independent Test**: Plan a test for class 11 with two times, give places, record results with one absent child, and
confirm that the same is refused for class 1.

**Acceptance Scenarios**:

1. **Given** a class that may use selection steps, **When** staff plan one with date, time, place and number of places,
   **Then** applicants can be given a time, and no time is filled beyond its places.
2. **Given** a planned step, **When** the family opens its application, **Then** it sees date, time, place and what to
   bring, and can print it.
3. **Given** a step that was held, **When** results are recorded, **Then** each has marks or a remark, or absent, and a
   later change needs a reason.
4. **Given** results, **When** the decision is made, **Then** they can be sorted by result, and a person still decides.
5. **Given** class 1 to 8, **When** staff try to add a test or interview, **Then** it is refused, and the
   page names the reason and offers a draw.

---

### User Story 8 - Follow up enquiries (Priority: P2)

The office notes who asked about admission and calls them back.

**Why this priority**: It brings more families to apply, but admissions work without it.

**Independent Test**: Record two enquiries, call one back, turn it into an application, and confirm that nothing was
typed twice.

**Acceptance Scenarios**:

1. **Given** a call or a visit, **When** it is recorded, **Then** a name, phone number, class and how the family heard of
   the school are enough.
2. **Given** an open round or none, **When** a family fills in the short enquiry form of the school, **Then** it appears
   in the same list.
3. **Given** enquiries with a date for the next call, **When** the day comes, **Then** they appear in the list for today,
   with the person responsible.
4. **Given** an enquiry, **When** the family applies at the office, **Then** the application starts with the known
   details, and the enquiry shows that it led to an application.
5. **Given** a family that is not interested, **When** it is closed with a reason, **Then** it leaves the open list.

---

### User Story 9 - See how admissions are going (Priority: P3)

Leaders see numbers by class and download lists.

**Why this priority**: It helps with planning, and the figures come from the earlier steps.

**Independent Test**: Compare the figures of one class with its applications, one by one.

**Acceptance Scenarios**:

1. **Given** a round, **When** the overview is opened, **Then** each class shows seats, applications, offers, accepted,
   admitted, waiting and free seats, and each number opens its list.
2. **Given** enquiries and applications, **When** the report is opened, **Then** it shows how many enquiries became
   applications and students, by source.
3. **Given** a list, **When** someone with the export permission downloads it, **Then** it holds only what they may see,
   and the download is recorded.

### Edge Cases

- Two staff members offer the last seat at the same time: one succeeds, and the other gets the warning of scenario 4.5.
- A family loses its application code: the office checks who they are and gives a new one. The old one stops working.
- Someone tries many numbers and codes: tries are slowed down and then stopped, and the answer never tells whether an
  application exists.
- A program sends many forms: sending is limited, and the office can still enter applications.
- The round closes while a family fills in the form: the form can still be sent for 30 minutes.
- The connection breaks while sending: sending again does not make a second application.
- One child applies for two classes, or at two schools of the organization: two applications. Each school sees only its
  own, and a second accepted offer in the organization causes a warning to the staff of that school without details.
- Twins: two applications. The guardians' details can be taken over from the first.
- Parents who live apart both apply for the same child: staff see a probable duplicate and talk to both. Neither sees the
  other's application.
- A child is born on 29 February, or exactly on the reference date: age counts in completed years on that date.
- An online payment is confirmed after the offer expired: the money is entered, the seat is not taken by itself, and
  staff are told.
- An admitted student never comes: staff record leaving in feature 003. The seat is counted as free again.
- A class or year is changed in feature 002 while a round is open: a class with applications cannot be removed from it.
- The organization is suspended: the admission page shows that no applications are taken, and payments already started are
  still entered.
- Children sent by a state under the 25% rule of the Right to Education Act: staff enter them as allotted by the state.
  They take no part in the school's own choice, and no fee is asked.

## Requirements *(mandatory)*

### Functional Requirements

#### Rounds

- **FR-001**: Authorised administrators MUST be able to make admission rounds for a school, campus and academic year, with
  dates, classes and seats, and open and close them.
- **FR-002**: For each class of a round, they MUST be able to set a lowest and highest age on a reference date, a required
  previous class, required documents, fees and the selection steps allowed by FR-024. Each MAY be left out.
- **FR-003**: The system MUST NOT contain age limits or other rules of a state or board as fixed values. Each school
  enters those that apply to it.
- **FR-004**: Changes to a round MUST be kept in the history and MUST NOT change decisions already made.

#### Applying

- **FR-005**: Families MUST be able to apply on a public page of the school without an account, and come back to their
  application with its number and its application code.
- **FR-006**: Staff with the permission MUST be able to enter an application for a family, also after the last date with a
  reason.
- **FR-007**: An application MUST hold only the details that feature 003 allows for a student and guardians, the
  previous school and class, and the required documents. Social category MUST be asked only if the school turned it on.
  Aadhaar numbers, medical details, biometric data, income and the parents' education MUST NOT be asked.
- **FR-008**: The privacy notice of the school MUST be shown before details are entered. The system MUST keep which
  version was shown, when, and that the sender stated to be a parent or legal guardian.
- **FR-009**: Files MUST be PDF or pictures of up to 10 MB each and MUST be scanned before anyone can open them.
- **FR-010**: Sending the same form twice MUST give one application. Probable duplicates MUST be shown to staff only.
- **FR-011**: The application code MUST be shown once, be stored so that nobody can read it, be replaceable by the office,
  and stop working for 1 hour after five wrong tries. Access MUST end 90 days after the round is completed.
- **FR-012**: The public pages MUST limit how often one sender can use them, and MUST NOT show whether a child, a guardian
  or an application exists.

#### Checking and deciding

- **FR-013**: The system MUST compare each application with the checks of its class and show the result. It MUST NOT refuse
  by itself. Going on against a check MUST need a reason.
- **FR-014**: Missing proof of age or a missing transfer certificate MUST NOT prevent an offer or admitting. It MUST stay
  listed until it arrives.
- **FR-015**: Only people with the permission to decide MUST be able to offer a place, refuse or use the waiting list. AI
  or a calculation MUST NOT decide.
- **FR-016**: The system MUST offer a draw at random for a class. Its participants, result, time and person MUST be kept
  unchanged, and a further draw MUST need a reason and keep the first one visible.
- **FR-017**: The waiting list MUST have an order that changes only by a person with a reason, or when somebody leaves it.
- **FR-018**: An offer MUST have a last date. A declined or expired offer MUST free the seat. Seats MUST be counted
  correctly when several people work at once, and going beyond them MUST need a reason.
- **FR-019**: Families MUST see only these states: received, something is missing, being checked, waiting list, offer,
  accepted, admitted, not selected, withdrawn. Internal remarks, results, reasons and ranks MUST NOT be shown to them.
- **FR-020**: Staff MUST be able to enter a child allotted by the state. Such a child MUST be kept apart from the school's
  own choice, and MUST NOT be asked for a fee.

#### Tests and interviews

- **FR-021**: Where allowed, staff MUST be able to plan tests and interviews with times and places, give applicants a time
  and record results.
- **FR-022**: Results MUST be visible only to people with the permission. A change MUST need a reason and keep the old
  value.
- **FR-023**: The system MUST NOT contain question papers or hold tests online in this release.
- **FR-024**: The system MUST refuse tests and interviews for classes 1 to 8 at every school, and no setting MUST change
  this. When a class is added to a round, staff MUST confirm whether it is one of classes 1 to 8, and the history MUST
  keep who confirmed it. For other classes, steps MUST be off until staff turn them on and have seen a note about the law.

#### Fees of applicants

- **FR-025**: A school MAY ask for an application fee and an admission fee, each with a name and a fixed amount shown to
  families before they apply. The system MUST NOT offer a way to record a donation or any other payment for admission.
- **FR-026**: Fees MUST be payable at the office, and online where the school uses feature 007. All rules of features 005
  and 007 on receipts, confirmation by the provider, refunds and a second person MUST apply.
- **FR-027**: Money received before admitting MUST appear in the fee account of the student after admitting, once and with
  its first receipt. The application fee MUST stay with the application.
- **FR-028**: A seat MUST NOT be given or lost only because a payment arrived. Staff MUST see accepted offers without the
  admission fee.

#### Admitting

- **FR-029**: Admitting MUST make a student of feature 003 with guardians, photograph, documents and admission number from
  the application, completely or not at all, and only once.
- **FR-030**: Probable matches with known students and guardians MUST be shown before saving. Only a person MUST decide that
  they are the same.
- **FR-031**: Admitting MUST NOT give access to the parent portal. The school gives it as in feature 007.

#### Enquiries

- **FR-032**: Staff MUST be able to record enquiries with source, notes, a responsible person and a next date, close them
  with a reason, and turn them into applications without typing again.
- **FR-033**: A school MAY offer a short public form for enquiries, under the rules of FR-008 and FR-012.

#### Reports and shared rules

- **FR-034**: The system MUST show seats, applications, offers, acceptances, admissions, waiting and free seats for each
  class, and the way from enquiries to students by source. Every figure MUST match its list.
- **FR-035**: Every staff action MUST require a permission at the school or campus concerned, as shown below. New
  permissions MUST be added to standard roles. Custom roles MUST NOT change.
- **FR-036**: Changes, decisions, draws, offers, results, opened documents, new codes, payments and downloads MUST be audit
  logged with the details required by feature 001 (its FR-034).
- **FR-037**: Data MUST remain separate between organizations, including public pages, files, payments and background work.
- **FR-038**: The details and files of applicants who were not admitted, and of closed enquiries, MUST be deleted after a
  period that the school sets, at most 2 years. Figures without names MAY be kept. Receipts follow feature 005.
- **FR-039**: The system MUST NOT send messages by SMS, WhatsApp or email to families in this release. News MUST be shown
  with the application, and staff MUST see a list of families to call.
- **FR-040**: All text MUST be translatable. Public pages MUST be made for phones first, and all screens MUST work on
  desktops and meet WCAG 2.2 level AA.
- **FR-041**: AI MUST NOT be used in this feature.
- **FR-042**: A customer MUST be able to use the system without admissions. It MUST be off until a school turns it on.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Accountant | Teacher | Family |
|---|---|---|---|---|---|---|
| Set up and open rounds | Yes | Yes | No | No | No | No |
| See enquiries and applications | Yes | Yes | Yes | No | No | Own application |
| Record enquiries, enter and check applications | Yes | Yes | No | No | No | Send own application |
| Record results of tests and interviews | Yes | Yes | Yes | No | No | No |
| Decide, hold a draw, make offers | Yes | No | Yes | No | No | Accept or decline |
| Admit a student | Yes | Yes | No | No | No | No |
| Take fees of applicants | Yes | No | No | Yes | No | Pay online |
| See reports | Yes | Yes | Yes | No | No | No |
| Download lists | Yes | Yes | No | No | No | No |

A school can make a custom role, for example for a front office that only records enquiries and applications. A role given
at one campus covers only the rounds of that campus.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-004 | P1 | Feature 002 | 1.1-1.5 | Rules changed after the fact |
| FR-005 to FR-012 | P1 | Features 001, 003 | 2.1-2.7, SC-001, SC-004, EC | A stranger reads a child's details, or floods the school |
| FR-013 to FR-015 | P1 | FR-002 | 3.1-3.5, 4.1 | Unfair or unlawful refusal |
| FR-016 to FR-019 | P1 | FR-015 | 4.1-4.6, SC-003, EC | Manipulated choice |
| FR-020 | P2 | FR-015 | EC | Unlawful fee |
| FR-021 to FR-024 | P2 | Feature 001 | 7.1-7.5 | Unlawful screening |
| FR-025 to FR-028 | P2 | Features 005, 007 | 6.1-6.5, SC-005, EC | Bribes, false or lost payments |
| FR-029 to FR-031 | P1 | Feature 003 | 5.1-5.5, SC-002, SC-006 | Two children mixed up |
| FR-032, FR-033 | P2 | Feature 001 | 8.1-8.5 | Contacts used for other purposes |
| FR-034 | P3 | All above | 9.1-9.3 | Lists taken away |
| FR-035 to FR-038 | P1 | Feature 001 | SC-004, SC-007, SC-008 | Undetected misuse, data kept too long |
| FR-039, FR-041, FR-042 | P2 | None | Review | None specific |
| FR-040 | P1 | Feature 001 | SC-009 | None specific |

### Key Entities *(include if feature involves data)*

- **Admission round**: school, campus, year, dates and state.
- **Round class**: a class of a round with seats, checks, documents, fees and allowed steps.
- **Enquiry**: contact, class, source, notes, responsible person, next date and state.
- **Application**: child, guardians, previous school, class, number, state, and who sent it.
- **Applicant document**: a scanned file with its kind and whether it was checked.
- **Selection step and result**: a test or interview with times, and the result of one applicant.
- **Draw**: participants and result of a random choice.
- **Decision and offer**: what was decided, by whom, why, the last date and the answer of the family.
- **Applicant payment**: an application or admission fee with its receipt.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Enquiries | Personal | Answer a family | 1 year after closing |
| Applications and documents, not admitted | Restricted, child | Decide on admission | 1 year after the round, at most 2 |
| Applications and documents, admitted | Restricted, child | Student record | With the student, feature 003 |
| Results, remarks and reasons | Restricted, child | Decide and answer disputes | As the application |
| Draws | Confidential | Show that the choice was fair | 3 years, without names after the application is deleted |
| Payments and receipts | Confidential, about a family | Accounts of the school | With the accounts of feature 005 |

Retention periods are proposals. They are **unverified** and need legal advice.

## Legal and Regulatory Notes

Checked on 2027-01-02. This is not legal advice, and no compliance is claimed. The Right to Education Act was read on an
unofficial copy, because the official file could not be opened.

| Subject | What was found | Kind | Certainty |
|---|---|---|---|
| Tests and interviews | No school may "subject the child or his or her parents or guardian to any screening procedure". The fine is up to ₹25,000, then ₹50,000 each time ([section 13](https://www.advocatekhoj.com/library/bareacts/rightofchildrentofree/13.php)). Screening means any choice "other than a random method". A child is from 6 to 14 years old | Statutory | Whether it binds minority schools, and nursery and kindergarten, is **unverified** |
| Order of arrival, or points for brothers, sisters and distance | The Act names only a random method | Statutory | Whether these are allowed in a state is **unverified** |
| Donations | A capitation fee is any payment "other than the fee notified by the school". The fine is up to ten times the amount (same section) | Statutory | States have further fee laws. **Unverified** |
| Missing papers | No admission may be refused "for lack of age proof" (section 14), or delayed because a transfer certificate is late (section 5) | Statutory | Read for children from 6 to 14 years |
| 25% of class 1 | Schools without state aid admit at least 25% from weaker and disadvantaged groups (section 12). States such as [Uttar Pradesh](https://news.careers360.com/up-rte-admission-2026-27-private-schools-25-percent-quota-online-application-lottery-system-nursery-lkg-ukg-class1-eligibility) and [Maharashtra](https://www.punekarnews.in/maharashtra-rte-admissions-2026-lottery-for-25-quota-seats-in-private-schools-on-april-6/) run their own draw | Statutory | Differs by state |
| Age for class 1 | Six years. Dates differ: 31 March in [Delhi](https://news.careers360.com/class-1-admission-in-delhi-only-after-six-years-of-age-from-2026-27-says-doe-circular/amp), 1 September in [Odisha](https://inpr.odisha.gov.in/sites/default/files/2025-03/News-SME_19032025EEEE.pdf) | State rules | Other states not checked. Therefore FR-003 |
| Classes 9 to 12 at CBSE schools | Previous report card and transfer certificate are asked for, and a section has a highest number of students ([circular](https://www.cbse.gov.in/cbsenew/list-of-circulars-related-to-student/Circular%20admission%20to%20IX%20%20or%20%20XI%20%20on%20sccount%20of%20Change%20of%20School.pdf)) | Board requirement | Read in a search summary. **Unverified** |
| Applicants' data | The exception for schools covers only tracking for educational activities or the safety of "children enrolled with such institution" ([unofficial copy](https://www.dpdpa.com/schedule/schedule4.html)). Applicants are not enrolled | Statutory | It therefore seems that consent of a parent that can be verified is needed from 13 May 2027. **Unverified** |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A family can send an application with two documents from a phone in under 10 minutes.
- **SC-002**: Staff can admit an applicant with an accepted offer in under 2 minutes, without typing known details again.
- **SC-003**: In 100% of tests with several people working at once, no seat is given twice without the warning.
- **SC-004**: 100% of attempts to see an application, file or list without the code or permission, or of another school or
  organization, are denied.
- **SC-005**: In 100% of tests, every confirmed payment of an applicant appears exactly once, before and after admitting.
- **SC-006**: In 100% of tests, a failed admission leaves no partial student.
- **SC-007**: 100% of decisions, draws, offers, opened documents and downloads appear in the audit history within 1 minute.
- **SC-008**: 100% of details that are due for deletion are gone within 7 days after the end of the period.
- **SC-009**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2 level AA failures
  found in review.
- **SC-010**: 95% of screens show results within 2 seconds, with 2,000 applications in a round and 200 families sending in
  the same 10 minutes.

## Assumptions

- Features 001 to 007 provide accounts, audit, isolation, classes, students, fees and online payment.
- The school's own web address of feature 001 carries the admission page. Linking it from the school's website is enough.
- A school informs families by phone or letter until the messages feature exists.
- The school is responsible for its fees, age limits and way of choosing being lawful in its state.
- All amounts are in Indian rupees.
- Real data will not be used before the release gates of the earlier features and a legal review of consent.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Messages by SMS, WhatsApp or email to families | Messages feature, next |
| Question papers and online tests | Online exams, later |
| Exchange with state portals for the 25% seats | After official access is confirmed |
| Points for brothers and sisters, distance or former students | After legal advice for each state |
| Passing applications between schools of a group | Later, if school groups need it |
| Checking a parent's identity electronically, such as by DigiLocker | After legal review |
| Transport, hostel and uniforms while applying | Their own features |
| AI assistant for admissions | After the AI gateway exists |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2027-01-02 | The system shows checks and never refuses (FR-013) | Refuse automatically | Rules have exceptions, and a wrong refusal harms a child |
| 2027-01-02 | Applicants are kept apart from students until admitted (FR-029) | A student record from the start | Most applicants never join, and their data must be deleted |
| 2027-01-02 | A draw is part of this release (FR-016) | Only a choice by a person | It is the only method of choosing that the Act names as allowed |
| 2027-01-02 | No way to record donations (FR-025) | A free field | Forbidden by law |
| 2027-01-02 | Details of applicants who were not admitted are deleted (FR-038) | Keep everything | No purpose is left |

| 2027-01-02 | Families apply without an account, with a number and a code (FR-005) | An account first; only at the office | Fewest steps, and no accounts that are never used again. Chosen by the project owner |
| 2027-01-02 | No tests or interviews for classes 1 to 8 (FR-024) | Off at first, and a school can turn them on | Protects schools from fines. Chosen by the project owner |

The other decisions are proposals until the specification is approved.

## Open Questions

None that block planning. These need a lawyer before real use:

1. How must a school verify the consent of an applicant's parent?
2. Which ways of choosing other than a draw are allowed in each state, and do nursery and kindergarten count?
3. The Act protects children up to 14 years, and some applicants for class 9 are 13 or 14. May they be tested?
4. Are minority schools exempt? If so, FR-024 is stricter than the law for them.
