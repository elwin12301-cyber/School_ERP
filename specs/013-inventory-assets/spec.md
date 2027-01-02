# Feature Specification: Inventory and assets

**Feature Branch**: `feature/inventory`

**Created**: 2027-01-02

**Status**: Approved by the project owner on 2027-01-02

**Input**: Section 5M of the project brief (roadmap phase 3): school assets, stationery, laboratory equipment, sports
equipment, procurement, vendors, stock management, maintenance and asset allocation. It follows features 001 to 012.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep stock and issue it (Priority: P1)

The storekeeper records what is in each store and what is given out, to whom and why.

**Why this priority**: Knowing what the school has is the base of everything else.

**Independent Test**: Add an item with an opening quantity, issue some to a teacher, and see the balance fall.

**Acceptance Scenarios**:

1. **Given** the feature is turned on for a school, **When** a store and its items are added, with unit and reorder
   level, **Then** each item shows its balance per store.
2. **Given** an item in a store, **When** it is issued to a staff member or a department, **Then** the balance falls and
   the issue names who received it.
3. **Given** a balance of five, **When** six are issued, **Then** it is refused.
4. **Given** unused items, **When** they come back, **Then** the balance rises and the return points to the issue.
5. **Given** a list of opening stock in a file, **When** it is imported, **Then** faults are shown by row and nothing is
   saved until confirmed.

---

### User Story 2 - Ask for, approve and receive purchases (Priority: P1)

Staff ask for what they need, someone approves it, and what arrives is checked in.

**Why this priority**: This is how money leaves the school, and where control matters most.

**Independent Test**: Raise a request, approve it as another person, order it, receive part of it, and see the stock rise.

**Acceptance Scenarios**:

1. **Given** a need, **When** a purchase request with items, quantities and reason is raised, **Then** it waits for
   approval.
2. **Given** a request, **When** the person who raised it tries to approve it, **Then** it is refused.
   A request above the school's limit needs the principal and then the school administrator.
3. **Given** an approved request, **When** an order is placed with a supplier at agreed prices, **Then** the order can be
   printed.
4. **Given** an order, **When** part of it arrives, **Then** only the quantity received is added to stock and the rest
   stays outstanding.
5. **Given** goods received with the supplier's invoice, **When** it is paid outside the system, **Then** it is marked paid
   with date and reference.
6. **Given** an item at or below its reorder level, **When** the storekeeper looks, **Then** it is listed to buy.

---

### User Story 3 - Register assets and say who holds them (Priority: P2)

Furniture, computers and laboratory and sports equipment are tagged and placed in someone's care.

**Why this priority**: Assets are the costly items, but daily stock work runs without them.

**Independent Test**: Register a projector, give it to a room and a person, move it, and see its history.

**Acceptance Scenarios**:

1. **Given** a new asset, **When** it is registered with its category, cost, purchase date and warranty, **Then** it gets a
   number not used twice and a label with a scannable code.
2. **Given** an asset, **When** it is given to a person or place, or moved to another campus, **Then** the change is kept
   with its date and who made it.
3. **Given** a staff member who leaves, **When** their leaving is processed, **Then** the assets still in their care are
   listed.

---

### User Story 4 - Maintain and dispose (Priority: P3)

Repairs and services are recorded, and an asset leaves the register only with approval.

**Why this priority**: Protects value over years.

**Independent Test**: Report a fault, record the repair and its cost, then dispose of the asset with a second approval.

**Acceptance Scenarios**:

1. **Given** an asset with a fault or a service due, **When** it is recorded, **Then** it shows as needing work until the
   work is recorded with date and cost.
2. **Given** an asset to be scrapped, sold or written off, **When** disposal is asked with a reason, **Then** it happens
   only after a second person approves, and the history stays.

---

### User Story 5 - Verify and report (Priority: P3)

Once or twice a year someone checks the shelves and rooms against the records.

**Why this priority**: Finds losses; the daily work runs without it.

**Independent Test**: Count a store with one item short and scan all assets but one, and see both listed.

**Acceptance Scenarios**:

1. **Given** a stock verification, **When** counted quantities are entered, **Then** differences are listed and the
   balance changes only after approval.
2. **Given** an asset verification, **When** tags are scanned, **Then** those not seen are listed.
3. **Given** a period, **When** a report is opened, **Then** it shows balances and their value, purchases by supplier,
   issues by department and assets by category.

