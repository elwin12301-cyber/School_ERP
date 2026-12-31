# Feature Specification: Student Attendance

**Feature Branch**: `004-student-attendance` (not created)

**Created**: 2026-12-31

**Status**: Accepted by the project owner on 2026-12-31, by starting the technical plan

**Input**: User description: "Student attendance: daily attendance of each section marked by its class teacher
(and optionally by period), statuses such as present, absent, late, half day and on leave, holidays and
working days, corrections with reasons and a time limit, leave requests recorded by staff, daily absence
lists, monthly registers and percentages, downloads, scoped to school and campus with the roles, audit and
tenant isolation of feature 001, the academic setup of feature 002 and the students and places of feature
003. Source: 'SCHOOL ERP SAAS PLATFORM.docx' (sections 5E and 12). Fourth of seven MVP features."

## Terms

- **Register**: the attendance of one section on one school day.
- **School day**: a day of the academic year that is neither a weekly day off nor a holiday for the section.
- **Status**: how a student attended: present, absent, late, half day or on leave.
- **Leave**: an absence that the school was told about and accepted, with a reason.
- **Correction**: a change to a register after the class teacher's time limit.
- **Attendance percentage**: days attended divided by the marked school days on which the student had a place
  in the section. Present and late count as one day, half day as half, absent and on leave as none.

