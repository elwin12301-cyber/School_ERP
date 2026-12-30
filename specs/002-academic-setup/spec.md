# Feature Specification: Academic Setup

**Feature Branch**: `002-academic-setup` (not created)

**Created**: 2026-12-30

**Status**: Accepted by the project owner on 2026-12-30, by starting the technical plan

**Input**: User description: "Academic setup: academic years and terms, classes, sections, subjects and
class-subject mapping, houses or streams where needed, teacher assignment to classes and subjects, and
year rollover, scoped to school and campus with the roles, audit and tenant isolation from feature 001.
Source: 'SCHOOL ERP SAAS PLATFORM.docx' (sections 3, 4, 5A and 5D). Second of seven MVP features."

## Terms

- **Academic year**: the period a school teaches in, such as June 2027 to April 2028. It is *planned*,
  *current* or *closed*.
- **Class**: a level of study, such as LKG or Class 8.
- **Section**: a group within a class at one campus in one year, such as Class 8 B.
- **Subject combination**: a named set of subjects offered in a class, such as "Science with
  Mathematics". Schools often call this a stream or group.
- **Class teacher**: the teacher responsible for a section.
- **Subject teacher**: a teacher who teaches one subject to a section.
- **Board**: the body whose curriculum is followed, such as CBSE or a state board.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Set up the academic year (Priority: P1)

A school administrator creates the academic year with its dates and terms, and makes it current.

**Why this priority**: Every section, attendance entry, fee and mark belongs to an academic year.

**Independent Test**: Create a year with two terms, make it current, and confirm that staff see it as
the current year.

**Acceptance Scenarios**:

1. **Given** a school with no academic year, **When** an administrator enters a name, dates and terms,
   **Then** a planned year is created.
2. **Given** a planned year, **When** its dates overlap another year, or its terms overlap each other or
   fall outside the year, **Then** it is refused with a message naming the problem.
3. **Given** a planned year and a current year, **When** an administrator makes the planned year current,
   **Then** they are told that the earlier year will close, and after confirming, only the new year is
   current.
4. **Given** a closed year, **When** anyone tries to change its setup, **Then** it is refused, and its
   details can still be viewed.
5. **Given** a closed year, **When** an organization administrator reopens it with a reason, **Then**
   corrections are possible until it is closed again, and both actions are audit logged.

---

### User Story 2 - Set up classes and sections (Priority: P1)

A school administrator lists the classes the school teaches and creates sections at each campus.

**Why this priority**: Students cannot be enrolled until classes and sections exist.

**Independent Test**: From an empty school, create classes and the sections of two campuses, and confirm
that each campus shows only its own sections.

**Acceptance Scenarios**:

1. **Given** a school with no classes, **When** an administrator picks from a suggested list and edits it,
   **Then** the classes exist in the chosen order, under the names the school uses.
2. **Given** a class, **When** sections A, B and C are added together at a campus with a capacity and
   medium of instruction, **Then** all three are created or none is.
3. **Given** a section named "A" in Class 8 at a campus, **When** another "A" is added to the same class,
   campus and year, **Then** it is refused.
4. **Given** an administrator of Campus 1 only, **When** they try to view or change a section at Campus 2,
   **Then** the answer is the same as for a section that does not exist.
5. **Given** a class or section that later records refer to, **When** someone tries to delete it, **Then**
   it is refused, and they are offered to deactivate it instead.
6. **Given** a school with one board, **When** classes are added, **Then** they take that board without
   being asked.
7. **Given** a school with CBSE and Cambridge, **When** an administrator adds "Class 8" for each, **Then**
   both exist, are always shown with their board, and have separate sections and subjects.
8. **Given** a class with sections in the current year, **When** someone tries to change its board, **Then**
   it is refused with the reason.

---

### User Story 3 - Set up subjects (Priority: P1)

A school administrator lists the school's subjects and chooses which are taught in each class.

**Why this priority**: Teacher assignment, homework, exams and report cards depend on it.

**Independent Test**: Create subjects, give Class 8 a compulsory and an optional subject, give Class 11
two subject combinations, and confirm that each class shows the right subjects.

**Acceptance Scenarios**:

1. **Given** a list of subjects, **When** an administrator chooses those taught in a class for a year,
   **Then** each is marked compulsory or optional.
