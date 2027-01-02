# Research and Decisions: Communication

**Date**: 2027-01-02

## R1. One module

- **Decision**: One module `communication`, which nothing else uses.
- **Alternatives**: Put sending into each module: rules for consent, privacy and records would be repeated.

## R2. How an event reaches it

- **Decision**: A small `core/events.py`. Attendance, exams, leave and admissions say "this happened", with identifiers
  only, as a background job in the same transaction. `communication` handles it. Fees falling due have no event, so a
  nightly job looks for them.
- **Rationale**: Earlier modules do not come to depend on the new one, and nothing is lost if a change is rolled back.
- **Alternatives**: Earlier modules call `communication` (wrong direction); a job that scans every table (late, costly).

## R3. One kind of record for all notices

- **Decision**: Circulars, alerts and automatic notices share the tables of notices, recipients and deliveries. An
  automatic notice has a key made from the event and the person, which the database keeps unique.
- **Rationale**: One path for privacy, preferences and records (FR-008).

## R4. Never twice

- **Decision**: One background job for each delivery. The delivery is marked `sending` and saved before the provider is
  asked. A delivery found in `sending` again is marked `unknown` and is not repeated. Refusals that can pass are tried
  three times.
- **Trade-off**: After a crash in that instant a message may not have gone. It shows as `unknown`, and the office can
  see it. Sending twice is not possible.

## R5. Alerts first

- **Decision**: Jobs are taken in the order of their time. Alert jobs are given the earliest possible time, so they go
  before everything waiting. The worker can be run more than once if measurement shows the need.

## R6. What an email holds

- **Decision**: A circular or alert is sent with its title and text. A file is not attached: it is opened in the portal.
  Automatic notices and conversation messages say only that there is news, and from which school (FR-009).
- **Rationale**: Contact addresses on guardian records are not proven, and mail is read on lock screens.
- **Address**: The verified address of the person's account; without one, the address on the guardian record.

## R7. Who can be reached

- **Decision**: A guardian is a recipient whether or not they have portal access. The portal shows a notice only with
  active access to a child in its audience. The count before sending shows: portal, email, and nobody can be reached.
  The last are listed with phone numbers.

## R8. Email uses the platform's mail server

- **Decision**: A school turns email on; it needs no account of its own in this release. SMS and WhatsApp go through
  adapters that need the school's account, and only the invented provider exists, in development and tests.
- **Rationale**: A mail account for each school adds secrets and support with no present need. Story 5 of the
  specification is changed to say so.

## R9. Files

- **Decision**: Storage, scanning and picture redrawing of feature 003. One PDF or picture up to 10 MB for a notice.

## R10. Conversations

- **Decision**: One conversation for a child, a guardian and a teacher. Messages are add-only. A teacher reads it only
  while they teach the child; a new teacher starts a new one. Leaders see who talks with whom, and read only after
  giving a reason, which is recorded. At most one email an hour for a conversation.

## R11. Retention

- **Decision**: Nothing is deleted automatically in this release. The periods in the specification need advice.

## R12. Speed

- **Estimate**: 2,000 emails in 10 minutes are 3 to 4 a second, which one worker should manage with a local mail server.
  To be measured, with a slow provider as well.
