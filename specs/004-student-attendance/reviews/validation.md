# Validation: Student Attendance

**Date**: 2026-12-31 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop, 12-core computer. Invented students only.

**Result**: Every automated check passes. No teacher has tried the feature yet.

| Check | Result |
|---|---|
| `scripts/check.ps1` | Passed: 463 backend tests, 10 web tests, style, types, module boundaries, migrations, dependency and secret scans. The dependency exception of feature 001 remains |
| `npm --prefix e2e test` | 54 passed. 4 skipped by design: keyboard journeys do not run on the phone profile |
| Isolation tests | Cover every operation of all four features |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Mark, with a connection that breaks after the server saved | Yes | Yes |
| 2. School days | Yes | Yes, including second Saturdays, campuses and classes |
| 3. Today and calls | Yes | Yes |
| 4. Corrections | Yes, except the closed year | Yes, including midnight in India and closed years |
| 5. Leave | Recording it | Yes, including shortening, cancelling and old absences |
| 6. Month, percentages, low attendance, download | Yes | Yes, with percentages worked out by hand |

## Speed

Measured inside the server with 5,000 students, 125 sections and 1.1 million marks, without network and browser.
Run `python -m tests.load.attendance_timing` to repeat it.

| Measured | Usual | Slowest |
|---|---|---|
| Open a register | 0.06 s | 0.14 s |
| Month of a section | 0.06 s | 0.12 s |
| Today, 125 sections | 0.48 s | 0.65 s |
| Absences of a day | 0.86 s | 1.13 s |
| Low attendance, one class | 0.41 s | 0.46 s |
| Low attendance, whole campus and year | 1.45 s | 1.62 s |

125 registers were saved in 11 seconds by ten people at a time, 95% of them within 1.0 second. SC-004 asks for 100
in 10 minutes, within 2 seconds.

Right after loading a year of marks at once, one screen took 19 seconds, because PostgreSQL had not yet counted the
new rows. Marks normally arrive day by day. Loading old attendance is out of scope, and would need the refresh that
feature 003 uses.

## Upgrading existing customers

The development database, with 146 organizations from before this feature, was upgraded with `erp migrate`. Every
standard role has exactly the new permissions of the [permission contract](../contracts/permissions.md).

## Still needs people

- SC-001: marking 40 students in under 1 minute, by teachers on their own phones.
- A screen reader and a real phone.
- Checking the percentage against the official rules of each board.
- The release gates of features 001 and 003.
