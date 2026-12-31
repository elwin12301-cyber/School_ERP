# Research: Student Attendance

**Date**: 2026-12-31 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from features 001 to 003 stand and are not repeated. No new package is needed.

## R1. A register and its marks (FR-002 to FR-005)

- **Decision**: One `register` for each section and date, created when it is first saved, with one `mark` for
  each student. An unmarked section has no register at all.
- **Rationale**: "Not marked" can never be confused with "everyone present".
- **Alternatives considered**: Storing only the exceptions (a student added later would look present).

## R2. Which marks count (FR-004, FR-020, Edge Cases)

- **Decision**: Percentages are worked out when shown. A mark counts if its date is a school day for the section
  now, and the student has a place there on that date now. Nothing is stored that depends on places or
  holidays.
- **Rationale**: Moving a student, changing a joining date or adding a holiday corrects every percentage at once,
  without changing or deleting a mark.
- **Evidence**: Tested on 2026-12-31 with 1.1 million invented marks (5,000 students, 220 days), with row
  security on. A section's month took about 4 ms. The low attendance list of the whole campus and year took
  1.6 seconds.
- **Consequence**: The campus-wide list is near the limit of 2 seconds. The screen starts with one class, and the
  timing is measured again during the build.
- **Alternatives considered**: Stored totals (faster, but could silently become wrong).

## R3. School days (FR-007 to FR-009)

- **Decision**: Weekly days off for each year, and dated entries that are a holiday or an extra working day, for
  the school, a campus or some classes. An extra working day wins over everything else.
- **Rationale**: Covers "second Saturday", a holiday at one campus, and a working Saturday, with one simple rule.
- **Consequence**: Until weekly days off are set, every day of the year is a school day. The setup screen asks
  for them first.
- **Consequence**: A change that makes marked registers stop or start counting is refused with their number, and
  must be confirmed with that number. This is the same pattern as making a year current in feature 003.

## R4. Who may mark, and until when (FR-001, FR-010, FR-011)

- **Decision**: The class teacher of today may mark. The time limit counts calendar days from the school day, in
  the organization's time zone. After it, `attendance.correct` and a reason are needed. The server gives each
  register what the person may do now.
- **Rationale**: One rule on the server, and the screen only shows it.
- **Alternatives considered**: Counting school days (harder to explain when a limit ends).

## R5. Lost connections and double saving (SC-007)

- **Decision**: The marks stay on the screen until the server confirms them. A save carries the version it started
  from. If someone sends exactly what is already saved, the answer is success and nothing changes. Marks are never kept in the
  browser's storage.
- **Rationale**: When a connection breaks, nobody knows whether the save arrived. Sending again is then always
  safe. Phones may be shared, so children's data must not stay on them.
- **Limit**: Closing the page before a successful save loses the marks. The page warns first.
- **Alternatives considered**: Working fully offline (needs data on the phone and rules for conflicts).

## R6. History of marks (FR-012, FR-026)

- **Decision**: Each changed mark adds a row with the earlier value, new value, person, time and reason. The audit
  history also gets one event for each save, with counts and the changed marks.
- **Rationale**: People who correct registers must see the history on the register itself, without access to the
  whole audit history.

## R7. Leave (FR-014, FR-015)

- **Decision**: Leave belongs to the student, not to a register. It proposes the status "on leave" for coming days.
  For days already marked absent, it changes the mark. Shortening or cancelling it changes such marks back to
  absent. If any of those days is past the time limit, `attendance.correct` and a reason are needed.
- **Rationale**: Without this, a teacher could change old absences by recording leave.
- **Alternatives considered**: Working out leave when shown (the register would change without a trace).

## R8. Places and years (FR-013, feature 002 and 003)

- **Decision**: `students` gets a `public.py` with who had a place in a section on given dates, what the person may
  see of them, and their contacts. Attendance registers with academic setup, as students do, so that a section
  with registers is not deleted and the dates of a year cannot exclude marked days. Saving takes the same lock as
  closing a year.
- **Rationale**: The rules on who sees which child stay in one place.
- **Consequence**: The import check changes from "nothing uses students" to "only attendance uses its public part".

## R9. Percentages (FR-020, SC-005)

- **Decision**: Days attended are counted in halves as whole numbers, and compared with the limit exactly. The
  percentage is shown with one decimal, rounded down.
- **Rationale**: 74.96% must not appear as 75.0% beside a limit of 75%.
