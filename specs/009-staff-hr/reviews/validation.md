# Validation: Staff and Human Resources

**Date**: 2027-01-02 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop. Invented people only.

**Result**: every automatic check passes. No school staff member or accountant has tried the feature.

| Check | Result |
|---|---|
| `scripts/check.ps1` | All checks passed: 914 server tests, 10 web tests, style, types, module boundaries, database match, packages and secrets |
| `npm --prefix e2e test` | 84 passed, 3 failed, 7 skipped (keyboard tests, which run only at desktop size). The 3 failures were selectors in the tests that matched two things. After the repair, both files passed: 8 of 8 |
| Isolation tests | Cover every operation, for other customers, schools and campuses |
| `python -m tests.load.hr_timing` | 500 staff: a month of salaries prepared in 4 s; every screen within 0.2 s, the staff list download within 1 s (limit 2 s) |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Records | A driver and a teacher. No document added | Yes |
| 2. Leave | The screens open. No request is sent | Yes |
| 3. Attendance | The month is closed | Yes, including changes to a closed month |
| 4. Salaries | Two people, prepared, approved, paid, slip downloaded | Yes, also unpaid days, advances and limits |
| 5. Leaving | Last day and one letter | Yes, including the end of access |
| 6. Reports | Report opened | Yes, including the download |

## Limits found

- A person who comes back keeps one record with one joining date. Earlier periods of work are not listed separately.
- A person who works at two campuses has one record at one campus.
- Balances of all staff are in the downloaded list; there is no screen for them.
- A later change to a closed day is carried into the next salary; only part of that path is tested.
- Nobody approves a month in which they are paid, so a principal on the payroll cannot approve it.

## Success criteria not proven

- SC-001 and SC-002 are times for real people. Only automatic journeys were run.
- SC-006: see the [accessibility review](accessibility.md). Keyboard-only use was not tried.

## Only people can confirm

- An accountant: the calculation against the present payroll for one month.
- Office staff: that recording attendance for everyone is quick enough.
- A lawyer: the notice to staff and how long records are kept.