### Edge Cases

- Two people issue the last items at the same moment.
- More arrives than was ordered, or goods arrive damaged and go back.
- An order is cancelled after part of it arrived.
- The person who would approve is the only person who can order.
- An asset is scanned at a campus where the records do not have it.
- A store is closed while it still holds stock.
- A library book or a transport vehicle is already recorded by its own feature.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A school MUST turn inventory on before anything else of this feature is available.
- **FR-002**: The system MUST keep stores per campus, and items with category, unit and reorder level.
- **FR-003**: Every change of a balance MUST be an entry that names its kind, quantity, person and time. Entries MUST NOT
  be edited or deleted; a mistake is put right by a further entry with a reason.
- **FR-004**: A balance MUST NOT go below zero, also when two people act at once.
- **FR-005**: Issues and returns MUST name a staff member or a department.
- **FR-006**: The system MUST keep suppliers with their contacts. Bank details are not kept.
- **FR-007**: A purchase request MUST be approved by someone other than the person who raised it, before an order.
- **FR-008**: Receipts MUST be checked against the order and may be partial; only what is received enters stock.
- **FR-009**: The system MUST list items at or below their reorder level.
- **FR-010**: The system MUST keep each asset with a unique number, cost, dates, condition, place and custodian, and
  the history of all of them.
- **FR-011**: The system MUST print asset labels with a scannable code and accept a scanned or typed code.
- **FR-012**: Disposal of an asset and correction of a balance after verification MUST need a second person.
- **FR-013**: The system MUST record faults, services, repairs and their cost.
- **FR-014**: The system MUST run stock and asset verifications and list differences.
- **FR-015**: The system MUST give reports of stock value, purchases, issues and assets, and export them to a file.
- **FR-016**: Access MUST follow the roles of feature 001, by organization, school and campus, and every change MUST be
  in the activity history.
- **FR-017**: A member of staff MUST be able to see what is issued to them and the assets in their care.
- **FR-018**: The school MUST set an amount limit for purchases. Up to it the principal approves; above it the principal
  and then the school administrator approve. A changed request is approved again.
- **FR-019**: The system MUST record a supplier's invoice against what was received and mark it paid with date, method and
  reference. It does not move money.
- **FR-020**: An asset's value is its purchase cost. The system does not work out depreciation.

### Key Entities *(include if feature involves data)*

- **Store and item**: where things are kept, and each kind of thing.
- **Stock entry**: one change of a balance and why.
- **Supplier**: who the school buys from.
- **Purchase request, order and receipt**: the need, what was ordered, and what arrived.
- **Asset**: one tagged thing, its custodian and place over time.
- **Maintenance record and disposal**: work done, and how an asset left.
- **Supplier invoice**: what is owed for a receipt, and when it was marked paid.
- **Verification**: a counting or scanning round and its differences.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Items, stock and assets | Internal | Run the stores | While the school keeps them |
| Prices, orders and suppliers' contacts | Confidential | Buying and accounts | 8 years |
| Who received items or holds assets | Confidential | Accountability | As the record it belongs to |

Retention periods are proposals and are **unverified**.

## Legal and Regulatory Notes

No legal research was done for this draft. Tax on purchases, audit rules for trusts and aided schools, and rules on
disposing of electronic waste may apply. All are **unverified**, and the system does not check them.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A storekeeper can issue five different items to a teacher in under one minute.
- **SC-002**: In 100% of tests, no balance goes below zero and each balance equals the sum of its entries.
- **SC-003**: In 100% of tests, nobody approves their own request or disposal.
- **SC-004**: A search over 10,000 assets shows results within 2 seconds.
- **SC-005**: The person holding any asset can be found in under 30 seconds.

## Decisions

Made by the project owner on 2027-01-02.

1. Two levels of purchase approval, by an amount the school sets.
2. Supplier invoices and payments are recorded only; no money moves through the system.
3. No depreciation; assets keep their purchase cost.

## Assumptions

- Items and assets are typed or imported; nothing is fetched from an outside service.
- Any scanner that types into a box works; no special device is connected.
- Library books stay in feature 012 and vehicles in feature 011.
- Tendering, quotation comparison and supplier log-ins are not part of this feature.
- Only invented data is used to build and test.