Class teacher, section, campus and academic year are defined in
[feature 002](../002-academic-setup/spec.md); guardian, enrolment and own students in
[feature 003](../003-student-records/spec.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Mark a section (Priority: P1)

A class teacher marks who is present, usually on a phone at the start of the day.

**Why this priority**: Everything else in this feature depends on it, and it happens every day.

**Independent Test**: As a class teacher, mark a section of 40 with two absent and one late, and confirm the
saved register.

**Acceptance Scenarios**:

1. **Given** a school day, **When** a class teacher opens their section, **Then** every student with a place
   that day is listed in roll number order as present, and only the exceptions need changing.
2. **Given** the exceptions, **When** the register is saved, **Then** the counts are shown, and the register
   counts as marked, even if everyone is present.
3. **Given** a saved register, **When** the teacher changes it on the same day, **Then** the change is saved
   and the earlier value stays in the history.
4. **Given** a student with leave for the day, **When** the register is opened, **Then** the student is
   already shown as on leave, and the teacher can change this if the student came.
5. **Given** a teacher who is not the class teacher of the section, **When** they try to mark it, **Then** it
   is refused.
6. **Given** a lost connection while saving, **When** the teacher saves again, **Then** the marks they made are
   still there, and nothing is saved twice.

---

### User Story 2 - Set the school days (Priority: P1)

A school administrator sets the weekly days off and the holidays.

**Why this priority**: Without them, missing registers and percentages would be wrong.

**Independent Test**: Set Sunday as day off and add a holiday for one campus, then confirm on which days each
campus can be marked.

**Acceptance Scenarios**:

1. **Given** an academic year, **When** an administrator chooses the weekly days off, including patterns such
   as the second Saturday, **Then** those days cannot be marked.
2. **Given** a holiday with a name and dates, for the whole school, one campus or some classes, **When** it is
   added, **Then** no register is expected there on those days.
3. **Given** a day off on which the school works, **When** it is added as a working day, **Then** it can be
   marked.
4. **Given** registers already marked on a date, **When** a holiday is added for it, **Then** the
   administrator sees how many, and must confirm. The marks are kept and no longer count.

---

### User Story 3 - Know who is absent and what is missing (Priority: P1)

The office sees today's absent students with their contacts, and the sections not yet marked.

**Why this priority**: A child who left home and did not arrive is a safety matter.

**Independent Test**: Mark two of three sections, and confirm that the absent students and the unmarked
section are shown.

**Acceptance Scenarios**:

1. **Given** marked registers, **When** authorized staff open today's attendance, **Then** they see the counts
   of each section and which sections are not marked.
2. **Given** absent students without leave, **When** the list is opened, **Then** each is shown with class and,
   for those allowed to see it, the main contact.
3. **Given** the office reaches a guardian, **When** the reason is recorded, **Then** it shows beside the
   absence, and the others still needing a call are clear.
4. **Given** a class teacher, **When** they open the same page, **Then** they see their own section only.

---

### User Story 4 - Correct a register (Priority: P2)

Mistakes found later are corrected, without hiding what was recorded first.

**Why this priority**: Attendance decides eligibility for some examinations, so records must be right and
trustworthy.

**Independent Test**: Let the time limit pass, confirm that the teacher is refused, and correct the register as
an administrator.

**Acceptance Scenarios**:

1. **Given** the time limit has passed, **When** the class teacher tries to change the register, **Then** it is
   refused, and the page says whom to ask.
2. **Given** a person with permission to correct, **When** they change a mark, **Then** a reason is required,
   and the first value, new value, person and time stay visible.
3. **Given** an earlier school day that was never marked, **When** an authorized person marks it, **Then** it is
   shown as marked late.
4. **Given** a closed academic year, **When** anyone tries to change its attendance, **Then** it is refused.

---

### User Story 5 - Record leave (Priority: P2)

Staff record leave that a guardian asked for.

**Why this priority**: It separates explained absences from those that need a call.

**Independent Test**: Record leave for three days across a holiday, and confirm the registers.

**Acceptance Scenarios**:

1. **Given** a guardian's message, **When** the class teacher or office records leave with dates and a kind of
   reason, **Then** the student shows as on leave on the school days between them.
2. **Given** days already marked absent, **When** leave is recorded for them, **Then** they become on leave, and
   the change is kept in the history.
3. **Given** a student who returns early, **When** the leave is shortened, **Then** the later days are expected
   again.
4. **Given** leave because of illness, **When** it is recorded, **Then** no diagnosis is asked for, and the
   page says not to write one.

---

### User Story 6 - Registers and percentages (Priority: P2)

Staff see the monthly register of a section and the percentage of each student.

**Why this priority**: Schools must show registers and find students with low attendance early.

**Independent Test**: Mark a month for a section with a student who joined in the middle, and check every
percentage by hand.

**Acceptance Scenarios**:

1. **Given** a section and month, **When** the register is opened, **Then** it shows each student by day, with
   days off, holidays, unmarked days and totals.
2. **Given** a student who moved sections, **When** their attendance is opened, **Then** it includes the days in
   both sections, each counted once.
3. **Given** a percentage that the school set as its limit, **When** staff open the low attendance list,
   **Then** students below it are listed, with the days attended and held.
4. **Given** the export permission, **When** a register is downloaded, **Then** the file matches the screen, and
   the download is audit logged.

### Edge Cases

- A student joins, moves or leaves during the month: they are expected only on days when they have a place.
- A student is given a place after the register was saved: they show as not marked, and the register as
  incomplete, until someone marks them.
- A place is removed or a joining date is moved after marks exist: the marks are kept in the history and no
  longer count.
- The class teacher is away: an administrator or principal marks, or an administrator assigns another class
  teacher in feature 002.
- A section has no class teacher: it is listed as such among the unmarked sections.
- Two people mark the same section at once: the second is shown the newer register before saving.
- The school closes suddenly: a holiday can be added on the day itself.
- A future date: it cannot be marked. Leave can be recorded ahead.
- A half day: which half is not recorded in this release.
- A student never marked in a month: no percentage is shown, rather than 0%.
- The office and the teacher are in different time zones: the school's own date decides.

## Requirements *(mandatory)*

### Functional Requirements

#### Marking

- **FR-001**: Class teachers MUST be able to mark the attendance of their own section, for the present school
  day and until the school's time limit.
- **FR-002**: Attendance MUST be taken once for each school day, with one register for each section and one
  status for each student.
- **FR-003**: Each student MUST have one of these statuses: present, absent, late, half day or on leave. A late
  arrival MAY have a time.
- **FR-004**: The list MUST contain exactly the students with a place in the section on that date.
- **FR-005**: A register MUST be saved fully or not at all, and MUST record who marked it and when. A register
  not yet marked MUST never look like one with everyone present.
- **FR-006**: Future dates and days that are not school days MUST NOT be marked.

#### School days

- **FR-007**: Authorized administrators MUST be able to set weekly days off, including particular weeks of the
  month, for each school and year.
- **FR-008**: They MUST be able to add holidays and extra working days for the whole school, campuses or
  classes.
- **FR-009**: A change that affects marked registers MUST show how many before saving. Marks MUST NOT be
  deleted by it.

#### Corrections

- **FR-010**: Each school MUST be able to set how long class teachers may change a register: from the same day
  up to 7 days. Without a setting it is the same day.
- **FR-011**: After that, only people with the correction permission MUST be able to change or add marks, and
  each correction MUST have a reason.
- **FR-012**: Earlier values MUST remain visible with the person, time and reason.
- **FR-013**: Attendance of a closed year MUST NOT change, as in feature 002 (its FR-005).

#### Leave and absence

- **FR-014**: Class teachers, for their own section, and authorized staff MUST be able to record, change and
  cancel leave with first day, last day, kind of reason, who asked and an optional note.
- **FR-015**: Kinds of reason MUST be general, such as illness, family or travel. The system MUST NOT ask for
  medical details, and MUST tell staff not to enter them.
- **FR-016**: Authorized staff MUST be able to see, for a day, the counts of each section, the unmarked
  sections and the absent students without leave.
- **FR-017**: Authorized staff MUST be able to record the result of contacting a guardian about an absence.
- **FR-018**: The system MUST NOT send messages to guardians in this release.

#### Registers and percentages

- **FR-019**: The system MUST show a monthly register of a section and the attendance of one student in a year.
- **FR-020**: Percentages MUST follow the definition in Terms, count only marked school days while the student
  had a place, and show the days attended and held beside them.
- **FR-021**: Each school MUST be able to set a percentage below which students are listed as low. The system
  MUST NOT decide examination eligibility or promotion.
- **FR-022**: Registers and lists MUST be downloadable only with the export permission, and the download MUST be
  audit logged.

#### Staff attendance

- **FR-023**: The system MUST record the attendance of students only. No screen or register may include staff in
  this release.

#### Shared rules

- **FR-024**: Every action MUST require a permission at the school or campus concerned, as shown below. Teachers
  MUST see and mark only sections they are assigned to today.
- **FR-025**: A person who may not see a guardian's contacts in feature 003 MUST NOT see them here.
- **FR-026**: Marking, corrections, leave, changes of school days and downloads MUST be audit logged with the
  details required by feature 001 (its FR-034). Attendance in the history MUST be hidden from readers without
  the permission to see it.
- **FR-027**: Data MUST remain separate between organizations, including files and background work.
- **FR-028**: New permissions MUST be added to standard roles as shown below. Custom roles MUST NOT change.
- **FR-029**: The system MUST NOT use biometric, facial or card readers in this release.
- **FR-030**: All text MUST be translatable, and screens MUST work on phones and desktops and meet WCAG 2.2
  level AA.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Teacher | Other roles |
|---|---|---|---|---|---|
| Mark on the day | Yes | Yes | Yes | Own section, as class teacher | No |
| View registers and percentages | Yes | Yes | Yes | Own section, as class teacher | No |
| See today's absences and record contact | Yes | Yes | Yes | Own section, as class teacher | No |
| Record leave | Yes | Yes | Yes | Own section, as class teacher | No |
| Correct after the time limit | Yes | Yes | Yes | No | No |
| Set school days, time limit and percentage | Yes | Yes | No | No | No |
| Download | Yes | Yes | Yes | No | No |

A role given at one campus covers only that campus. A school can create a custom role for office staff.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-006 | P1 | Features 002, 003 | 1.1-1.6, EC | Marks by someone not responsible for the section |
| FR-007 to FR-009 | P1 | Feature 002 | 2.1-2.4 | Quietly removing days to raise percentages |
| FR-010 to FR-013 | P2 | FR-001 | 4.1-4.4 | Changing records to gain eligibility |
| FR-014, FR-015 | P2 | FR-001 | 5.1-5.4 | Health details of children |
| FR-016 to FR-018 | P1 | FR-001 | 3.1-3.4 | Contacts shown to the wrong staff |
| FR-019 to FR-022 | P2 | FR-007 | 6.1-6.4, EC | Mass copying of children's data |
| FR-023 | P1 | None | Review | Collecting staff data without a purpose |
| FR-024 to FR-028 | P1 | Features 001, 003 | 1.5, 3.4, SC-003, SC-006 | A child's whereabouts seen by the wrong person |
| FR-029 | P1 | None | Review | Collecting biometric data of children |
| FR-030 | P2 | Feature 001 | SC-008 | None specific |

### Key Entities *(include if feature involves data)*

- **School day rules**: weekly days off, holidays and extra working days of a year, and where they apply.
- **Register**: the attendance of a section on a date, who marked it and when.
- **Mark**: one student's status in a register, with an optional arrival time.
- **Correction**: the earlier and new value of a mark, the person, time and reason.
- **Leave**: a student's accepted absence between two dates, with a kind of reason and who asked.
- **Absence contact**: the result of contacting a guardian about an absence.
- **Attendance settings**: a school's time limit and low attendance percentage.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Marks, registers and corrections | Personal, child | Safety, and proof of attendance | While studying, then as school records require |
| Leave and kind of reason | Restricted, child. Can suggest health | Explain absences | The academic year, plus 1 year |
| Contact results | Restricted, child | Follow up absences | The academic year |
| School days and settings | Internal | Planning | With the academic year |

Retention periods are proposals. They are **unverified** and need legal review before production use. Nothing
is deleted automatically in this release.

## Legal and Regulatory Notes

Checked on 2026-12-31. This is not legal advice, and no compliance is claimed.

| Subject | What was found | Kind | Certainty |
|---|---|---|---|
| CBSE board examinations | 75% attendance is needed in classes 10 and 12, and is counted as of 1 January. Shortages go to the board with documents ([report on the circular of December 2026](https://news.careers360.com/cbse-board-exams-2027-guidelines-schools-attendance-shortage-submission-sports-olympiad-students-exam-rescheduling-class-10th-12th), [CBSE circular of 2025](https://www.cbse.gov.in/cbsenew/documents/Strict_Compliance_attendance_Eligibility_05082025.pdf)) | Board requirement | Read in search summaries. **Unverified** against the bye-laws |
| Other boards and states | Their own rules apply | Depends on the board and state | Not researched |
| Working days | At least 200 for classes 1 to 5 and 220 for classes 6 to 8 ([RTE Act schedule, unofficial copy](https://www.advocatekhoj.com/library/bareacts/rightofchildrentofree/schedule.php)) | Statutory | **Unverified** against the official text |
| Children's data | The notes of feature 003 apply | Statutory | As stated there |

For these reasons the system shows numbers and leaves decisions to the school (FR-021).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A class teacher can mark a section of 40 students with three exceptions on a phone in under 1
  minute.
- **SC-002**: The office can see every unmarked section and every unexplained absence of a campus in under 10
  seconds from opening the page.
- **SC-003**: 100% of attempts to see or change attendance outside one's permission, section, campus, school or
  organization are denied.
- **SC-004**: 95% of saves and screens finish within 2 seconds while 100 sections are marked in the same 10
  minutes.
- **SC-005**: Percentages match a calculation by hand in 100% of the test cases, including joining, moving,
  holidays, half days and leave.
- **SC-006**: 100% of corrections, leave changes, changes of school days and downloads appear in the audit
  history within 1 minute.
- **SC-007**: In 100% of tests, a lost connection neither loses the marks on the screen nor saves them twice.
- **SC-008**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2 level AA
  failures found in review.

## Assumptions

- Features 001 to 003 provide accounts, roles, audit, isolation, years, sections, class teachers and students.
- Teachers have a phone or computer with a connection when marking. Marking without any connection is not
  included.
- A student has one place at a time, so one register a day decides their attendance.
- Weekly days off are the same for all campuses of a school. Holidays can differ.
- Late counts as attended. Schools that treat several late arrivals as an absence do so outside the system.
- The school decides what leave it accepts. The system records it.
- Real student data will not be loaded before the release gates of features 001 and 003 are met.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Messages to guardians about absences | Later feature for messages. The office calls, using the absence list |
| Leave requests by guardians themselves | Parent portal feature |
| Biometric, facial, fingerprint and RFID attendance | After legal review, as the constitution requires |
| Attendance on buses, in hostels and at events | Their own features |
| Deciding examination eligibility, and condonation papers for boards | Exams feature, with verified board rules |
| Attendance twice a day or in every period | After the MVP. Marking by period needs a timetable first |
| Attendance of teachers and other staff | Staff feature, with staff leave and salaries |
| Timetables and replacement teachers | Timetable feature, after the MVP |
| Loading attendance from earlier systems | After the MVP, if schools need it |
| Predictions and analysis by AI | After the AI gateway exists |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2026-12-31 | Attendance is taken once a day, with "half day" as a status (FR-002) | Once or twice a day for each school; every period | Quickest for teachers. No timetable exists yet |
| 2026-12-31 | Students only (FR-023) | A simple daily mark for staff | Staff attendance belongs with staff leave and salaries |
| 2026-12-31 | Everyone starts as present, but nothing counts until the teacher saves (FR-005) | Everyone starts unmarked | Faster for teachers, and unmarked sections stay visible |
| 2026-12-31 | The system shows percentages and does not judge eligibility (FR-021) | Apply a board's rule | Rules differ, change and allow exceptions |

## Open Questions

None that block planning.

1. Which rules of other boards and states affect how attendance is counted or kept? This needs checking against
   official documents before those schools use the percentages.