2. **Given** several classes with the same subjects, **When** an administrator copies one class's subjects
   to the others, **Then** they see what will change before confirming.
3. **Given** Class 11, **When** an administrator creates a combination from its subjects, **Then** it is
   available for that class and year only.
4. **Given** a subject with teachers assigned in a class, **When** someone removes it from that class,
   **Then** they see the affected teachers and must confirm.
5. **Given** a subject renamed this year, **When** a closed year is viewed, **Then** it still shows the
   earlier name.

---

### User Story 4 - Assign teachers (Priority: P1)

A school administrator or principal gives each section a class teacher and each of its subjects a teacher.
Teachers see their own sections and subjects.

**Why this priority**: Attendance and marks entry will use these assignments to decide which students a
teacher may work with.

**Independent Test**: Assign a class teacher and two subject teachers, then sign in as one of them and
confirm that only their own work is listed.

**Acceptance Scenarios**:

1. **Given** a section, **When** an administrator chooses a class teacher, **Then** that person is
   responsible from the chosen date.
2. **Given** a section with a class teacher, **When** another is chosen from a later date, **Then** the
   first assignment ends the day before and both stay in the history.
3. **Given** a teacher, **When** they sign in, **Then** they see their sections and subjects for the
   current year.
4. **Given** a staff member whose account is inactive or whose roles do not cover the campus, **When**
   someone tries to assign them there, **Then** it is refused.
5. **Given** a teacher with assignments, **When** their account is deactivated or their role at that
   campus is removed, **Then** the assignments stop having effect at once and the sections are listed as
   needing a teacher.
6. **Given** a section and its subjects, **When** an administrator views it, **Then** subjects without a
   teacher are clearly shown.

---

### User Story 5 - Prepare the next year (Priority: P2)

A school administrator creates next year's setup from the current year instead of entering it again.

**Why this priority**: The first year can be entered by hand. This saves days of work every later year.

**Independent Test**: Copy a complete year, change the copy, and confirm that the original is unchanged.

**Acceptance Scenarios**:

1. **Given** a current year, **When** an administrator copies it to a new planned year, **Then** they
   choose whether to include sections, class subjects, combinations and teacher assignments, and see a
   count of each before confirming.
2. **Given** a copied year, **When** anything in it changes, **Then** the original year is unchanged.
3. **Given** inactive classes, subjects, campuses or staff in the original, **When** it is copied, **Then**
   they are left out and listed.
4. **Given** a copy that fails partway, **When** the administrator returns, **Then** nothing was created
   and they can try again.

### Edge Cases

- Two administrators edit the same item: the second to save is told that it changed and loses nothing.
- Two people make different years current at once: exactly one succeeds.
- The current year's end date passes with no new year: it stays current and administrators see a reminder.
- A campus or school is deactivated or suspended: its setup is kept but cannot be changed.
- A date falls between two years or in a gap between terms: the system shows "no term" and does not guess.
- One teacher covers several sections or subjects, or two teachers share a subject: both are allowed.
- A school adds its second board later: existing classes keep the first board, and their records are
  unchanged.
- A small school has one section per class: it can leave the section unnamed, and only the class shows.
- Nursery classes have no separate subjects: a class may have none.
- A combination includes a subject later removed from the class: the removal warns and updates it.
- A new organization has not completed setup: the overview shows which steps remain.

## Requirements *(mandatory)*

### Functional Requirements

#### Academic years

- **FR-001**: Authorized administrators MUST be able to create an academic year with a name, start date,
  end date and optional terms.
- **FR-002**: Academic years, classes and subjects MUST be set up per school and shared by its campuses,
  while sections and teacher assignments belong to a campus. A campus that
  needs different year dates or classes MUST be set up as a separate school.
- **FR-003**: System MUST refuse overlapping years within a school, and terms that overlap or fall outside
  their year. A year MUST last no more than 18 months.
- **FR-004**: A school MUST have at most one current year. Making a year current MUST close the previous
  one after confirmation.
- **FR-005**: The setup of a closed year MUST be readable and unchangeable. Only organization
  administrators MUST be able to reopen one, giving a reason.
- **FR-006**: Every section, class subject, combination and teacher assignment MUST belong to one academic
  year.

