# Feature Specification: Transport

**Feature Branch**: `feature/transport`

**Created**: 2027-01-02

**Status**: Approved by the project owner on 2027-01-02

**Input**: User description: "start the next feature specification". Section 5K of the project brief (roadmap phase 3):
vehicles, routes, drivers, student allocation, GPS, pickup and drop tracking, transport fees, route notices,
maintenance and safety alerts. It follows features 001 to 010.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep vehicles and crew in order (Priority: P1)

The transport office records each vehicle, its papers, and who drives and attends it.

**Why this priority**: Routes need vehicles and crew, and an expired paper puts children and the school at risk.

**Independent Test**: Add a vehicle with an insurance end date next week and a driver, and confirm the warning.

**Acceptance Scenarios**:

1. **Given** transport is turned on for a school, **When** a vehicle is added with number, seats and campus, **Then** it
   can be chosen for a route.
2. **Given** a vehicle or driver paper with an end date, **When** the date is near or past, **Then** it is listed as due,
   and the people responsible are told.
3. **Given** a driver or attendant, **When** they are added, **Then** they are chosen from the staff records, or entered
   as hired from a contractor, with licence details for drivers.
4. **Given** a vehicle with an expired paper, **When** it is put on a route, **Then** the office is warned and must give
   a reason, which is recorded.

---

### User Story 2 - Put students on routes (Priority: P1)

The office draws up routes with stops and times and gives each student a stop to board and to leave.

**Why this priority**: It is what families and crew rely on every day.

**Independent Test**: Make a route with two stops, allocate a student, and confirm that only that child's guardians see it.

**Acceptance Scenarios**:

1. **Given** a route with stops in order and times for morning and afternoon, **When** a student is allocated from a
   date, **Then** the student is listed on that route from that date.
2. **Given** a vehicle with a number of seats, **When** one more student than seats is allocated, **Then** it is refused.
3. **Given** an allocated child, **When** a guardian opens the portal, **Then** they see the route, stop, times, vehicle
   number and the names of the crew.
4. **Given** a student who leaves the school or stops using transport, **When** an end date is set, **Then** they drop
   off the lists and the history stays.

---

### User Story 3 - Charge for transport (Priority: P1)

A student who uses transport is charged the right amount with their other fees.

**Why this priority**: Schools recover the cost through fees, and mistakes cause disputes.

**Independent Test**: Allocate a student and confirm that the charge appears in their fee account, and stops when the
allocation ends.

**Acceptance Scenarios**:

1. **Given** transport amounts set for the year, **When** a student is allocated, **Then** the charge for the remaining
   periods appears in their fee account.
2. **Given** an allocation that ends, **When** later periods have not been paid, **Then** they are no longer asked for,
   and what was paid is never changed without the approvals of the fees feature.

3. **Given** stops with different amounts, **When** a student's stop changes, **Then** the new amount applies to periods
   that are not yet paid.
4. **Given** a student who boards and leaves at stops with different amounts, or uses one direction only, **When** they
   are allocated, **Then** the charge is the higher of their stops' amounts, and for one direction the share the school
   has set.

---

### User Story 4 - Record who got on and off (Priority: P2)

Each trip has a list of its students, marked as boarded, not boarded or handed over.

**Why this priority**: It shows where a child was last seen.

**Independent Test**: Mark a morning trip and confirm that a guardian sees their own child's marks only.

**Acceptance Scenarios**:

1. **Given** a trip of the day, **When** its students are marked, **Then** each mark has the time and who made it.
2. **Given** a child marked as not boarded who is not known to be absent, **When** the trip is closed, **Then** the
   guardians and the office are told.
3. **Given** a closed trip, **When** a mark is corrected, **Then** the old mark stays in the history with a reason.

4. **Given** the attendant of a route, **When** they open today's trip on a phone, **Then** they can mark each student
   during the trip. The office can mark or correct a trip as well.
5. **Given** no network, **When** a mark cannot be saved, **Then** the screen says so plainly and keeps the choice to try
   again, and saving twice records it once.

---

### User Story 5 - Tell families and react to trouble (Priority: P2)

The office tells the families of one route about a delay or a change, and records breakdowns and safety events.

**Why this priority**: Parents waiting at a stop need to know quickly.

**Independent Test**: Send a delay notice for one route and confirm that only its families receive it.

**Acceptance Scenarios**:

1. **Given** a route, **When** a notice or alert is sent to it, **Then** the guardians of the students allocated on that
   day receive it through the ways of feature 010, and no one else.
2. **Given** a breakdown or safety event, **When** it is recorded, **Then** it has the time, vehicle, route, what was
   done and who was told, and cannot be deleted.

---

### User Story 6 - Look after the vehicles (Priority: P3)

Servicing and repairs are recorded with their cost and the next due date.

**Why this priority**: It prevents breakdowns but does not stop daily running.

**Independent Test**: Record a service with a next date and confirm that it is listed when due.

**Acceptance Scenarios**:

1. **Given** a vehicle, **When** a service or repair is recorded, **Then** it shows in the vehicle's history with cost.
2. **Given** a vehicle marked as off the road, **When** its route is opened, **Then** the office is warned that another
   vehicle is needed.

---

### User Story 7 - See where the vehicle is (Priority: P3)

The transport office sees the last known place of each vehicle. Families do not see it in this release.

**Why this priority**: Helpful, but it needs devices that the school may not have.

