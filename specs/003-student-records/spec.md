# Feature Specification: Student Records

**Feature Branch**: `003-student-records` (not created)

**Created**: 2026-12-30

**Status**: Accepted by the project owner on 2026-12-30, by starting the technical plan

**Input**: User description: "Student records: student profiles, admission numbers, guardians and contacts,
enrolment of students into the classes, sections and subject combinations of an academic year, documents,
transfers and leaving, promotion to the next year, import of existing students, search, scoped to school and
campus with the roles, audit and tenant isolation of feature 001 and the academic setup of feature 002.
Source: 'SCHOOL ERP SAAS PLATFORM.docx' (sections 4, 5C, 11 and 16). Third of seven MVP features."

## Terms

- **Student**: a child or young person who studies, or has studied, at a school of the organization.
- **Admission**: a student's time at one school, from the joining date to the leaving date, under one
  **admission number**.
- **Enrolment**: a student's place in one class and section for one academic year.
- **Guardian**: a parent or another adult responsible for a student.
- **Restricted details**: details that need their own permission, because exposure could cause harm.
- **Own students**: students enrolled in a section to which a teacher is assigned today.
- **Promotion**: enrolling this year's students in the next year.
- **House**: a group of students across classes, for example for sports.

Class, section, subject combination, class teacher and subject teacher are defined in
[feature 002](../002-academic-setup/spec.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Add a student and guardians (Priority: P1)

A school administrator records a new student, the admission number and the guardians.

**Why this priority**: Attendance, fees, exams and the parent portal all need the student first.

**Independent Test**: Add a student with two guardians, then a sibling, and confirm that both children show
the same guardians.

**Acceptance Scenarios**:

1. **Given** a school, **When** an administrator enters a name, date of birth, gender, joining date and one
   guardian with a phone number, **Then** the student is added with the next admission number, which they
   may change before saving.
2. **Given** a number already used in the school, **When** it is entered again, **Then** it is refused.
3. **Given** a student with the same name and date of birth in the organization, **When** another is added,
   **Then** the administrator is warned before saving. They see details only of students they may view.
4. **Given** a guardian already recorded for one child, **When** a sibling is added, **Then** the same
   guardian can be chosen, and a later change of phone number shows for both children.
5. **Given** a saved student, **When** the name or date of birth is changed, **Then** a reason is required,
   and the old and new values are audit logged.

---

### User Story 2 - Place students in classes (Priority: P1)

A school administrator enrols students in a class and section for the year.

**Why this priority**: Every later feature works with a section's list of students.

**Independent Test**: Enrol students in two sections, move one, and confirm both lists before and after the
date of the move.

**Acceptance Scenarios**:

1. **Given** students without a place, **When** an administrator chooses several and a section, **Then** all
   are enrolled from the chosen date.
2. **Given** an enrolled student, **When** they are enrolled in a second section of the same year, **Then**
   it is refused, and moving them is offered.
3. **Given** a class with optional subjects or combinations, **When** a student's choice is recorded,
   **Then** only subjects and combinations of that class are offered.
4. **Given** a student moved to another section from a date, **When** the earlier section is viewed for an
   earlier date, **Then** the student still appears there.
5. **Given** a full section, **When** another student is enrolled, **Then** the administrator is warned and
   may continue.
6. **Given** a section, **When** roll numbers are given in order of name or admission number, **Then** each
   student has a different one, and single numbers can be changed.

---

### User Story 3 - Find students and see only what the work needs (Priority: P1)

Staff find a student and see the details that their role allows.

**Why this priority**: These are records of children. Access must be right before real data is entered.

**Independent Test**: Search as an administrator, a class teacher, a subject teacher and staff of another
campus, and compare what each sees.

**Acceptance Scenarios**:

1. **Given** a school administrator, **When** they search by part of a name, an admission number or a
   guardian's phone number, **Then** matching students of their school appear, with class and section.
2. **Given** a class teacher, **When** they open their class, **Then** they see their students' names,
   photographs, birthdays and guardian contacts, but no restricted details or documents.
3. **Given** a subject teacher, **When** they view their students, **Then** guardian contacts are not shown.
4. **Given** a teacher whose assignment ended yesterday, **When** they open a former student by address,
   **Then** the student appears not to exist.
5. **Given** someone allowed to see restricted details, **When** they open them, **Then** the viewing itself
   is audit logged.
6. **Given** a school that has turned on only PEN, **When** an administrator edits a student, **Then** PEN is
   offered as an optional restricted detail, and APAAR ID and social category are not shown.

---

### User Story 4 - Bring in existing students (Priority: P1)

A school administrator loads the present students from a spreadsheet file.

**Why this priority**: Schools already have hundreds or thousands of students. Entering them by hand would
stop them from starting.

**Independent Test**: Load a file of 1,000 students containing deliberate mistakes, correct it, and confirm
that the number of students and guardians is right.

**Acceptance Scenarios**:

1. **Given** a school with classes, **When** an administrator downloads the template, **Then** it shows the
   columns, which of them are required, and examples.
2. **Given** a filled file, **When** it is checked, **Then** every problem is listed with its row and reason,
   and nothing has been saved.
3. **Given** a file with no problems, **When** it is confirmed, **Then** all students, guardians and
   enrolments are saved, or none are.
4. **Given** rows that match existing students, **When** the file is checked, **Then** they are listed and
   left out. Existing records are never overwritten.
5. **Given** siblings with the same guardian name and phone number, **When** they are loaded, **Then** the
   administrator sees the proposed matches and confirms them.

---

### User Story 5 - Move students to the next year (Priority: P2)

A school administrator promotes the students of each section to the prepared next year.

**Why this priority**: It is needed once a year, after the first year is in use.

**Independent Test**: Promote a section with one student repeating and one leaving, and confirm that this
year's records are unchanged.

**Acceptance Scenarios**:

1. **Given** a planned next year, **When** an administrator opens a section, **Then** each student has a
   proposed next class, and can be marked to promote, repeat, or not continue.
2. **Given** the choices, **When** they are checked, **Then** counts and problems are shown before saving.
3. **Given** a saved promotion, **When** a mistake is found before the new year becomes current, **Then**
   the student's place in the new year can be changed or removed.
4. **Given** students without a decision, **When** the new year is made current, **Then** the administrator
   sees how many there are and must confirm.
5. **Given** a student in the last class of the school, **When** the section is promoted, **Then** they are
   proposed as completing school, not for a further class.

---

### User Story 6 - Transfer and leaving (Priority: P2)

A school administrator records that a student moves to another campus or school, or leaves.

**Why this priority**: Lists must be right, and records of former students are requested for many years.

**Independent Test**: Record a student as leaving, confirm that they are on no list after that date, then
find them as a former student and readmit them.

**Acceptance Scenarios**:

1. **Given** an enrolled student, **When** the last day and reason for leaving are recorded, **Then** they
   leave the section's list after that day and remain searchable as a former student.
2. **Given** a former student, **When** they return, **Then** their earlier record is reopened with a new
   admission, and their history is kept.
3. **Given** a student moving to another campus of the same school, **When** the move is recorded, **Then**
   the admission number stays the same.
4. **Given** a student moving to another school of the organization, **When** staff with permission at both
   schools record it, **Then** one admission ends and another begins, for the same student.
5. **Given** a student who has left and a transfer certificate that the school prepared elsewhere, **When** an
   administrator records its number and issue date, with a copy if available, **Then** they show in the
   student's leaving details. A number already used in the school is refused.

---

### User Story 7 - Keep documents and consents (Priority: P2)

A school administrator stores copies of documents and records what the guardians have agreed to.

**Why this priority**: The records are useful without it, but paper files are slow to find.

**Independent Test**: Add a birth certificate, confirm that a class teacher cannot see it, and confirm that
each viewing is logged.

**Acceptance Scenarios**:

1. **Given** a student, **When** an administrator adds a PDF or picture and its kind, **Then** it is checked
   for harmful content before anyone can open it.
2. **Given** a stored document, **When** someone with permission opens it, **Then** the viewing is audit
   logged. Without permission, the document is not even listed.
3. **Given** a consent, such as for using photographs, **When** a guardian gives or withdraws it, **Then**
   who, when and how it was given are kept, and the present state is clear.

---

### User Story 8 - Houses (Priority: P3)

A school administrator groups students into houses.

**Why this priority**: Only some schools use houses, and no other MVP feature needs them.

**Independent Test**: Create two houses and give students to each, singly and for a whole section.

**Acceptance Scenarios**:

1. **Given** a school with houses, **When** students of a section are shared out, **Then** the numbers in
   each house differ by no more than one, and single students can be changed.
2. **Given** a school without houses, **When** staff use student records, **Then** houses are not shown.

### Edge Cases

- Only one name, or a very long one, in any Indian script: accepted. A family name is optional.
- Date of birth unknown: a student cannot be added without one. The school enters the date on the
  document that it accepts.
- No guardian phone number: refused for a new student. An imported student may lack one and is listed as
  incomplete.
- Two children share a name and date of birth, such as in different families: allowed after the warning.
- Parents live apart: each guardian has a separate address, and the main contact can be chosen.
- A guardian must not be contacted or may not collect the child: a restricted note is kept and shown to
  those allowed.
- A guardian is also a member of staff: the two records are not linked.
- Two administrators edit the same student: the second is told, as in feature 002.
- A section, class or optional subject is removed while students use it: refused, or the affected students
  are shown for confirmation.
- The academic year is closed: its enrolments, choices and roll numbers cannot change.
- A student joins mid-year or leaves on the first day: the dates decide which lists show them.
- A record was created by mistake: it can be deleted only before the student has any enrolment. Duplicate
  students cannot be merged in this release.
- An import file has unreadable characters, formulas or too many rows: it is refused with the reason.
- The connection fails during an import or promotion: nothing is saved twice.

## Requirements *(mandatory)*

### Functional Requirements

#### Students and admission numbers

- **FR-001**: Authorized administrators MUST be able to add a student with a name, date of birth, gender,
  joining date, campus and at least one guardian, and optional photograph, address, mother tongue,
  nationality and previous school.
- **FR-002**: Each admission number MUST be unique within a school and never used again. The system MUST
  propose the next number in the school's own pattern.
- **FR-003**: A student MUST have one record in an organization, with a separate admission for each stay at
  a school.
- **FR-004**: System MUST warn about a probable duplicate before saving. It MUST NOT reveal anything about
  students outside the person's scope, except that a possible match exists.
- **FR-005**: Changes to name, date of birth, gender or admission number of a saved student MUST require a
  reason. Earlier values MUST remain visible in the history.
- **FR-006**: The system MUST NOT collect Aadhaar numbers, biometric data or medical details in this
  release.
- **FR-007**: Each school MUST be able to turn on, one by one, these details for government reporting: PEN,
  APAAR ID and social category. All MUST be off at first, optional for each student, and restricted. Turning
  one off MUST hide it without deleting what was recorded.

#### Guardians

- **FR-008**: Each guardian MUST have a name, relationship to the student and at least one phone number, and
  optionally an email address, address, occupation and preferred language.
- **FR-009**: One guardian MUST be linkable to several students. Each student MUST have one main contact and
  MAY have further emergency contacts.
- **FR-010**: Recording a guardian MUST NOT create an account or send a message.

#### Enrolment

- **FR-011**: Administrators MUST be able to enrol one or several students in a section. A student MUST have
  at most one enrolment at a time in an organization.
- **FR-012**: Moving a student between sections MUST keep the dates of both places. The list of a section
  MUST be available for any date of the year.
- **FR-013**: A student's combination and optional subjects MUST come from those of the class in that year.
  Compulsory subjects apply to every student of the class.
- **FR-014**: Roll numbers MUST be unique within a section and year. They MAY be given to a whole section at
  once.
- **FR-015**: Exceeding a section's seats MUST cause a warning, not a refusal.
- **FR-016**: Enrolments MUST follow the closed-year rules of feature 002 (its FR-005 and FR-021), and
  classes or sections with enrolments MUST NOT be deleted.

#### Access and search

- **FR-017**: Every action MUST require a permission at the school or campus concerned, as shown below.
- **FR-018**: Teachers MUST see only their own students. Only class teachers MUST see guardian contacts.
  Access MUST end with the assignment.
- **FR-019**: Restricted details, documents and notes on contact limits MUST each be hidden from people
  without the permission, including in search, lists, files and history.
- **FR-020**: Staff MUST be able to search students in their scope by name, admission number and, where they
  may see it, guardian name or phone number, and filter by year, class, section and status.
- **FR-021**: Lists MUST be downloadable only by people with the export permission. A download MUST contain
  only details that the person may view, and MUST be audit logged.

#### Import

- **FR-022**: Administrators MUST be able to load students, guardians and enrolments from a spreadsheet file
  of up to 5,000 rows, based on a template.
- **FR-023**: Loading MUST show all problems first, MUST save everything or nothing, and MUST NOT change
  existing students.
- **FR-024**: Uploaded import files MUST be deleted within 24 hours of use.

#### Next year, transfer and leaving

- **FR-025**: Administrators MUST be able to promote a section, choosing for each student to promote, repeat
  or not continue. The system MUST NOT decide from marks or attendance in this release.
- **FR-026**: Promotion MUST save a section fully or not at all, and MUST NOT change the earlier year.
- **FR-027**: Leaving MUST record the last day and a reason, end the enrolment, and keep the record.
- **FR-028**: Readmission MUST reuse the student's record.
- **FR-029**: A move to another school of the organization MUST require permission at both schools. The
  earlier school MUST keep access to its own part of the history only.
- **FR-037**: Administrators MUST be able to record the number and issue date of a transfer certificate for a
  student who has left, and store a copy. The number MUST be unique within the school. Later changes MUST
  require a reason. The system MUST NOT create the certificate in this release.

#### Documents and consents

- **FR-030**: Administrators MUST be able to store PDF and picture files of up to 10 MB for a student, with a
  kind such as birth certificate. Files MUST be scanned before use.
- **FR-031**: Administrators MUST be able to record that the guardians received the school's privacy notice,
  and to record consents and their withdrawal for purposes defined by the school.

#### Houses

- **FR-032**: Schools MAY define houses and place students in them.

#### Shared rules

- **FR-033**: System MUST audit every change in this feature, every viewing of restricted details and
  documents, every import and every download, with the details required by feature 001 (its FR-034). The
  history itself MUST follow FR-019.
- **FR-034**: Data MUST remain separate between organizations, including search results, files and
  background work.
- **FR-035**: New permissions MUST be added to standard roles as shown below. Custom roles MUST NOT change.
- **FR-036**: All text MUST be translatable, and screens MUST work on phones and desktops and meet WCAG 2.2
  level AA.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Teacher | Accountant | Other roles |
|---|---|---|---|---|---|---|
| View name, photograph, class and roll number | Yes | Yes | Yes | Own students | Yes | No |
| View birthday | Yes | Yes | Yes | Own students | No | No |
| View guardian contacts | Yes | Yes | Yes | Own class, as class teacher | Yes | No |
| View restricted details and documents | Yes | Yes | Yes | No | No | No |
| Add and change students and guardians | Yes | Yes | No | No | No | No |
| Enrol, move, promote, record leaving | Yes | Yes | No | No | No | No |
| Turn on details for government reporting | Yes | Yes | No | No | No | No |
| Import | Yes | Yes | No | No | No | No |
| Download lists | Yes | Yes | No | No | No | No |

A role given at one campus covers only the students of that campus. A school can create a custom role for
office staff.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-003 | P1 | Feature 002 | 1.1, 1.2, EC | Records mixed between children |
| FR-004 | P1 | FR-001 | 1.3 | Learning that a child attends another school |
| FR-005 | P1 | FR-001 | 1.5 | Quiet changes of identity |
| FR-006, FR-007 | P1 | FR-001 | 3.6, SC-003 test set | Collecting more than needed about children |
| FR-008 to FR-010 | P1 | FR-001 | 1.1, 1.4, EC | A child located through a guardian's details |
| FR-011 to FR-016 | P1 | Feature 002 | 2.1-2.6, EC | Access through a wrong place on a list |
| FR-017 to FR-020 | P1 | Features 001, 002 | 3.1-3.6 | Exposure of children's data to staff |
| FR-021 | P2 | FR-019 | SC-003 test set | Mass copying of children's data |
| FR-022 to FR-024 | P1 | FR-011 | 4.1-4.5, EC | Harmful files; forgotten copies |
| FR-025, FR-026 | P2 | FR-011 | 5.1-5.5, EC | None specific |
| FR-027 to FR-029 | P2 | FR-003 | 6.1-6.4 | Former school keeping access |
| FR-037 | P2 | FR-027, FR-030 | 6.5 | Altered or false certificate records |
| FR-030, FR-031 | P2 | FR-019 | 7.1-7.3 | Exposure of identity documents |
| FR-032 | P3 | FR-001 | 8.1, 8.2 | None specific |
| FR-033 to FR-035 | P1 | Feature 001 | 3.5, 7.2, SC-003, SC-006 | Undetected misuse |
| FR-036 | P2 | Feature 001 | SC-008 | None specific |

### Key Entities *(include if feature involves data)*

- **Student**: belongs to an organization; has identity details, photograph and address.
- **Admission**: a student's stay at one school; has a number, dates, status, reason for leaving and the
  number and issue date of the transfer certificate.
- **Guardian**: belongs to an organization; has contact details.
- **Guardian link**: the relationship of a guardian to a student, and whether they are the main contact.
- **Enrolment**: places a student in a section between two dates, with a roll number.
- **Subject choice**: the combination and optional subjects of a student in a year.
- **Student document**: a scanned file with a kind and who added it.
- **Consent**: a purpose, the guardian, the state, and when and how it was given.
- **House**: a named group in a school.
- **Import**: a file check with its result and who confirmed it.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Student name, gender, birthday, photograph, class | Personal, child | Identify and teach the student | While studying, then as school records require |
| Admission and leaving details | Personal, child | Prove attendance at the school | Long term. Schools are asked for these for decades |
| Guardian contacts, addresses | Personal | Contact the family; emergencies | While studying, then 1 year |
| PEN, APAAR ID and social category, where turned on | Restricted, child | Government reporting | While studying, then as reporting requires |
| Notes on contact limits | Restricted, child | Safety of the child | While studying |
| Documents | Restricted, child | Check identity and age | While studying, then 1 year |
| Consents and notices | Personal | Show what was agreed | As long as the related data, plus 3 years |
| Import files | Restricted, child | Load existing students | 24 hours |

Retention periods are proposals. They are **unverified** and need legal review before production use.
Nothing is deleted automatically in this release, except import files.

## Legal and Regulatory Notes

Checked on 2026-12-30. This is not legal advice, and no compliance is claimed.

| Subject | What was found | Kind | Certainty |
|---|---|---|---|
| Digital Personal Data Protection Act and Rules | Verifiable parental consent for children's data, with exceptions that include education ([government summary](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf)) | Statutory | Read in the summary |
| Exemption for schools | Limited to educational activities and the safety of enrolled children, in the Fourth Schedule ([unofficial copy](https://www.dpdpa.com/schedule/schedule4.html)) | Statutory | **Unverified** against the Gazette |
| Start | Most duties, including those for children, start on 13 May 2027 ([unofficial copy](https://dpdpa.com/dpdparules.html)) | Statutory | **Unverified** against the Gazette |
| PEN, APAAR ID and social category | School forms for UDISE+ ask for them. No official field list was found | Depends on the state and school | **Unverified** |
| CBSE transfer certificate | The bye-laws refer to a prescribed format. The format itself was not found | Board requirement | **Unverified** |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An administrator can add a student with two guardians and a place in a class in under 3
  minutes.
- **SC-002**: A school can load 1,000 existing students in under 2 hours, including correction of its file.
- **SC-003**: 100% of attempts to view, find, change, open or download anything outside one's permission,
  campus, school or organization are denied, for every kind of detail.
- **SC-004**: 95% of searches show results within 2 seconds in a school with 5,000 present and 20,000 former
  students.
- **SC-005**: A year's promotion of 1,000 students can be completed in under 1 hour.
- **SC-006**: 100% of changes, viewings of restricted details, imports and downloads appear in the audit
  history within 1 minute.
- **SC-007**: In 100% of tests, a failed import or promotion leaves no partial data, and earlier years are
  unchanged.
- **SC-008**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2 level
  AA failures found in review.

## Assumptions

- Features 001 and 002 provide staff accounts, roles, audit, isolation, years, classes, sections, subjects
  and teacher assignments.
- Gender is recorded as female, male or other, or as not stated.
- A student is taught at one school at a time.
- Students whom the school has not yet accepted are not recorded here. Enquiries and applications belong to
  an admissions feature.
- The school decides who is promoted. Rules based on results come with the exams feature.
- The school remains responsible for its own notices and consents. The system only records them.
- Real student data will not be loaded before the legal review, the independent security review and a tested
  backup.
- School sizes and time targets are planning estimates, not measurements.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Enquiries, applications, entrance tests and admission fees | Admissions feature, after the MVP |
| Student and parent accounts | Parent portal feature |
| Medical details | Separate feature after legal review, as the constitution requires |
| Aadhaar numbers | Not needed for school work. Reconsider only with legal advice |
| Attendance, fees, marks, report cards | Their own MVP features |
| Automatic promotion rules | Exams feature |
| Creating transfer certificates | After official formats for each board and state are collected |
| Student identity cards | After the MVP |
| Direct exchange with UDISE+, APAAR or DigiLocker | After official access and rules are confirmed |
| Alumni services | After the MVP. Former students stay searchable |
| Merging duplicate students | After the MVP, if schools need it |
| Permanent deletion and full export on request | Separate feature, already listed in feature 001. Needed before 13 May 2027 or the first real customer |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2026-12-30 | Teachers see only their own students (FR-018). Follows feature 002, FR-017 | All students of the campus | Least access to children's data |
| 2026-12-30 | One student record in an organization, with an admission for each school (FR-003) | A new record at each school | Keeps history through transfers and readmission |
| 2026-12-30 | PEN, APAAR ID and social category can be recorded, off at first and restricted (FR-007) | Leave them out | Schools need them for reporting, and each collects only what it needs |
| 2026-12-30 | Transfer certificates are recorded, not created (FR-037) | One general format; formats for each board | No official format was found, and a wrong one could be refused |

## Open Questions

None that block planning.

1. How long must each kind of record be kept, and does the exemption for schools cover every purpose here?
   This needs legal review before real data is entered.