#### Boards

- **FR-007**: Authorized administrators MUST be able to record one or more boards for a school. Every class
  MUST have exactly one of them. A school with one board MUST NOT be asked to choose it for each class.
- **FR-027**: A class's board MUST NOT change once the class has sections in a current or closed year. A
  board used by a class MUST NOT be removed from the school.
- **FR-008**: The product MUST NOT present suggested classes or subjects as board requirements. Board rules
  for grading, exams and promotion are outside this feature.

#### Classes and sections

- **FR-009**: Authorized administrators MUST be able to add, rename, order and deactivate classes. The
  product MUST offer an editable list of common Indian class names from Nursery to Class 12. Two classes of
  a school MAY share a name only if their boards differ, and the board MUST then be shown with the name.
- **FR-010**: Authorized administrators MUST be able to add one or several sections to a class at a campus,
  each with a name, optional capacity, optional medium of instruction and optional room.
- **FR-011**: Section names MUST be unique within a class, campus and year.

#### Subjects

- **FR-012**: Authorized administrators MUST be able to add, rename and deactivate subjects, each with a
  name and optional code.
- **FR-013**: Authorized administrators MUST be able to choose the subjects taught in each class for a year,
  mark each compulsory or optional, and copy them to other classes.
- **FR-014**: Authorized administrators MUST be able to define subject combinations for a class and year.

#### Teachers

- **FR-015**: Authorized administrators and principals MUST be able to assign a class teacher and subject
  teachers to a section, with a start date. A section MUST have at most one class teacher on any date.
- **FR-016**: Only active staff whose roles cover the campus MUST be assignable. An assignment MUST have no
  effect while that is not true.
- **FR-017**: A teacher assignment MUST NOT grant any permission. It only narrows, in later features, the
  students for whom a teacher may use permissions already held.
- **FR-018**: Teachers MUST be able to see their own assignments for the current year.
- **FR-019**: System MUST show sections without a class teacher and class subjects without a teacher.

#### Next year

- **FR-020**: Authorized administrators MUST be able to copy a year's setup to a new planned year, choosing
  what to include. The copy MUST complete fully or change nothing.

#### Shared rules

- **FR-021**: Items used by other records MUST NOT be deleted. They MUST be deactivated instead, and an
  inactive item MUST NOT be offered for new use.
- **FR-022**: Closed years MUST keep the names of classes, sections and subjects as they were when the year
  closed.
- **FR-023**: Every action MUST require a permission held at the school or campus concerned, under the rules
  of feature 001 (its FR-007 to FR-010 and FR-026 to FR-030).
- **FR-024**: The new permissions MUST be added to the standard roles of existing and new organizations as
  shown below. Existing custom roles MUST NOT change.
- **FR-025**: System MUST audit every change in this feature with the details required by feature 001
  (its FR-034), including making a year current, closing, reopening and copying it.
- **FR-026**: All text MUST be translatable, and screens MUST work on phones and desktops and meet WCAG 2.2
  level AA. Names entered by schools MUST accept any Indian script.

### Standard Role Permissions

| Action | Organization administrator | School administrator | Principal | Teacher | Other roles |
|---|---|---|---|---|---|
| View years, classes, sections and subjects | Yes | Yes | Yes | Yes | Yes |
| Change years, classes and subjects; copy a year | Yes | Yes | No | No | No |
| Change sections | Yes | Yes | No | No | No |
| Assign teachers | Yes | Yes | Yes | No | No |
| View all teacher assignments | Yes | Yes | Yes | Own only | No |
| Reopen a closed year | Yes | No | No | No | No |

