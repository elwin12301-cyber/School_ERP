# Validation: Exams and Report Cards

**Date**: 2027-01-01 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop. Invented students and marks only.

**Result**: Every automated check passes. No teacher or principal has tried the feature yet.

| Check | Result |
|---|---|
| `scripts/check.ps1` | Passed: 656 backend tests, 10 web tests, style, types, module boundaries, migrations, dependency and secret scans. The dependency exception of feature 001 remains |
| `npm --prefix e2e test` | 70 passed. 6 skipped by design: keyboard journeys do not run on the phone profile |
| Isolation tests | Cover every operation of all six features |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Set up and copy | Yes | Yes, including impossible plans and changes after marks were entered |
| 2. Enter marks | Yes, including a lost connection, a mark above the maximum and absence | Yes, including two people at once and students who move |
| 3. Check and publish | Yes, including a sheet sent back | Yes, including ten people at once and a changed preview |
| 4. Report cards | Yes | Yes, including later changes of names and scales |
| 5. Correct | Yes | Yes, including refusals and cards of a term and year |
| 6. Areas and remarks | Yes, without the "required" setting | Yes, including required remarks |
| 7. Timetable | Yes, including two papers at the same time | Yes, including days off |
| 8. Result sheet | Yes, as the principal | Yes, also as a subject teacher, and the file |

The figures were compared in two ways: examples worked out by hand, and thousands of random plans calculated by a
second, separately written calculation (SC-003).

## Speed

Measured inside the server with 5,000 students and five years of results, without network and browser. The database held
two such schools: 1,750,000 marks and 240,000 report cards. Run `python -m tests.load.exam_timing` to repeat it.

| Measured | Usual | Slowest |
|---|---|---|
| The teacher's list of mark sheets | 0.19 s | 0.30 s |
| Open a mark sheet of 40 | 0.13 s | 0.14 s |
| Save 40 marks | 0.18 s | Not recorded |
| Progress of an exam, 125 sections | 0.99 s | 1.13 s |
| Check an exam of a section | 0.23 s | 0.28 s |
| Check a whole year of a section | 0.36 s | 0.46 s |
| Publish an exam | 0.51 s | 0.56 s |
| Publish a year | 0.90 s | 0.98 s |
| 40 report cards | 0.04 s | 0.05 s |
| Result sheet | 0.05 s | 0.07 s |
| All report cards of one student | 0.05 s | 0.07 s |

- SC-004 is met for preparing the cards: 1,000 were published and read in 13 seconds. Paper and printers were not measured.
- SC-007 is met on the server.

**Storage**: about 183 MB for the report cards of one school over five years (six subjects, five exams a year), and
211 MB for its marks. The estimate in [research](../research.md) for the cards was 500 MB.

## Upgrading existing customers

The development database was upgraded with `erp migrate`. The upgrade test compares every standard role with the
[permission contract](../contracts/permissions.md).

## Still needs people

- SC-001 and SC-002: a teacher who enters 40 marks, and an administrator who sets up 12 classes, with invented data.
- The report cards and marking rules of two or three schools, to see whether the plan and the card fit them.
- Someone who knows the rules of the board and state, to check what a school must print.
- The release gates of features 001 and 003.
