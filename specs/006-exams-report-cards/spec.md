# Feature Specification: Exams and Report Cards

**Feature Branch**: `feature/exams`

**Created**: 2026-12-31

**Status**: Approved by the project owner on 2026-12-31, together with the plan

**Input**: User description: "Exams" for the sixth of seven MVP features: assessment plans by year and class, grading
scales, exam timetable, marks entry by subject teachers, checking and locking, corrections with approval, calculated
results, co-scholastic grades and remarks, publishing, report cards and result sheets, with the roles, audit and tenant
isolation of feature 001, the setup of feature 002, the students of feature 003 and the attendance of feature 004.
Source: 'SCHOOL ERP SAAS PLATFORM.docx' (section 5F). The parent portal is a separate later spec.

## Terms

- **Exam**: a named assessment in a year, such as Unit Test 1, Half-yearly or Annual.
- **Part**: a separately marked piece of a subject in an exam, such as theory, practical or internal assessment.
- **Assessment plan**: the exams, subjects, parts, maximum marks, pass marks and weights of a class in one year.
- **Weight**: how much an exam counts in the result of a term or year.
- **Grading scale**: ranges of percentages and the grade of each, such as 91 to 100 = A1.
- **Mark sheet**: the marks of one section, for one subject in one exam.
- **Submitted**: the teacher says a mark sheet is complete. The teacher can no longer change it.
- **Published**: results are final and report cards can be issued.
- **Correction**: a change to a mark after publishing.
- **Co-scholastic area**: something graded without marks, such as art, sports or discipline.
- **Result**: the outcome of a student for a term or year: totals, percentage, grades, and passed or not passed.

