# Research: Academic Setup

**Date**: 2026-12-30 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from feature 001 stand and are not repeated.

## R1. Keeping past names (FR-022)

- **Decision**: Store each class's, subject's and board's name with the year it is used in. Renaming updates
  planned and current years only.
- **Rationale**: Old years read their own rows, so they cannot change by accident. Nothing has to run
  correctly at the moment a year closes.
- **Alternatives considered**: Copy names when closing (fails quietly if a step is missed). Keep a dated
  history of every name (more tables, and every screen must look up the right date). Rebuild from the audit
  history (it is for accountability, not for running the product).

## R2. Status of a year (FR-004, FR-005)

- **Decision**: Four values: `planned`, `current`, `closed` and `reopened`. A reopened year can be corrected
  but is not current. It can be closed again or made current.
- **Rationale**: Corrections to an old year must not disturb the current one. It also gives a way back when
  someone makes the wrong year current.
- **Alternatives considered**: A separate "unlocked" flag (allows meaningless combinations). Deciding the
  current year from today's date (schools prepare and finish on their own schedule).

## R3. Preventing overlapping dates (FR-003, FR-015)

- **Decision**: Check in code for a clear message, and also use PostgreSQL exclusion constraints on date
  ranges for years, terms and class teachers. A partial unique index allows one current year per school.
- **Rationale**: Two requests at the same moment can both pass a check in code. The database cannot be
  passed.
- **Evidence**: Tested on 2026-12-30 on the project's PostgreSQL 18 database. The application's owner
  account could add `btree_gist` 1.8 without superuser rights, and an overlapping row was refused. The test
  was rolled back. Managed database services must be checked for this extension when one is chosen.
- **Alternatives considered**: Locks in code only (one forgotten lock breaks the rule).

## R4. Two people editing one item (Edge Cases)

- **Decision**: Every editable item has a `version` number. A save sends the version it started from. If it
  is old, the answer is 409 `changed`, and the screen shows the newer values and keeps what was typed.
- **Rationale**: Nobody's work disappears without notice.
- **Alternatives considered**: Last save wins (loses work). Locking an item while a screen is open (locks
  stay behind when people leave).

## R5. When a teacher assignment has effect (FR-016)

- **Decision**: Work it out each time from the assignment's dates, the account status and current roles.
  Store nothing when an account or role changes.
- **Rationale**: It applies at once, needs no message between modules, and cannot fall out of step. If the
  account is reactivated, the assignment works again.
- **Alternatives considered**: End assignments when an account is deactivated (`identity` would depend on
  `academics`, and a mistaken deactivation would destroy the setup).

## R6. New permissions for existing customers (FR-024)

- **Decision**: One migration adds the permissions to the standard roles of every customer. In the same
  transaction it lifts the forced row security on the two role tables for the table owner, writes, and
  restores it.
- **Rationale**: Forced row security applies to the owner as well, so a plain update would silently change
  no customer. The tables stay locked until the transaction ends, so no other connection can use the gap.
  A failure undoes everything.
- **Evidence**: Tested on 2026-12-30 in a transaction that was rolled back. The owner account saw no roles
  while row security was forced, saw every customer's roles once it was lifted, and the protection was restored.
- **Alternatives considered**: Look roles up from code instead of the database (changes how feature 001
  works). An account that bypasses row security (a permanent risk for a rare need).
- **Side effect**: Nobody can grant a permission they do not hold (feature 001, FR-030). A person with a
  custom administrator role therefore cannot assign the enlarged standard roles until an organization
  administrator updates the custom role. FR-024 forbids changing custom roles automatically.

## R7. Which permissions require MFA

- **Decision**: `academic.manage`, `section.manage` and `academic.reopen` are administrative and require MFA.
  `teaching.assign` is not.
- **Rationale**: Only administrators hold the first three, and they already use MFA. Feature 001 requires MFA
  for administrators and only offers it to others, including principals.
- **Review again**: In the student records feature, when an assignment starts to decide which children's
  records a teacher sees.

## R8. Checking before a wide change (Stories 3 and 5)

- **Decision**: Operations that affect several items accept `preview: true`. They do the same work, return
  the result and save nothing.
- **Rationale**: The preview and the real change use the same code, so they cannot disagree.
- **Alternatives considered**: Separate preview operations (two versions of the same rules).

## R9. Contract files

- **Decision**: Each feature has its own complete OpenAPI file. The contract test joins them and fails on
  duplicates. The web application generates one type file for each.
- **Rationale**: Earlier contracts stay unchanged, and each feature can be reviewed alone.
- **Alternatives considered**: One growing file (hard to see what a feature adds). References between files
  (needs another tool).

## R10. Suggested boards and classes (FR-008, FR-009)

- **Decision**: Offer the board names listed in section 3 of the project brief, and the class names Nursery,
  LKG, UKG and Class 1 to Class 12. The screen says that they are common names, not official lists. Schools
  can type their own.
- **Status**: **Unverified.** No official board document was checked. Subjects are not suggested, because
  they differ by board, state and year.

## R11. Copying a year (FR-020)

- **Decision**: Copy inside the request, in one transaction. Copied teacher assignments start on the first
  day of the new year.
- **Rationale**: A large school has a few thousand small rows. A background job would add waiting and a
  half-finished state.
- **Review again**: If a copy of 100 sections takes longer than 2 seconds.
