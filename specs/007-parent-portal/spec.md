# Feature Specification: Parent Portal and Online Payment

**Feature Branch**: `feature/parent-portal`

**Created**: 2027-01-01

**Status**: Both open decisions (FR-002 and FR-017) were made by the project owner on 2027-01-01

**Input**: User description: "Start the parent portal spec" for the last of seven MVP features: guardian accounts, a
phone-first portal showing each child's attendance, published results, exam timetable and fees, leave requests, and
online fee payment confirmed by the payment provider, with receipts, refunds and settlement checks. It uses the roles,
audit and tenant isolation of feature 001 and the data of features 002 to 006. Source: 'SCHOOL ERP SAAS PLATFORM.docx'
(sections 5I and 11).

## Terms

- **Guardian**: a parent or another adult responsible for a student, recorded in feature 003.
- **Portal access**: permission given by the school for one guardian to see one child in the portal.
- **Activation letter**: a printed page with a code that works once, used by a guardian to open their account.
- **Payment provider**: a regulated company that takes online payments for the school, such as by UPI or card.
- **Attempt**: one try to pay online. It is started, then confirmed, failed or expired.
- **Confirmed**: the provider itself has told the system that the money was paid. What the guardian's phone shows is
  not a confirmation.
- **Settlement**: the provider's transfer of collected money to the school's bank account.
- **Chargeback**: a payment that the guardian's bank takes back after a dispute.

