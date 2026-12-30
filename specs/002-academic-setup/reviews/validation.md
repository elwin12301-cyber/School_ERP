# Validation: Academic Setup

**Date**: 2026-12-30 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop, 12-core computer.

**Result**: Every automated check passes, and every scenario passes. No person has followed the steps by
hand, and no school has tried the feature.

## Checks

| Check | Result |
|---|---|
| `scripts/check.ps1` | Passed: 346 backend tests, 10 web tests, style, types, module boundaries, migrations, dependency and secret scans. The dependency exception of feature 001 remains |
| `npm --prefix e2e test` | 38 passed. 2 skipped by design: the keyboard journeys do not run on the phone profile |
| `pytest tests/isolation -s` | 59 passed. The report lists every operation of both features |

## Upgrading existing customers

A copy of a development database from feature 001, with 69 organizations and 127 users, was upgraded
with `erp migrate`.

| Compared before and after | Result |
|---|---|
| Rows in all 18 existing data tables | Identical |
| Permissions of custom roles | Identical |
| Permissions of standard roles | Only the additions in [permissions.md](../contracts/permissions.md) |
| Row security | Forced on every customer table |
| An existing customer | Could set up a year, assign a teacher and prepare the next year |

## Scenarios

| Scenario | Result | Test |
|---|---|---|
| 1. Set up a year | Passed | Browser: `academics.spec.ts` |
| 2. Classes, boards and sections | Passed | Browser: `academics.spec.ts` |
| 3. Subjects | Passed | Browser: `academics.spec.ts` |
| 4. Teachers | Passed | Browser: `academics.spec.ts` |
| 5. Next year | Passed | Browser: `academics.spec.ts` |

Scenario 5 was corrected: the new year is made current before the class is renamed. A year keeps its old
names only from the moment it closes (FR-022).

## Speed

`python -m tests.load.academic_timing`, with 20 classes, 100 sections, 12 subjects, 200 teachers and 1,300
teacher assignments. Times are for one person, on the server only, without the network or the browser.

| Work | Middle | 95% within |
|---|---|---|
| Slowest screen (Academic setup) | 0.18 s | 0.29 s |
| Every other screen | 0.13 s or less | 0.18 s |
| Copying the whole year | 0.40 s | 0.52 s |

This does not predict the speed of a production server or of many schools working at once.

## Success criteria

| Criterion | Status |
|---|---|
| SC-001 A school set up in under the target time | Not measured. Needs a person at a school |
| SC-002 Next year prepared in under 10 minutes | The system needs under 1 second. Not timed with a person |
| SC-003 All attempts outside one's scope refused | Met by the isolation tests |
| SC-004 95% of screens within 2 seconds | Met on this computer, for the server's part |
| SC-005 Closed years never change | Met by `test_academic_closed_years.py` |
| SC-006 All changes recorded | Met by `test_audit_coverage.py` |
| SC-007 Phone, keyboard and WCAG 2.2 AA | Partly: see [accessibility.md](accessibility.md) |

## Still to do

- A trial with staff of several schools, on different boards.
- Checking the suggested board and class names against official sources. The product calls them common
  names, not an official list.
