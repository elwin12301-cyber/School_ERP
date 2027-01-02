# Research and Decisions: Transport

**Date**: 2027-01-02

## R1. One module

- **Decision**: One module `transport`. Communication may use it; it does not use communication.
- **Alternatives**: Put routes into students, or vehicles into staff records: unrelated rules in one place.

## R2. Charges go through fees

- **Decision**: The school names one optional fee head for transport. Fees marks it "managed by transport", so plan
  charging and the mismatch list ignore it. Transport charges each instalment through a public function of fees, once for
  a student, head and instalment.
- **Which instalments**: Those due on or after the first day of the allocation, as for a student who joins late.
- **Alternatives**: Amounts in the class fee plan (the plan has no stops); charges typed by the accounts office (slow,
  error-prone).

## R3. Removing a charge needs a second person

- **Finding**: Feature 005 (FR-015) lets a charge be reversed only when a second person agrees.
- **Decision**: When an allocation ends or its stop changes, the system asks for reversal of the unpaid later charges
  in the name of the person who made the change. They stay due until approved. Paid charges are left alone; the accounts
  office decides on a refund with the fees screens.
- **A new stop**: After the approval, the new amount is charged from the list of charges that do not match, by one
  button. Until then that list shows the student.
- **Alternatives**: Remove unpaid transport charges without approval: breaks a rule that protects against theft.

## R4. Seats

- **Decision**: The route row is locked while allocating. The count of students overlapping in dates is checked for each
  direction against the seats of the route's vehicle. A smaller vehicle cannot be put on a route that needs more seats.
- A vehicle changed for one day (on the trip) warns and asks for a reason instead of refusing, so that a breakdown does
  not stop the day.

## R5. Trips and marks

- **Decision**: A trip is a route, a day and a direction, made when first opened. Marks are only added; the newest for a
  student counts. Saving the same mark again adds nothing.
- **Did not board**: When the trip is closed, each student without a boarding mark, and not absent or on leave that
  day, is reported. Communication tells the guardians at once, if the school has communication and this notice turned
  on; otherwise the office sees the list.
- **Alternatives**: Telling at the moment of marking: a child who runs up a minute later causes alarm.

## R6. Crew

- **Decision**: A crew member is chosen from staff records or typed in (hired). To mark trips they need a sign-in
  account with `trip.mark`, and see only the routes they are on that day.
- **Alternatives**: A shared device with no sign-in: no one to hold responsible for a mark.

## R7. Route notices

- **Decision**: Communication gets the audience "routes". A notice to routes goes directly, like one to sections; an
  alert needs the alert permission.

## R8. Vehicle places

- **Decision**: `adapters/tracking` with `position(account, device)`. A position is asked for when staff open the
  screen; only the last one for each vehicle is kept. Older than 5 minutes is shown as old.
- **Rationale**: No history of movements is collected before a school and a lawyer have decided it should be.
- **Alternatives**: Collect positions all the time: more data, more cost, no user need in this release.

## R9. Papers falling due

- **Decision**: A nightly job emails those with `transport.manage` once when a paper enters the warning period and once
  when it ends. The list on screen is always current.

## R10. Retention

- **Decision**: Nothing is deleted automatically in this release. The periods in the specification need advice.
