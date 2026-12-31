# Validation: Fees

**Date**: 2026-12-31 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop, 12-core computer. Invented students and amounts only.

**Result**: Every automated check passes. No accountant has tried the feature yet.

| Check | Result |
|---|---|
| `scripts/check.ps1` | Passed: 560 backend tests, 10 web tests, style, types, module boundaries, migrations, dependency and secret scans. The dependency exception of feature 001 remains |
| `npm --prefix e2e test` | 61 passed. 5 skipped by design: keyboard journeys do not run on the phone profile. A second complete run on a busy computer took three times as long, and one older test (academic screens) passed its limit of 2 minutes. Alone, it passed |
| Isolation tests | Cover every operation of all five features |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Set up and copy | Yes | Yes |
| 2. Charge, charge again, optional fees | Yes | Yes, including late joiners and changed classes |
| 3. Collect, family payment, lost connection, receipts | Yes | Yes, including two collectors at once |
| 4. Overdue list, calls, teachers see nothing | Yes | Yes |
| 5. Concession with a second person | Yes | Yes, including later charges and paid instalments |
| 6. Corrections | Returned cheque and a refused request | Yes, including cancelled receipts and refunds |
| 7. Closing and reports | Yes | Yes, reports compared with the receipts |
| 8. Late fees | Leaving one out, and charging one | Yes, on both sides of the days of grace |

## Speed

Measured inside the server with 5,000 students, five years, 1,010,000 entries and 705,000 allocations, without network
and browser. Run `python -m tests.load.fee_timing` to repeat it.

| Measured | Usual | Slowest |
|---|---|---|
| One account with five years | 0.06 s | 0.16 s |
| Collect | 0.15 s | 0.23 s |
| Overdue, one class | 1.10 s | 1.31 s |
| Overdue, whole campus | 1.29 s | 1.45 s |
| Report of a month | 0.07 s | 0.09 s |
| Report of a year | 0.27 s | 0.33 s |
| Students to check, whole campus | 1.50 s | 1.63 s |
| Check a class of 1,000 students before charging | 14 s | 20 s |
| Charge 1,000 students (10,000 charges) | 12 s | Measured once |

SC-007 is met except for charging, which has its own target of 5 minutes (SC-002).

Measuring found three problems, which were solved: the overdue list took 3.2 seconds, "Students to check" took 55
seconds, and checking a payment could read all entries of a school (migration 0016).

Loading several years of old accounts at once is out of scope. It would need fresh database statistics first.

## Older browser tests

The first complete runs failed in four older tests. One found two texts after "Refused a fee request" was added. Three
typed or looked before the next page or list had loaded. They now wait for it.

A fifth failure happened once and was not explained: in scenario 3 of feature 001, the server's answer to setting up
two-step verification had no key. It did not return in 10 repeated and two complete runs. The test now shows the
server's answer if it happens again.

## Upgrading existing customers

The development database was upgraded with `erp migrate`. The upgrade test compares every standard role with the
[permission contract](../contracts/permissions.md).

## Still needs people

- SC-001 and SC-002: an accountant who collects and sets up fees with invented data.
- The fee sheets of two or three schools, to see whether the plan fits them.
- Advice from an accountant about receipts, tax and how long accounts are kept.
- A daily backup that was restored, with accounts compared before and after.
- The release gates of features 001 and 003.
