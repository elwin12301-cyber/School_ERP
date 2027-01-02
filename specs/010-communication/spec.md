# Feature Specification: Communication

**Feature Branch**: `feature/communication`

**Created**: 2027-01-02

**Status**: Approved by the project owner on 2027-01-02

**Input**: User description: "start the communication specification". Section 5J of the project brief (roadmap phase 3):
announcements, circulars, emergency alerts, automated notices, parent-teacher communication, and delivery by email,
SMS, WhatsApp, push and voice. It follows features 001 to 009.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Send a notice or circular (Priority: P1)

The school writes a notice once and the right families and staff receive it.

**Why this priority**: It replaces paper circulars and is the base for everything else here.

**Independent Test**: Send a notice to one section and confirm that its guardians see it and no other family does.

**Acceptance Scenarios**:

1. **Given** a person with the right to send, **When** they choose a school, campus, class, section, chosen students'
   guardians or all staff, **Then** the number of people to be reached, and how many can only see it in the portal, is shown first.
2. **Given** a sent notice, **When** a guardian or staff member opens their notices, **Then** they see it with its date,
   sender and attached file, and it is marked as seen.
3. **Given** a sent notice, **When** the sender opens it, **Then** they see who was sent it, by which way, what failed
   and who has seen it in the portal.
4. **Given** a notice with a mistake, **When** it is withdrawn, **Then** it is no longer shown, the record stays, and the
   system says that emails already sent cannot be taken back.
5. **Given** a notice that needs an answer of yes or no, **When** a guardian answers, **Then** the school sees the
   answers and who has not answered.

6. **Given** a notice to a whole school or campus, **When** it is written, **Then** it is sent only after another person
   with that right approves it. A notice to classes or sections is sent directly, and so is an alert.

---

### User Story 2 - Send an emergency alert (Priority: P1)

A leader tells everyone concerned at once, such as when school closes for heavy rain.

**Why this priority**: Delay can put children at risk.

**Independent Test**: Send an alert to a campus and see it first in every portal and in the delivery list.

**Acceptance Scenarios**:

1. **Given** the right to send alerts, **When** one is sent, **Then** it goes at once, ahead of other messages, by every
   way that is set up, and preferences that stop ordinary messages do not stop it.
2. **Given** an alert, **When** some people could not be reached, **Then** they are listed with their phone numbers, so
   that the office can call.
3. **Given** an alert, **When** it is sent, **Then** the sender has confirmed who they are, and it is recorded.

---

### User Story 3 - Tell families about what was recorded (Priority: P1)

The system sends a notice when something that concerns a child is recorded.

**Why this priority**: Several earlier features wait for this, above all absence.

**Independent Test**: Mark a student absent and see one notice for the main guardian, and none twice.

**Acceptance Scenarios**:

1. **Given** a school that turned a kind of notice on, **When** an absence is recorded, results are published, a fee
   falls due or is overdue, leave is answered, or news of an application is ready, **Then** the concerned guardian is
   sent one notice.
2. **Given** a mark that is corrected before the sending time, **When** the time comes, **Then** nothing wrong is sent.
3. **Given** a message by email or phone, **When** it is read on a lock screen, **Then** it holds no marks, amounts of
   money or health matters, and points to the portal.
4. **Given** a guardian of a child who has no fee access, **When** a fee falls due, **Then** that guardian is sent
   nothing about money.

---

### User Story 4 - Parents and teachers write to each other (Priority: P2)

A guardian and a teacher of their child write to each other about that child. Either may start.

**Why this priority**: Families want to reach the teacher without sharing private phone numbers.

**Independent Test**: A guardian writes to the class teacher, the teacher answers, and no other family can read it.

**Acceptance Scenarios**:

1. **Given** a guardian with portal access, **When** they open messages, **Then** they can write only to teachers of
   their own child.
2. **Given** a message, **When** it is sent, **Then** it cannot be edited or deleted, and neither side sees the other's
   phone number or email.
3. **Given** a complaint about a conversation, **When** a leader with the right opens it, **Then** the opening is
   recorded with a reason.

---

### User Story 5 - Control ways, preferences and records (Priority: P2)

The school sets up how messages go out, and people choose what they receive.

**Independent Test**: A guardian turns email off for ordinary notices and still gets an alert.

**Acceptance Scenarios**:

1. **Given** the school's settings, **When** SMS or WhatsApp is turned on, **Then** it needs the school's own account
   with a provider, kept secret, and a test message. Email uses the platform's mail server and needs no account.
2. **Given** a guardian or staff member, **When** they change preferences, **Then** ordinary messages by email or phone
   stop or start, and the portal still shows them.
