# Validation: Student Records

**Date**: 2026-12-31 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop, 12-core computer. Invented students only.

**Result**: Every automated check passes. No person has followed the steps by hand, and no school has tried
the feature.

## Checks

| Check | Result |
|---|---|
| `scripts/check.ps1` | Passed: 424 backend tests, 10 web tests, style, types, module boundaries, migrations, dependency and secret scans. The dependency exception of feature 001 remains |
| `npm --prefix e2e test` | 47 passed. 3 skipped by design: keyboard journeys do not run on the phone profile |
| `pytest tests/isolation` | 59 passed, covering every operation of all three features |

**Correction, later on 2026-12-31**: `test_student_tables.py`, one of the listed tests, was missing when this was
written. It was added with feature 004, and passes.

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Add students | Yes | Yes |
| 2. Places | Yes, without subject choices | Yes |
| 3. Who sees what | Administrator and class teacher | Every standard role and every kind of detail |
| 4. Import | Two students, with mistakes and corrected | Yes, including failures and deletion |
| 5. Next year | Yes | Yes |
| 6. Leaving and transfer | Yes | Yes |
| 7. Documents and consents | Yes | Yes, including the EICAR test file |
| 8. Houses | Yes | Yes |

## Speed

Measured inside the server with 5,000 present and 20,000 former students, without network and browser.
Run `python -m tests.load.student_timing` to repeat it.

| Measured | Result | Target |
|---|---|---|
| 95% of searches | 0.13 s | 2 s (SC-004) |
| Slowest search | 0.19 s | |
| List of a section with 193 students | 0.10 s | |
| Import of 5,000 rows | 1.5 s to check, 8 s to save | |

Emails wait while an import is saved, so by about 8 seconds at this size. A second worker is not needed.

## Upgrading existing customers

The development database, with 148 organizations from earlier features, was upgraded with `erp migrate`.
Every standard role has exactly the new permissions of the
[permission contract](../contracts/permissions.md). `test_permission_upgrade` also proves that custom roles
do not change and that row security is back on.

## Still needs people

- SC-001 (adding a student in 3 minutes), SC-002 (loading 1,000 students in 2 hours) and SC-005 (promoting
  1,000 students in 1 hour), measured with school staff and invented data.
- A screen reader and a real phone.
- The independent security review, the legal review and a tested backup before any real student is entered.