Class, section, subject, combination, subject teacher, class teacher and board are defined in
[feature 002](../002-academic-setup/spec.md); student, place and own students in
[feature 003](../003-student-records/spec.md); attendance percentage in
[feature 004](../004-student-attendance/spec.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Set up exams and grading (Priority: P1)

A school administrator defines the exams of a year, what each subject is marked out of, and how grades are given.

**Why this priority**: Marks cannot be entered or calculated without it.

**Independent Test**: Set up a half-yearly and an annual exam for one class, with theory and practical in one subject
and a grading scale, and check the plan's totals.

**Acceptance Scenarios**:

1. **Given** a class and its subjects, **When** an administrator adds an exam with parts, maximum marks and pass marks,
   **Then** the total of each subject is shown.
2. **Given** several exams, **When** weights are set, **Then** the plan is accepted only if the weights of the
   year add up to 100%. The weights within each term follow from them and are shown.
3. **Given** a grading scale, **When** its ranges overlap, leave a gap or do not cover 0 to 100, **Then** it is refused
   with the reason.
4. **Given** last year's plan, **When** it is copied to another year or class, **Then** it can be changed before saving.
5. **Given** a plan with marks already entered, **When** a maximum mark, weight or scale is changed, **Then** the
   administrator first sees which mark sheets are affected. **Given** published results use it, **Then** the change is
   refused.

---

### User Story 2 - Enter marks (Priority: P1)

A subject teacher enters the marks of their section, on a computer or phone.

**Why this priority**: This is the main work of the feature, done by every teacher.

**Independent Test**: As the mathematics teacher of a section, enter marks for 40 students, with one absent and one
exempt, and submit.

**Acceptance Scenarios**:

1. **Given** an assigned teacher, **When** they open exams, **Then** only their own sections and subjects are listed,
   with what is still missing.
2. **Given** a mark sheet, **When** a mark above the maximum, below zero or not a number is entered, **Then** it is
   refused at that student, and the other marks are kept.
3. **Given** a student who was absent or is exempt, **When** this is chosen instead of a mark, **Then** it is stored as
   such and never as zero.
4. **Given** a sheet with students missing, **When** the teacher submits it, **Then** it is refused and the missing
   students are named.
5. **Given** a lost connection, **When** the teacher saves again, **Then** nothing is lost or entered twice.
6. **Given** a student who does not take the subject, **When** the sheet is opened, **Then** they are not listed.
7. **Given** a teacher who is not assigned, **When** they try to open the sheet, **Then** it is refused.

---

### User Story 3 - Check and publish results (Priority: P1)

The school checks submitted marks, returns doubtful ones and publishes results.

**Why this priority**: Families must see only checked results.

**Independent Test**: Submit all sheets of a section, return one, submit it again, publish, and check that teachers can
no longer change marks.

**Acceptance Scenarios**:

1. **Given** an exam, **When** an authorised person opens it, **Then** progress by section and subject is shown: not
   started, in progress, submitted.
2. **Given** a submitted sheet that looks wrong, **When** it is returned with a note, **Then** its teacher can change it
   and submit again.
3. **Given** sheets that are missing, **When** someone tries to publish the section, **Then** it is refused and the
   missing sheets are listed.
4. **Given** all sheets are submitted, **When** the results are previewed, **Then** totals, grades and results are shown
   with students who did not pass, were absent or have unusual marks.
5. **Given** a preview, **When** it is published, **Then** the marks and the rules used are fixed, and the person and
   time are recorded.

---

### User Story 4 - Print report cards (Priority: P1)

Staff print or download the report cards of a student or a whole section.

**Why this priority**: It is what families receive.

**Independent Test**: Print a section of 40 and compare three cards with a calculation by hand.

**Acceptance Scenarios**:

1. **Given** published results, **When** a report card is opened, **Then** it shows school, student, marks and grades by
   subject, result, attendance, co-scholastic grades, remarks and places for signatures.
2. **Given** a section, **When** its report cards are requested, **Then** one file with every student is made.
3. **Given** results that are not published, **When** a report card is requested, **Then** it is refused.
4. **Given** a scale or school name that changes later, **When** an old report card is printed again, **Then** it still
   shows what was issued.
5. **Given** a student with fees overdue, **When** a report card is printed, **Then** nothing stops it, and no fee
   information appears on it.

---

### User Story 5 - Correct a published mark (Priority: P2)

A mistake found after publishing is corrected openly, with a second person agreeing.

**Why this priority**: Mistakes and rechecking happen. Hidden changes to marks destroy trust.

**Independent Test**: Ask for a correction from 45 to 54, approve it as another person, and check the new result, the
new report card and the history.

**Acceptance Scenarios**:

1. **Given** a published mark, **When** a correction is asked for with a reason, **Then** nothing changes until an
   authorised second person approves it.
2. **Given** one's own request, **When** the same person tries to approve it, **Then** it is refused.
3. **Given** an approved correction, **When** the result is opened, **Then** it is calculated again with the rules of
   its publishing, and old mark, new mark, people, times and reason stay visible to authorised staff.
4. **Given** a report card issued before, **When** a new one is printed, **Then** it is marked as revised with its date,
   and the earlier version stays available to authorised staff.

---

### User Story 6 - Co-scholastic grades and remarks (Priority: P2)

The class teacher gives grades for areas without marks, and writes a remark for each student.

**Why this priority**: Most Indian report cards contain them, but results can be calculated without them.

**Independent Test**: Grade two areas and write remarks for a section, publish, and check the report cards.

**Acceptance Scenarios**:

1. **Given** areas defined by the school, **When** the class teacher opens the section, **Then** each student can be
   graded with the school's own scale for them.
2. **Given** remarks, **When** they are written, **Then** a length limit is shown and the text appears on the card.
3. **Given** areas or remarks that are missing, **When** the results are previewed, **Then** this is shown. It stops
   publishing only if the school requires them.

---

### User Story 7 - Exam timetable (Priority: P2)

The school plans the date and time of each paper.

**Why this priority**: Useful before each exam, but marks can be entered without it.

**Independent Test**: Plan five papers for two classes, try to put two papers of one class at the same time, and print
the timetable.

**Acceptance Scenarios**:

1. **Given** an exam, **When** papers are given a date, start and end time, **Then** the timetable of each class is shown
   and can be printed.
2. **Given** two papers that one student would have to take at the same time, **When** the second is saved, **Then** it
   is refused with the reason.
3. **Given** a holiday or weekly day off, **When** a paper is planned on it, **Then** staff are warned and may continue.

---

### User Story 8 - Result sheets and comparisons (Priority: P3)

Leaders see how a section or subject did.

**Why this priority**: It helps improve teaching, after the results themselves work.

**Independent Test**: Publish two sections and check averages, grade counts and pass counts by hand.

**Acceptance Scenarios**:

1. **Given** published results, **When** the result sheet of a section is opened, **Then** every student, subject, total,
   percentage and grade is shown, with the average, highest and lowest of each subject.
2. **Given** the export permission, **When** a sheet is downloaded, **Then** the file matches the screen, and the
   download is audit logged.
3. **Given** a teacher, **When** they open results, **Then** they see only their own subjects, or all subjects of the
   section where they are class teacher.

### Edge Cases

- A student who joins during the year: exams before the joining date are left out, and the remaining weights are scaled
  up in proportion. The card says so.
- A student who moves to another section or class: marks stay with the student. Marks of another class are not used for
  the new class unless staff decide so with a reason.
- A student who left before the exam is not listed. One who left after it keeps the marks.
- A student absent from a part: the part counts as zero and is shown as absent, unless the school marks the student
  exempt. The subject is then not passed in that exam. In the result of a term or year, the total decides.
- An exempt part is left out of both the total and the maximum. If everything is exempt, no result is calculated.
- Rounding: calculations keep full precision, and only the final figure is rounded, by the rule in the plan. A grade is
  decided from the figure shown.
- A mark exactly on the edge of two grades gets the higher one.
- Two people change one mark sheet at once: the second sees the change before saving.
- The teacher of a subject changes during the year: the new one continues, and the history keeps who entered what.
- A subject without a teacher: an authorised administrator can enter its marks, and the history shows this.
- A paper is cancelled or a question was wrong: the plan is changed before publishing, or marks are corrected after.
- A closed year: results can be read and printed. Corrections need an administrator who may reopen a year.
- The only person who may approve is also the one who asks: it waits until a second person has the permission.
- A re-exam after a failed subject: recorded as its own exam, and the first result stays visible.

## Requirements *(mandatory)*

### Functional Requirements

#### Setup

- **FR-001**: Authorised administrators MUST be able to define, for each class and year, exams, the subjects and parts in
  each, maximum marks, pass marks and weights. All MUST be data of the school, not fixed in the system.
- **FR-002**: Authorised administrators MUST be able to define grading scales for scholastic and co-scholastic areas,
  and choose one for each class and year.
- **FR-003**: Plans and scales MUST be checked: weights of a year add up to 100%, pass marks do not exceed maximum marks, and
  scales have no gap or overlap.
- **FR-004**: Plans MUST be copyable between classes and years, and shown before saving.
- **FR-005**: Plans and scales used by published results MUST NOT change those results. A change applies only to results
  published later.
- **FR-006**: Any example plan or scale that the system offers MUST be called an example. It MUST NOT be presented as a
  requirement of a board.

#### Marks

- **FR-007**: Teachers MUST be able to enter marks only for sections and subjects assigned to them. Authorised
  administrators MAY enter them for others, and the history MUST show it.
- **FR-008**: A mark MUST be a number from zero to the maximum, with at most two decimals, or absent, or exempt. A
  missing mark MUST NOT be treated as zero.
- **FR-009**: Only students with a place in the section who take the subject MUST be listed.
- **FR-010**: Saving again after a lost connection MUST NOT lose or duplicate marks, and MUST NOT silently overwrite
  marks saved by someone else.
- **FR-011**: A teacher MUST submit a complete mark sheet. After that only a person who may check marks can return it,
  with a note.
- **FR-012**: The class teacher MUST be able to give co-scholastic grades and a remark to each student of the section.

#### Results and publishing

- **FR-013**: Submitted marks MUST be checked before they are published. The person who may publish, normally the
  principal, checks them. A separate check by the class teacher MUST NOT be required.
- **FR-014**: The system MUST calculate totals, percentages, grades and passed or not passed from the plan, and show the
  calculation of any student's result to staff who may see it.
- **FR-015**: Publishing MUST be for a whole section and exam or term, MUST be refused while a required mark sheet is
  missing, and MUST need an explicit confirmation by a person with the permission.
- **FR-016**: Publishing MUST fix the marks, rules, names and attendance used, so that a card printed later is the same.
- **FR-017**: The system MUST NOT promote, hold back or remove a student because of a result. It shows results to staff,
  who decide in feature 003.
- **FR-018**: Ranks MUST be off until a school turns them on, and then MUST be shown only to staff unless the school also
  chooses to print them.
- **FR-019**: Attendance on cards MUST come from feature 004. The system MUST NOT decide who may sit an exam.

#### Corrections

- **FR-020**: A published mark MUST change only through a request with a reason, approved by a second person with the
  permission. Nobody may approve their own request.
- **FR-021**: Each correction MUST keep the old and new value, reason, people and times, and MUST recalculate the result
  with the rules used at publishing.
- **FR-022**: AI MUST NOT enter, change, check or publish marks or remarks in this feature.

#### Report cards and other papers

- **FR-023**: Authorised staff MUST be able to open, print and download the report card of one student or of a section.
- **FR-024**: Report cards MUST show the content of scenario 4.1 in one standard layout. Each school MUST be able to
  choose whether marks, grades, attendance, co-scholastic grades, remarks and ranks appear.
- **FR-025**: A card printed after a correction MUST be marked as revised, and earlier versions MUST be kept.
- **FR-026**: Report cards MUST NOT be withheld because of fees, and MUST NOT show fee information.
- **FR-027**: Report cards MUST NOT look like certificates or mark sheets issued by a board.
- **FR-028**: Authorised staff MUST be able to plan and print an exam timetable, without two papers for one student at
  the same time.
- **FR-029**: Result sheets MUST show marks, averages and counts, and MUST match the published results.

#### Shared rules

- **FR-030**: Every action MUST require a permission at the school or campus concerned, as shown below. People who
  publish or approve MUST use two-step verification.
- **FR-031**: Marks that are not published MUST be visible only to the teacher concerned and to people who check them.
- **FR-032**: Every change of a plan, submission, return, publishing, correction and download MUST be audit logged with
  the details required by feature 001 (its FR-034).
- **FR-033**: Data MUST remain separate between organizations, including report cards, files and background work.
- **FR-034**: New permissions MUST be added to standard roles as shown below. Custom roles MUST NOT change.
- **FR-035**: All text MUST be translatable. Screens MUST work on phones and desktops and meet WCAG 2.2 level AA.
- **FR-036**: The system MUST NOT send results to families in this release.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Teacher | Accountant and other roles |
|---|---|---|---|---|---|
| Set up exams, plans, scales and settings | Yes | Yes | No | No | No |
| Plan the exam timetable | Yes | Yes | Yes | No | No |
| See the exam timetable | Yes | Yes | Yes | Yes | No |
| Enter and submit marks | Yes | Yes | No | Own subjects | No |
| Give co-scholastic grades and remarks | Yes | Yes | No | Own section, as class teacher | No |
| Check, return and publish | Yes | No | Yes | No | No |
| Ask for a correction | Yes | Yes | Yes | Own subjects | No |
| Approve a correction | Yes | No | Yes | No | No |
| See results | Yes | Yes | Yes | Own subjects, or own section as class teacher | No |
| Print report cards | Yes | Yes | Yes | Own section, as class teacher | No |
| Download result sheets | Yes | Yes | Yes | No | No |

A role given at one campus covers only the students of that campus.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-006 | P1 | Feature 002 | 1.1-1.5, 4.4 | Results changed by changing rules |
| FR-007 to FR-011 | P1 | FR-001, feature 003 | 2.1-2.7, EC | Marks changed by the wrong person |
| FR-012 | P2 | Feature 002 | 6.1-6.3 | Hurtful remarks about a child |
| FR-013 to FR-016 | P1 | FR-011 | 3.1-3.5, SC-003, EC | Unchecked results reach families |
| FR-017 to FR-019 | P1 | FR-014, feature 004 | Review, 4.1 | Harm to a child by an automatic decision |
| FR-020, FR-021 | P2 | FR-015 | 5.1-5.4 | Marks changed secretly |
| FR-022 | P1 | None | Review | Marks changed without a person |
| FR-023 to FR-027 | P1 | FR-015 | 4.1-4.5, 5.4 | A child's results shown to others; false documents |
| FR-028 | P2 | FR-001 | 7.1-7.3 | None specific |
| FR-029 | P3 | FR-015 | 8.1-8.3 | Results of many children in one file |
| FR-030 to FR-034 | P1 | Feature 001 | 2.7, 8.2, 8.3, SC-005, SC-006 | Undetected misuse |
| FR-035, FR-036 | P2 | Feature 001 | SC-008, review | None specific |

### Key Entities *(include if feature involves data)*

- **Exam**: a named assessment of a year, with its term and dates.
- **Assessment plan**: subjects, parts, maximum and pass marks and weights for a class and year.
- **Grading scale**: ranges and grades, in versions.
- **Exam paper**: the date and time of a subject in an exam.
- **Mark sheet**: one section, subject and exam, with its state and history.
- **Mark**: a number, absent or exempt, for one student and part.
- **Co-scholastic area**, **Co-scholastic grade** and **Remark**: what is judged without marks.
- **Result**: the calculated outcome of a student, fixed when published.
- **Correction request**: old and new mark, reason, who asked and who decided.
- **Report card**: an issued version of a student's result.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Marks, results, report cards | Restricted, child | Teaching, and proof of results | While a student, plus a period to be confirmed for the school's records |
| Remarks and co-scholastic grades | Restricted, child | Report to families | With the report card |
| Corrections and reasons | Restricted, child | Proof of changes | With the result |
| Plans, scales and timetable | Internal | Setup | With the results that use them |

Retention periods are proposals. They are **unverified** and need legal advice.

## Legal and Regulatory Notes

Checked on 2026-12-31 in search summaries. This is not legal advice, and no compliance is claimed.

| Subject | What was found | Kind | Certainty |
|---|---|---|---|
| Classes 5 and 8 | A regular exam at the end of the year. A child who does not meet the criteria gets extra teaching and a re-exam within two months, may then be held back, and may not be expelled before finishing elementary education ([Ministry of Education](https://pib.gov.in/PressReleasePage.aspx?PRID=2087535), [rules](https://dsel.education.gov.in/sites/default/files/rte/rte-amendment.pdf)). States decide whether to hold children back ([report](https://theprint.in/india/education/centre-amends-rte-rules-allows-states-uts-to-end-no-detention-policy-for-classes-5-and-8/2416571)) | Statutory, depends on the state | **Unverified** against the official text |
| CBSE marks, pass marks and grades | The search did not confirm the division of marks, pass mark or grades for 2026-27. Rules for classes 9 and 10 changed for 2026-27, including a third language that schools assess themselves ([report](https://news.careers360.com/cbse-class-10-9-syllabus-change-2026-27-3rd-language-must-advanced-maths-science-board-exams-new-subjects-internal-assessment)) | Board requirement | **Unverified** |
| CISCE pass marks | Guides disagree: 33% or 35%, by subject or overall ([example](https://school.careers360.com/boards/cisce/icse-class-10-grading-system-marking-scheme)) | Board requirement | **Unverified** |
| Holistic Progress Card, classes 1 to 8 | CBSE's note says that its schools may adopt or adapt it ([CBSE](https://cbseacademic.nic.in/hpc/pdf/note_for_teacher.pdf)). Several states have adopted it ([report](https://www.indiatvnews.com/education/news/what-is-holistic-progress-card-hpc-list-of-states-that-are-yet-to-adopt-these-cards-2025-04-18-986183)) | Recommended by CBSE; depends on the state | No circular was found that makes it compulsory. **Unverified** |
| State boards | Their own rules apply | Depends on the board | Not researched |

For these reasons each school enters its own marks, pass marks and grades (FR-001, FR-002, FR-006), and staff decide on
promotion (FR-017).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A teacher can enter and submit marks for 40 students in one subject in under 5 minutes.
- **SC-002**: A school can set up the exams of 12 classes in under 1 hour, using copies.
- **SC-003**: Totals, percentages, grades and results match a calculation by hand in 100% of the test cases, including
  absent, exempt, joining late, rounding and marks on the edge of a grade.
- **SC-004**: Report cards for a section of 40 are ready in under 1 minute, and for a school of 1,000 in under 15 minutes.
- **SC-005**: 100% of attempts to see or change marks outside one's permission, subject, campus, school or organization
  are denied.
- **SC-006**: 100% of submissions, publishings, corrections and downloads appear in the audit history within 1 minute.
- **SC-007**: 95% of screens show results within 2 seconds in a school with 5,000 students and five years of results.
- **SC-008**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2 level AA failures
  found in review.
- **SC-009**: In 100% of tests, a published report card printed again after changes to scales, plans or names shows the
  same results as when it was issued.

## Assumptions

- Features 001 to 004 provide accounts, roles, audit, isolation, classes, subjects, teachers, students and attendance.
- Exams happen on paper or in person. This feature records their marks.
- Grades come from fixed ranges of percentages. Grades that depend on the position among all students are given by boards
  in their own examinations, and are not calculated here.
- To pass, a student must reach the pass mark of each subject, and of each part that has one. A school can change this in
  its plan.
- Results of board examinations are issued by the board. The school's own exams, including pre-board exams, belong here.
- Teachers are assigned to subjects and sections as in feature 002.
- Real data will not be entered before the release gates of the earlier features are met.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Families and students seeing results | Parent portal feature |
| Messages about results | Later feature for messages |
| Online exams, question papers and question banks | After the MVP |
| Seating plans, hall tickets and invigilation duties | After the MVP |
| Remarks written by AI | After the AI gateway exists |
| Reading marks from Excel files | Later in this feature's life, if teachers need it |
| Sending internal marks to a board | Each board has its own system. Needs research |
| Automatic promotion | Staff decide (FR-017) |
| Entrance exams | Admissions feature |
| Holistic Progress Card for classes 1 to 8 | Later feature, when a school needs it. It also needs self-assessment and skill levels |
| Digital signatures and DigiLocker | After legal and technical research |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2026-12-31 | Schools enter their own marks and grades (FR-001, FR-006) | Built-in board rules | Board rules could not be verified, and they change |
| 2026-12-31 | A second person approves changes after publishing (FR-020) | One person with a reason | Same protection as fees, and required history |
| 2026-12-31 | Staff decide on promotion (FR-017) | Automatic promotion | The law differs by state, and it affects a child's life |
| 2026-12-31 | Ranks are off at first (FR-018) | Always shown | Ranking children can harm them. Some schools want it |
| 2026-12-31 | The principal checks and publishes (FR-013) | The class teacher checks first; each school chooses | Fewer steps. Chosen by the project owner |
| 2026-12-31 | One standard report card with settings (FR-024) | Also the Holistic Progress Card | Ready soonest. Chosen by the project owner |

All decisions were approved with the specification on 2026-12-31.

## Open Questions

None that block planning.

1. Which boards and states do the first schools follow? Their pass marks, grades and rules for classes 5 and 8 must be
   checked in official documents before real use.