A role given at one campus covers sections and assignments there, but not the setup its school shares.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001 to FR-004 | P1 | Feature 001 | 1.1-1.3, EC | Records filed under the wrong year |
| FR-005 | P1 | FR-004 | 1.4, 1.5 | Quiet changes to past records |
| FR-006 | P1 | FR-001 | 5.2 | Changes leaking between years |
| FR-007, FR-027 | P1 | FR-009 | 2.6-2.8, EC | Records attached to the wrong board |
| FR-008 | P2 | None | 2.1 | Schools relying on invented board rules |
| FR-009 to FR-011 | P1 | FR-001 | 2.1-2.4, EC | Access across campuses |
| FR-012 to FR-014 | P1 | FR-009 | 3.1-3.4, EC | None specific |
| FR-015, FR-016 | P1 | FR-010, FR-013 | 4.1, 4.2, 4.4, 4.5 | Former staff keeping access to students |
| FR-017 | P1 | FR-015 | 4.3, 4.4 | Gaining access through an assignment |
| FR-018, FR-019 | P2 | FR-015 | 4.3, 4.6 | Exposure of staff details |
| FR-020 | P2 | FR-006 | 5.1-5.4 | None specific |
| FR-021, FR-022 | P1 | FR-005 | 2.5, 3.5 | Loss or alteration of past records |
| FR-023, FR-024 | P1 | Feature 001 | 2.4, SC-003 test set | Excess access |
| FR-025 | P1 | Feature 001 | 1.5, SC-006 | Undetected misuse |
| FR-026 | P2 | Feature 001 | SC-007 | None specific |

### Key Entities *(include if feature involves data)*

- **Academic year**: belongs to a school; has a name, dates, status and terms.
- **Term**: a named period within a year.
- **Class**: belongs to a school and follows one of its boards; has a name, position and status.
- **Section**: belongs to a class, campus and year; has a name, capacity, medium, room and status.
- **Subject**: belongs to a school; has a name, code and status.
- **Class subject**: a subject taught in a class in one year, compulsory or optional.
- **Subject combination**: a named set of class subjects.
- **Teacher assignment**: links a staff member to a section, as class teacher or for one subject, with
  start and end dates.
- **Board**: a curriculum body that a school follows. Later features attach versioned rules to it.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Years, terms, classes, sections, subjects | Internal | Organize teaching | Life of the customer contract |
| Teacher assignments | Personal (staff) | Show who is responsible for a section or subject | As long as the academic records they explain |

This feature holds no student data. Retention periods are proposals. They are **unverified** and need legal
review before production use.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An administrator can set up a school with 15 classes, 45 sections and 12 subjects in under
  60 minutes, without help.
- **SC-002**: The same school's next year can be prepared in under 10 minutes.
- **SC-003**: 100% of attempts to view or change another organization's, school's or campus's setup without
  permission are denied.
- **SC-004**: 95% of setup screens show their content within 2 seconds for a school with 100 sections and
  200 teachers.
- **SC-005**: In 100% of tests, changes to one year leave every closed year unchanged.
- **SC-006**: 100% of changes in this feature appear in the audit history within 1 minute.
- **SC-007**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2
  level AA failures found in review.

## Assumptions

- Feature 001 provides organizations, schools, campuses, staff accounts, roles, audit and isolation.
- Schools choose their own year dates. No fixed start month is built in, because it varies by board and
  state.
- One staff account represents one teacher. Qualifications and employment details belong to a later HR
  feature.
- The suggested class names reflect common usage, not a board's published rules.
- A school follows one timetable of terms for all its classes in a year.
- The school size in SC-001 and SC-004 and all time targets are planning estimates, not measurements.
- Academic-year permissions, deferred by feature 001, are met by the closed-year rule and dated teacher
  assignments. Roles limited to particular years are not included.

### Out of Scope

| Item | Reason or destination |
|---|---|
| Enrolling, moving and promoting students; students' chosen subjects | Student records feature |
| Houses | Student records feature, because they only group students |
| Working days, holidays and the school calendar | Attendance feature, which first needs them |
| Grading, exam patterns, pass and promotion rules | Exams feature, as versioned board configuration |
| Timetables, lesson plans, syllabus tracking and homework | After the MVP |
| Departments | HR feature |
| Entering setup from a spreadsheet file | After the MVP, if schools need it |
| Ready-made official setups for each board | After board rules are researched and cited |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2026-12-30 | A school may follow several boards, and each class follows one (FR-007) | One board per school | Mixed schools exist, and this is hard to change once exams are built |
| 2026-12-30 | Years, classes and subjects are shared by a school's campuses (FR-002) | Separate years and classes for each campus, as section 4 of the brief shows | Set up once, and campuses can be compared |

## Open Questions

None that block planning. Retention periods need the legal review already recorded in feature 001.