3. **Given** a way that costs money for each message, **When** a month passes, **Then** the school sees how many were
   sent, and a limit that it set is not passed except by alerts.

### Edge Cases

- A guardian of several children in one audience gets one message, not one for each child.
- Parents who live apart: each guardian gets only what their access allows.
- No email and no phone, or a number that fails again and again.
- A child who left, or changed section, after a notice was written and before it was sent.
- A provider that is down, slow, or answers twice.
- The same person is a guardian and a staff member.
- A message sent late at night, and an alert at night.
- A suspended school or organization.

## Requirements *(mandatory)*

### Functional Requirements

#### Notices and alerts

- **FR-001**: Authorised people MUST be able to send a notice to the whole school, campuses, classes, sections, chosen
  students' guardians or staff, only within the places their role covers. A teacher's reach MUST be the sections they
  teach.
- **FR-002**: A notice MUST have a title, text, kind (ordinary or alert), optional file, optional time to send and
  optional yes or no answer. Files MUST be scanned.
- **FR-003**: The people reached MUST be fixed when sending starts, and counted beforehand.
- **FR-004**: A sent notice MUST NOT be changed. It MAY be withdrawn with a reason.
- **FR-005**: An alert MUST need its own permission and a fresh confirmation of identity, and go before other messages.
- **FR-006**: The sender MAY write the same notice in more than one language. Each person sees their language if it
  exists. The system MUST NOT translate by itself.

- **FR-021**: A notice to a whole school, campus or all its staff MUST be approved by another person than its writer
  before it is sent. A changed draft MUST be approved again.

#### Conversations

- **FR-022**: A guardian with portal access MUST be able to write only to teachers of their own child, and a teacher only
  to guardians of students they teach. Neither sees the other's phone number or email.
- **FR-023**: A message MUST NOT be edited or deleted. A leader with the right MAY open a conversation only with a
  recorded reason.

#### Automatic notices

- **FR-007**: Each kind MUST be off until the school turns it on, with its wording and sending time.
- **FR-008**: One event MUST lead to at most one message for each person and way, and MUST be checked again at the
  time of sending.
- **FR-009**: Messages outside the portal MUST NOT hold marks, money amounts, health matters or other children's names.
- **FR-010**: Access of each guardian under feature 007 MUST decide what they are sent.

#### Ways, consent and records

- **FR-011**: Every notice MUST appear in the portal or in the staff member's notices. Email is the first way outside.
- **FR-012**: Each way outside MUST go through a replaceable provider. No way is used until the school set it up.
  This release connects the portal and email. SMS and WhatsApp are prepared and tested with an invented provider only.
- **FR-013**: For each recipient and way, the system MUST keep: waiting, sent, delivered if the provider says so,
  failed with the reason, or not possible. "Sent" MUST NOT be shown as "read".
- **FR-014**: People MUST be able to stop ordinary messages by each way outside. Alerts are not stopped. A phone way
  MUST need a recorded agreement where the provider or law requires it.
- **FR-015**: Quiet hours MUST hold back ordinary messages, not alerts.
- **FR-016**: Failures MUST be tried again a limited number of times, without sending twice.

#### Shared rules

- **FR-017**: Every action MUST require a permission at the place concerned, every send, withdrawal, setting change and
  opening of a conversation MUST be recorded, and organizations MUST be kept apart.
- **FR-018**: Messages MUST NOT hold advertising. The system MUST NOT use AI or profile anyone.
- **FR-019**: All screens MUST be translatable, made for phones first for families and staff, and meet WCAG 2.2 AA.
- **FR-020**: The feature MUST be off until a school turns it on.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Teacher | Accountant |
|---|---|---|---|---|---|
| Set up ways and automatic notices | Yes | Yes | No | No | No |
| Notice to school or campus | Yes | Yes | Yes | No | No |
| Notice to own sections | Yes | Yes | Yes | Yes | No |
| Emergency alert | Yes | Yes | Yes | No | No |
| See delivery records of a notice | Yes | Yes | Yes | Own notices | No |
| Write with guardians of own students | No | No | If teaching | Yes | No |
| Open a conversation, with a reason | Yes | No | Yes | No | No |

### Requirement Attributes

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-022, FR-023 | P2 | Features 002, 007 | 4.1-4.3, SC-003 | Private talk read by others |
| FR-001 to FR-004, FR-006, FR-021 | P1 | Features 001, 002, 003, 007 | 1.1-1.5, SC-001, SC-003 | Wrong families receive private news |
| FR-005 | P1 | Feature 001 | 2.1-2.3, SC-004 | A false alert to a whole school |
| FR-007 to FR-010 | P1 | Features 004 to 008 | 3.1-3.4, SC-005 | Private facts on a phone screen |
| FR-011 to FR-016 | P2 | Feature 007 | 5.1-5.3, SC-002 | Messages lost, doubled or unwanted |
| FR-017 to FR-020 | P1 | Feature 001 | SC-003, SC-006 | Provider secrets and contacts exposed |