Student, guardian and main contact are defined in [feature 003](../003-student-records/spec.md); leave in
[feature 004](../004-student-attendance/spec.md); charge, receipt, advance and refund in
[feature 005](../005-fees/spec.md); published and report card in [feature 006](../006-exams-report-cards/spec.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Give guardians access (Priority: P1)

The school decides which guardians may use the portal, and each of them opens their own account.

**Why this priority**: Nothing else can be shown until the right adult is known for certain.

**Independent Test**: Give two guardians of one child and one guardian of two children access, activate the accounts,
then withdraw one and confirm that it stops working.

**Acceptance Scenarios**:

1. **Given** a student with guardians, **When** an administrator gives one of them access, **Then** only that guardian
   can activate an account, and the others get nothing.
2. **Given** a class, **When** access is given to all main contacts together, **Then** a list is shown first, with
   guardians who cannot be included and why.
3. **Given** a valid activation, **When** the guardian sets a password, **Then** they see every child for whom the
   school gave them access, and no other child.
4. **Given** an activation that is used, expired or withdrawn, **When** it is tried, **Then** it is refused, and the
   page says to ask the school.
5. **Given** a guardian with access, **When** the school withdraws it, **Then** the child disappears for them within 1
   minute, also where they are already signed in.
6. **Given** a guardian who forgot the password, **When** they have a verified email address, **Then** they can reset it
   themselves. **Given** they have none, **Then** the school can give a new activation after checking who they are.

---

### User Story 2 - See how my child is doing (Priority: P1)

A guardian opens the portal on a phone and sees each child's attendance, published results and exam dates.

**Why this priority**: It is the reason families come, and it works without online payment.

**Independent Test**: As a guardian of two children, compare attendance, a report card and the exam timetable of each
with what staff see, and confirm that unpublished marks do not appear.

**Acceptance Scenarios**:

1. **Given** a guardian of several children, **When** they sign in, **Then** they can switch between them, and it is
   always clear whose information is shown.
2. **Given** attendance, **When** it is opened, **Then** the days present, absent, late and on leave and the percentage
   match feature 004. A day not yet recorded is shown as not recorded, never as absent.
3. **Given** published results, **When** they are opened, **Then** the same report card that the school issued can be
   read and downloaded.
4. **Given** marks that are not published, or results with a later release time, **When** a guardian looks,
   **Then** nothing about them is shown, not even that they exist.
5. **Given** a corrected result, **When** the guardian opens it, **Then** the revised card is shown and marked as revised.
6. **Given** the coming exams, **When** the timetable is opened, **Then** the papers that this child takes are listed
   with date and time.

---

### User Story 3 - See fees and receipts (Priority: P1)

A guardian sees what is due, what was paid and the receipts of each child.

**Why this priority**: It answers the most frequent question to the office, and comes before paying.

**Independent Test**: Compare the dues, payments and a receipt of a child with the account that the accountant sees.

**Acceptance Scenarios**:

1. **Given** a child with charges, **When** fees are opened, **Then** each instalment is shown with its due date, amount,
   concession, amount paid and amount open, and the total matches feature 005.
2. **Given** payments at the office or online, **When** receipts are opened, **Then** each can be read and downloaded,
   and a cancelled one is marked as cancelled.
3. **Given** dues that are late, **When** the guardian uses the portal, **Then** attendance, results and report cards stay
   available.
4. **Given** a guardian for whom the school turned fees off, **When** they use the portal, **Then** no fee information or
   payment is offered.

---

### User Story 4 - Pay fees online (Priority: P1)

A guardian pays chosen dues from the phone and receives a receipt.

**Why this priority**: It saves families a visit and the office most of its queue.

**Independent Test**: In the provider's test mode, pay two instalments, let another payment fail, close the page
during a third, and check the accounts and receipts.

**Acceptance Scenarios**:

1. **Given** open dues, **When** the guardian chooses what to pay, **Then** the exact amount, the child and the school are
   shown before they go to the provider.
2. **Given** a payment confirmed by the provider, **When** it arrives, **Then** it is entered in the child's account once,
   with a receipt numbered like every other receipt of the school.
3. **Given** a page that says "paid" without a confirmation from the provider, **When** the guardian returns, **Then**
   the payment shows as being checked, and no receipt is made.
4. **Given** a failed or cancelled payment, **When** the guardian returns, **Then** the dues are unchanged, and they can
   try again.
5. **Given** the guardian closes the page or loses the connection after paying, **When** the provider confirms,
   **Then** the payment is entered without any action by the guardian.
6. **Given** the same confirmation arrives several times, **When** it is processed, **Then** there is one entry and one
   receipt.
7. **Given** a confirmation that is not genuine, or whose amount, currency or school differs from the attempt, **When**
   it arrives, **Then** no payment is entered from it, and staff are alerted.
8. **Given** a payment still being checked, **When** the guardian tries to pay the same dues again, **Then** they are
   warned first.

---

### User Story 5 - Connect the school's payment account and check the money (Priority: P1)

The school connects its payment provider, turns online payment on, and checks that all money arrived.

**Why this priority**: Online payment cannot be used safely without it.

**Independent Test**: Connect a test account, take ten payments, and compare the day's payments with the provider's
settlement, with one missing and one different.

**Acceptance Scenarios**:

1. **Given** the provider's account details, **When** an administrator enters them, **Then** they are checked with the
   provider, and the secret parts can never be read again by anyone.
2. **Given** an account that is not checked, **When** someone tries to turn online payment on, **Then** it is refused.
3. **Given** a settlement, **When** the accountant opens it, **Then** payments, refunds, the provider's charges and the
   amount sent to the bank are shown, and differences are listed.
4. **Given** a payment that the provider has and the school's accounts do not, **When** the check runs, **Then** it is
   confirmed with the provider and entered, or listed for a person to decide.
5. **Given** online payment is turned off, **When** a guardian opens fees, **Then** dues and receipts stay visible, and
   payments already started are still completed.

---

### User Story 6 - Ask for leave (Priority: P2)

A guardian asks for leave, and the class teacher answers.

**Why this priority**: It replaces paper notes and calls, but the office can record leave without it.

**Independent Test**: Ask for three days, approve it as class teacher, and check the register; then have another refused.

**Acceptance Scenarios**:

1. **Given** a child, **When** the guardian chooses dates and a kind of reason, **Then** the request goes to the class
   teacher and office, and its state is shown.
2. **Given** a request, **When** it is accepted, **Then** the days become leave as in feature 004. **When** it is refused,
   **Then** the guardian sees the reason, and the register is unchanged.
3. **Given** a request not yet answered, **When** the guardian withdraws it, **Then** it is closed.
4. **Given** illness as the reason, **When** the request is written, **Then** no diagnosis is asked for, and the page says
   not to write one.

---

### User Story 7 - Return an online payment (Priority: P2)

The school returns money that was paid online, by the same way it came.

**Why this priority**: Double and wrong payments will happen. Until this works, the school can refund as in feature 005.

**Independent Test**: Ask for a refund of part of an online payment, approve it as another person, and check the account
when the provider accepts it, and when it fails.

**Acceptance Scenarios**:

1. **Given** an online payment, **When** a refund is asked for and approved by a second person, **Then** it is sent
   to the provider for return to the way it was paid.
2. **Given** a refund in progress, **When** the provider confirms or refuses it, **Then** staff and guardian see the
   state, and a refused one leaves the money in the child's account.
3. **Given** a chargeback, **When** the provider reports it, **Then** the payment is reversed by a linked entry, the dues
   are open again, and staff are alerted.

---

### User Story 8 - Follow portal use (Priority: P3)

The school sees who has activated the portal and helps those who have not.

**Why this priority**: It helps to bring families in, after the portal itself works.

**Independent Test**: Compare the counts of one class with its guardians.

**Acceptance Scenarios**:

1. **Given** a class, **When** the list is opened, **Then** each guardian shows as no access, waiting, active or
   withdrawn.
2. **Given** guardians who are waiting, **When** staff choose them, **Then** new activations can be made, and the old
   ones stop working.

### Edge Cases

- Parents who live apart: each has an own account, and neither sees the address, phone number or payment details of the
  other. The school can give access to one, both or none, and turn fees off for one.
- A restricted note says that a guardian must not be contacted: the school is warned before giving access, and the note
  is never shown in the portal.
- Two guardians share one phone number: each needs an own username.
- A guardian is also a member of staff: the two accounts stay separate, and neither gives rights to the other.
- Children in two schools of one organization: one account shows both, and each payment goes to the right school.
- Children in two organizations: two accounts at two web addresses. Neither shows anything about the other.
- A guardian's phone number changes: staff change it in feature 003. Access stays with the same person, but a
  username does not change by itself.
- A guardian is removed from a student: access to that child ends at once.
- A student leaves: access stays for 90 days for receipts and report cards, then ends. The school can end it sooner.
- A student who becomes 18: access continues, and staff see a reminder to decide about it.
- Dues are paid at the office while an online payment is under way: both are kept, and the extra money becomes an advance.
- A charge is changed or reversed while a payment is under way: the money is entered as paid, and any excess becomes an
  advance.
- A payment is confirmed hours or days later, or after a day is closed: it is entered on the day of confirmation, and
  belongs to no collector's day. The time of payment is also shown.
- A late fee is not added by the portal. Only late fees that staff have charged are shown.
- The organization is suspended while a payment is under way: confirmations are still received and entered.
- The provider is not available: the portal says so, and everything else continues to work.
- A guardian shares a phone with the child: the sign-out button is always visible, and a password is needed again before
  account details are changed.

## Requirements *(mandatory)*

### Functional Requirements

#### Access and accounts

- **FR-001**: A guardian MUST have access to a child only after authorised staff give it for that guardian and that
  child. Recording a guardian or a phone number MUST NOT give access.
- **FR-002**: Guardians MUST be able to open their account with a code from a letter that the school prints and hands over,
  and then sign in with a username and the password they chose. The letter MUST NOT show private details of the child.
- **FR-003**: An activation MUST work once, expire after 7 days and be revocable. It MUST also ask for the last four
  digits of the phone number that the school recorded, and stop working after five wrong tries. It MUST be shown only to the staff who
  make it, and only once.
- **FR-004**: Guardian accounts MUST follow the password, lockout, session and sign-in rules of feature 001. Two-step
  verification and Google sign-in MUST be offered and MUST NOT be compulsory for guardians.
- **FR-005**: A guardian account MUST NOT hold a staff role or open any staff screen.
- **FR-006**: Withdrawing access, removing the guardian from the child, or suspending the organization MUST end access
  within 1 minute.
- **FR-007**: The system MUST NOT create accounts for students in this release.

#### What guardians see

- **FR-008**: Guardians MUST see only their children with access: name, class, section, photograph, attendance, leave,
  exam timetable, published report cards and, if allowed, fees.
- **FR-009**: Guardians MUST NOT see restricted details, staff notes, follow-up calls, approval requests, other
  guardians' contacts, other students, averages of the class or, unless the school prints them on cards, ranks.
- **FR-010**: Results MUST be visible only after publishing. The person who publishes MUST be able to choose a later
  release time for families.
- **FR-011**: Figures in the portal MUST be the same as those that staff see in features 004 to 006.
- **FR-012**: Access to attendance, results and report cards MUST NOT depend on fees.
- **FR-013**: Guardians MUST be able to ask for leave and withdraw an unanswered request. Only staff MUST decide on it.
- **FR-014**: The system MUST NOT send messages about attendance, results or dues in this release. New items are shown in
  the portal.

#### Online payment

- **FR-015**: Online payment MUST be off until a school has connected and checked its own provider account and turned it
  on.
- **FR-016**: Guardians MUST be able to pay one or more open instalments of one child in full. A school MAY also allow a
  part payment with a lowest amount. Amounts MUST be decided by the system from the account, not by the guardian's phone.
- **FR-017**: Online payments MUST go to the school's own account with a payment provider. The platform MUST NOT receive,
  hold or pass on the money of a school.
- **FR-018**: A payment MUST be entered only after the system has confirmed it with the provider. The guardian's browser
  or phone MUST NOT be able to confirm it.
- **FR-019**: Messages from the provider MUST be proved genuine before use. One payment MUST give exactly one entry and
  one receipt, however often and in whatever order messages arrive.
- **FR-020**: An attempt without an answer MUST be checked with the provider by the system until it is confirmed, failed
  or expired.
- **FR-021**: A confirmed payment MUST follow feature 005: receipt number, entries that are never changed, and advance
  for extra money. Online payments MUST be shown apart from the days of collectors.
- **FR-022**: Card numbers, security codes, UPI PINs and bank passwords MUST be entered only on the provider's pages and
  MUST NOT reach or be stored by the system.
- **FR-023**: The system MUST NOT add its own charge to a payment. The provider's charges MUST be shown to the school
  in settlements.
- **FR-024**: Authorised staff MUST be able to compare payments with settlements and see every difference.
- **FR-025**: Refunds MUST follow the approval by a second person in feature 005, MUST go back the way the money came,
  and MUST NOT exceed what was paid and not yet returned.
- **FR-026**: A chargeback MUST be entered as a linked reversal and shown to staff.
- **FR-027**: The provider's secret account details MUST be stored protected, MUST NOT be shown again or appear in any
  history, and MUST be replaceable.
- **FR-028**: The payment provider MUST be exchangeable without changing accounts or receipts. Past payments MUST stay
  refundable through the provider that took them.
- **FR-029**: Test payments MUST NOT be possible in the accounts of a school in real use.

#### Shared rules

- **FR-030**: Every staff action MUST require a permission at the school or campus concerned, as shown below. People who
  connect a provider or approve refunds MUST use two-step verification.
- **FR-031**: Giving and withdrawing access, activations, sign-ins, downloads, leave decisions, provider changes,
  payments, refunds and differences MUST be audit logged with the details required by feature 001 (its FR-034).
- **FR-032**: Data MUST remain separate between organizations, including provider accounts, payment messages, files and
  background work.
- **FR-033**: New permissions MUST be added to standard roles as shown below. Custom roles MUST NOT change.
- **FR-034**: Before first use, a guardian MUST be shown the school's privacy notice, and the system MUST keep which
  version was shown and when.
- **FR-035**: All text MUST be translatable. The portal MUST be made for phones first, work on desktops, and meet WCAG 2.2
  level AA.
- **FR-036**: AI MUST NOT be used in this feature.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Accountant | Teacher | Guardian |
|---|---|---|---|---|---|---|
| Give and withdraw portal access | Yes | Yes | No | No | No | No |
| See who has access | Yes | Yes | Yes | No | Own section, as class teacher | No |
| Decide on leave requests | Yes | Yes | Yes | No | Own section, as class teacher | No |
| Connect a provider, turn payment on or off | Yes | No | No | No | No | No |
| See online payments and settlements | Yes | Yes | Yes | Yes | No | No |
| Ask for a refund | Yes | Yes | Yes | Yes | No | No |
| Approve a refund | Yes | Yes | Yes | No | No | No |
| See a child, ask for leave, pay | No | No | No | No | No | Own children with access |

A role given at one campus covers only the students of that campus.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-006 | P1 | Features 001, 003 | 1.1-1.6, SC-004, EC | A stranger or the wrong parent sees a child |
| FR-007 | P1 | Feature 001 | Review | Accounts of children without legal review |
| FR-008 to FR-012 | P1 | Features 004 to 006 | 2.1-2.6, 3.1-3.4, SC-004 | Private details shown to a family |
| FR-013 | P2 | Feature 004 | 6.1-6.4 | Register changed by a guardian |
| FR-014, FR-036 | P2 | None | Review | None specific |
| FR-015 to FR-023 | P1 | Feature 005 | 4.1-4.8, 5.1, 5.2, 5.5, SC-003, EC | False, double or lost payments |
| FR-024 | P1 | FR-018 | 5.3, 5.4 | Missing money not noticed |
| FR-025, FR-026 | P2 | Feature 005 | 7.1-7.3 | Theft through refunds |
| FR-027 to FR-029 | P1 | FR-015 | 5.1, SC-005, review | Stolen provider account |
| FR-030 to FR-034 | P1 | Feature 001 | 1.5, SC-004, SC-006 | Undetected misuse |
| FR-035 | P1 | Feature 001 | SC-008 | None specific |

### Key Entities *(include if feature involves data)*

- **Guardian account**: a sign-in of one guardian in one organization.
- **Portal access**: guardian, child, whether fees are included, state, and who gave or withdrew it.
- **Activation**: a single-use way to open an account, with its expiry.
- **Leave request**: child, dates, kind of reason, state, and who decided.
- **Provider account**: the school's connection to a payment provider, and its state.
- **Payment attempt**: child, chosen dues, amount, provider reference and state.
- **Provider message**: what the provider reported, whether it was genuine, and what was done.
- **Settlement**: the provider's transfer, with its payments, refunds, charges and differences.
- **Online refund**: the approved return of an online payment, and its state.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Guardian accounts and access | Personal | Show a child to the right adult | While access lasts, then 1 year |
| Sign-ins and devices of guardians | Personal | Protect accounts | As in feature 001 |
| Leave requests | Restricted, child | Explain absences | With attendance |
| Attempts, refunds, settlements | Confidential, about a family | Accounts of the school | With the accounts of feature 005 |
| Provider account secrets | Secret | Take and return payments | Until replaced or removed |

Retention periods are proposals. They are **unverified** and need legal advice.

## Legal and Regulatory Notes

Checked on 2027-01-01 in search summaries. This is not legal advice, and no compliance is claimed.

| Subject | What was found | Kind | Certainty |
|---|---|---|---|
| Children's data | The rules of November 2025 require verifiable consent of a parent, with an exception for a school's educational activities and the safety of its children ([Chambers](https://chambers.com/articles/schools-coaching-centres-platforms-processing-children-s-data-are-you-compliant), [SCC Online](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/)) | Statutory | Whether fees and the portal fall within the exception is **unverified** |
| When these duties start | Most duties start 18 months after the rules were notified, which is about mid-May 2027 ([Legal 500](https://www.legal500.com/firms/237811-saga-legal/c-india/news-and-developments/the-privacy-timer-starts-now-analysing-the-dpdp-rules-and-its-18-month-countdown)) | Statutory | Calculated from the notification. Later changes were not checked. **Unverified** |
| Collecting money for others | Companies that do this are regulated as payment aggregators ([RBI directions of September 2025](https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12896)) | Statutory | The rules on platforms and refunds were not read. **Unverified** |
| Charges on UPI | Reports say that since 15 October 2026 merchants pay a charge on UPI payments above ₹2,000, with separate rates for education ([Business Today](https://www.businesstoday.in/personal-finance/news/story/are-school-college-fee-payments-exempt-from-standard-upi-mdr-heres-the-answer-555734-2026-09-15), [Inc42](https://inc42.com/features/upi-mdr-regime-explained-heres-what-will-be-charged-after-oct-15/)) | Statutory and network rules | Rates differ between reports. **Unverified** |
| Adding a charge for paying online | No rule was found | Unknown | **Unverified**. FR-023 therefore adds none |
| SMS | Senders, sender names and message texts must be registered ([Infobip](https://www.infobip.com/docs/essentials/asia-registration/dlt-registration)) | Statutory | Read in providers' guides only. **Unverified** |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A guardian can activate an account and see their child in under 3 minutes on a phone.
- **SC-002**: A guardian who is signed in can pay one instalment in under 2 minutes, not counting time on the provider's
  pages.
- **SC-003**: In 100% of tests, including repeated, late, lost, false and wrong-order messages, every confirmed payment
  gives exactly one entry and one receipt, and nothing else gives one.
- **SC-004**: 100% of attempts by guardians to see a child without access, unpublished results, staff screens or another
  organization are denied.
- **SC-005**: No card, UPI PIN or provider secret is found in stored data, histories or logs in review.
- **SC-006**: 100% of access changes, payments, refunds and downloads appear in the audit history within 1 minute.
- **SC-007**: 95% of portal screens show results within 2 seconds, with 1,000 guardians using the portal in the same 10
  minutes after results are published.
- **SC-008**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2 level AA failures
  found in review.
- **SC-009**: 95% of confirmed payments show a receipt within 1 minute after the provider confirms.

## Assumptions

- Features 001 to 006 provide accounts, audit, isolation, students, guardians, attendance, fees and published results.
- Guardians use a web browser on a phone. An app from an app store is not needed for the MVP.
- Guardian accounts belong to one organization and use its web address, like staff accounts.
- All amounts are in Indian rupees.
- The first release supports one payment provider. It is chosen in the plan, by comparing costs, test mode, refunds and
  settlement reports.
- Development uses only the provider's test mode. Each school signs its own contract and passes the provider's checks
  before real use.
- Real data and real money will not be used before the release gates of the earlier features, a legal review and an
  independent security review.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Accounts for students | After legal review of children's accounts |
| Messages by SMS, WhatsApp, email or push about attendance, results and dues | Messages feature, after the MVP |
| Circulars, homework and talking with teachers | After the MVP |
| Guardians changing contact details themselves | The school changes them. Later, with a check of who asks |
| Payments that repeat automatically | After the MVP, where the provider supports it |
| Paying for several children in one payment | Later. Receipts and schools may differ |
| Payment links sent by staff | With the messages feature |
| Online payment of applicants | Admissions feature |
| App for app stores | After the MVP |
| AI support for parents | After the AI gateway exists |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2027-01-01 | The school gives access for each guardian and child (FR-001) | Every recorded guardian gets access | Custody and safety. A phone number can be wrong |
| 2027-01-01 | A printed letter with a one-time code opens an account (FR-002) | Code by SMS; invitation by email | No cost for each message, and the school knows who received it. Chosen by the project owner |
| 2027-01-01 | Each school has its own account with the provider (FR-017) | The platform collects and passes on | Money never passes through the platform. Chosen by the project owner |
| 2027-01-01 | Guardians only, no accounts for students (FR-007) | Both | Children's accounts need legal review |
| 2027-01-01 | Dues never hide results or attendance (FR-012) | Each school chooses | Same rule as features 005 and 006 |
| 2027-01-01 | Only the provider's confirmation counts (FR-018) | Trust the page after payment | Required by the constitution |
| 2027-01-01 | No extra charge for paying online (FR-023) | Pass the provider's charge to families | No rule was found that allows or forbids it |

The other decisions are proposals until the project owner approves the specification.

## Open Questions

None that block planning.

1. Do the portal and fees fall within the schools' exception for children's data? A lawyer must confirm it before real use.
2. May a school pass the provider's charges on to families? This needs checking before anyone asks for it.