**Independent Test**: Send positions with the invented provider and confirm that staff see the latest one.

**Acceptance Scenarios**:

1. **Given** a vehicle with a connected device, **When** a member of staff with the right opens it, **Then** they see the
   last position and its time.
2. **Given** a position older than a few minutes, **When** it is shown, **Then** it is marked as old and never as the
   present position.
3. **Given** a guardian, **When** they use the portal, **Then** no vehicle position is available to them.

### Edge Cases

- A child goes one way by bus and the other with a parent.
- A child changes stop in the middle of a month or of a fee period.
- Two students of one family use different routes.
- A vehicle or driver is replaced for one day.
- The attendant has no network on the road; marks must not be lost or doubled.
- A guardian's portal access is withdrawn during the year.
- A school has more than one campus, and a route serves only one.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A school MUST turn transport on before anything else of this feature is available.
- **FR-002**: The system MUST record vehicles with registration number, seats, campus and whether owned or hired.
- **FR-003**: The system MUST record vehicle and crew papers with end dates and files, and list those due within a
  period the school sets.
- **FR-004**: The system MUST record drivers and attendants, from staff records or a contractor, and which vehicle and
  route they serve on which dates.
- **FR-005**: The system MUST keep routes with ordered stops and planned times, separately for morning and afternoon.
- **FR-006**: The system MUST allocate a student to a stop for one or both directions with a start and an end date, and
  MUST NOT exceed the seats of the vehicle.
- **FR-007**: A guardian MUST see transport details of their own children only, and MUST NOT see other students, home
  places of others or crew documents.
- **FR-008**: The school MUST set an amount for each stop for each year, and charges MUST go through the fees of feature 005,
  with its rules for changes, waivers and refunds.
- **FR-009**: Boarding records MUST NOT be deleted; a correction keeps the earlier value and a reason.
- **FR-010**: A child not boarding MUST NOT change the school attendance record of feature 004.
- **FR-011**: Notices and alerts to a route MUST use feature 010, with its consent, language and delivery records.
- **FR-012**: The system MUST record safety events and maintenance.
- **FR-013**: Vehicle positions MUST be visible only to staff with the right. Any tracking device or service MUST be reached through a replaceable provider, and the school's data MUST
  stay usable if the provider changes.
- **FR-014**: Access MUST follow the roles of feature 001, by organization, school and campus, and changes to vehicles,
  crew, routes, allocations and records MUST be in the activity history.
- **FR-015**: A person of the crew MUST see only the trips and students of their own route, on the days they serve.

### Key Entities *(include if feature involves data)*

- **Vehicle and paper**: a vehicle, its papers and their end dates.
- **Crew member**: a driver or attendant, with papers and duties.
- **Route and stop**: the path, its stops in order and their times.
- **Allocation**: one student, a stop, directions and dates.
- **Trip and boarding record**: one run of a route on a day and what happened to each student.
- **Event and maintenance record**: trouble on the road, and work on a vehicle.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Vehicles, routes, maintenance | Internal | Run the service | 8 years for costs |
| Stop of a child, boarding records | Confidential | Safety of a child | 1 year |
| Crew licences and checks | Restricted | Show the crew is fit | While serving, then 3 years |
| Vehicle location | Confidential | Safety | 30 days |

Retention periods are proposals and are **unverified**.

## Legal and Regulatory Notes

Checked on 2027-01-02 through search summaries of news, vendor and test-agency pages. The official orders were not
read. This is not legal advice, no compliance is claimed, and every line is **unverified**. States add their own rules.

| Subject | What was found | Effect |
|---|---|---|
| CBSE school buses | A 2017 circular is reported to require GPS, CCTV, a speed governor at 40 km/h and a woman attendant ([Business Standard](https://business-standard.com/article/pti-stories/school-buses-must-have-cctvs-gps-speed-governors-cbse-117022400895_1.html), [Scroll](https://scroll.in/latest/830245/scroll_in)) | The school records these as checks on each vehicle. The system does not decide whether a vehicle may run |
| Tracking devices | The AIS-140 standard covers location devices and emergency buttons ([ARAI](https://hmr.araiindia.com/Control/AIS/14201910518PMAIS-140.pdf)) | A provider must be chosen against the rules of the school's state |
| Permit, fitness, insurance, pollution certificate | Not researched | Paper kinds and their dates are entered by the school |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The office can allocate a student who has a fee account in under 1 minute.
- **SC-002**: An attendant can mark a trip of 40 students in under 2 minutes on a phone.
- **SC-003**: In 100% of tests, no family sees another child's transport details.
- **SC-004**: In 100% of tests, no vehicle is given more students than it has seats.
- **SC-005**: A delay notice to one route of 50 families leaves within 2 minutes when the provider accepts it.

## Decisions

Made by the project owner on 2027-01-02.

1. Vehicle location is prepared and tested with an invented provider. Only staff see it.
2. The transport amount is set for each stop.
3. The attendant marks boarding on a phone during the trip; the office can also mark and correct.

## Assumptions

- A school may own its vehicles or hire them; the contractor's contract and payments are handled outside this system.
- Route planning means entering stops in order. The system does not work out the best path.
- Fuel, spare parts and vendors belong to the inventory feature.
- No SMS, WhatsApp or tracking provider is connected yet; each is tested with an invented one.
- Only invented data is used to build and test.
- Library and inventory are later features.