### Key Entities *(include if feature involves data)*

- **Notice**: kind, text in one or more languages, file, audience, sender, approval, times, withdrawal.
- **Recipient and delivery**: one person of a notice, and each try by each way.
- **Automatic notice rule**: which event, whether on, wording and time.
- **Conversation and message**: between one guardian and one teacher about one child.
- **Way and provider account**: the school's account for email or phone messages, with its limit.
- **Preference and agreement**: what a person accepts, and when they said so.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Notices and answers | Internal or personal | Tell and ask families | 3 years |
| Delivery records | Personal | Show what was sent | 1 year |
| Conversations | Confidential | Care of a child | 3 years after the child leaves |
| Provider secrets | Restricted | Sending | While in use |

Retention periods are proposals and are **unverified**.

## Legal and Regulatory Notes

Checked on 2027-01-02 through search summaries of unofficial and provider pages. This is not legal advice, no
compliance is claimed, and every line is **unverified**.

| Subject | What was found | Effect |
|---|---|---|
| SMS in India | The sender, sender name and each text must be registered before sending ([Plivo guide](https://www.plivo.com/docs/sms/concepts/dlt-registration-process), [Infobip guide](https://www.infobip.com/docs/essentials/asia-registration/dlt-registration)) | A school cannot send SMS until it registers. SMS texts are fixed forms |
| WhatsApp | Permission of the person is needed first, and messages started by a business use approved forms ([Meta, opt-in](https://developers.facebook.com/documentation/business-messaging/whatsapp/getting-opt-in), [Meta, templates](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-categorization)) | Agreement is recorded (FR-014). Texts are fixed forms |
| Children's data | The Digital Personal Data Protection rules are reported to give schools a narrow exemption from parental consent for education and safety, with duties applying from 13 May 2027 ([article](https://chambers.com/articles/schools-coaching-centres-platforms-processing-children-s-data-are-you-compliant)) | No advertising or profiling (FR-018). A lawyer must confirm the basis for messages |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A notice to a section can be written and sent from a phone in under 2 minutes.
- **SC-002**: 95% of emails of a notice to 2,000 guardians leave within 10 minutes, and of an alert within 2 minutes,
  when the provider accepts them at that speed.
- **SC-003**: In 100% of tests, nobody sees a notice or conversation that was not meant for them.
- **SC-004**: In 100% of tests, no alert is sent by a person without the permission and the confirmation.
- **SC-005**: In 100% of tests, one event gives at most one message for each person and way, also after failures.
- **SC-006**: Families can read and answer on a phone and by keyboard, with no WCAG 2.2 AA failure found in review.

## Assumptions

- Features 001 to 009 provide accounts, roles, guardians and their access, classes, attendance, fees, results,
  admissions and audit.
- The school pays its own providers. The system sells no messages.
- Guardians often have a phone number and no email. Until a phone way is connected, they see news in the portal only.
- Students have no accounts, so nothing is sent to students.
- Real contacts are not used before the release gates of the earlier features and legal review.

### Out of Scope

| Item | Reason or destination |
|---|---|
| A real SMS or WhatsApp provider | Later, when the school has registered and has an account |
| Voice calls and phone app push notifications | Later, when there is a provider or an app |
| AI writing, translation and chat assistants | After the AI gateway exists |
| A builder for own automatic rules | Workflow feature |
| Bus and transport alerts | Transport feature |
| Homework and class diaries | Academic features |
| Messages between students, or group chats among parents | Not planned, for child safety |
| Marketing to families or the public | Not planned |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2027-01-02 | Portal and email now; SMS and WhatsApp prepared with an invented provider (FR-012) | A real SMS provider; real WhatsApp | Both need registration, accounts and cost. Chosen by the project owner |
| 2027-01-02 | Guardians and teachers write both ways (FR-022) | Parents only reply; no conversations | Families reach teachers without sharing numbers. Chosen by the project owner |
| 2027-01-02 | School and campus notices need a second person (FR-021) | No approval; all notices | A wrong notice to everyone is costly, a class notice is not. Chosen by the project owner |

## Open Questions

- Until a phone way is connected, a guardian without email gets alerts only in the portal. The office has to call.
- The legal notes need a lawyer before real contacts are used.
