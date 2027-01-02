# Validation: Admissions

**Date**: 2027-01-02 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop. Invented families and the invented payment provider only.

**Result**: every automatic check passes. No school staff member or family has tried the feature, and Razorpay itself
was never used.

| Check | Result |
|---|---|
| `scripts/check.ps1` | All checks passed: 866 server tests, 10 web tests, style, types, module boundaries, database match, packages and secrets. One test for two offers at once was added afterwards and passes |
| `npm --prefix e2e test` | 85 passed, 7 skipped (keyboard tests, which run only at desktop size) |
| Isolation tests | Cover every operation, for other customers, schools and campuses |
| `python -m tests.load.admission_timing` | 2,000 applications, 200 families sending at once: 95% of all answers within 0.52 s, the slowest screen within 0.72 s (limit 2 s) |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Open a round | Yes | Yes |
| 2. Apply | Yes, with one document | Yes |
| 3. Check | One complete application | Yes, also missing documents and a child too young |
| 4. Decide | One offer, accepted | Yes: seats, draw, waiting list, an offer that expired, two offers at once |
| 5. Admit | Yes | Yes, including a sister and a former student |
| 6. Fees | Admission fee in cash | Yes, including online payment and refunds |
| 7. Steps | Yes, for class 11 | Yes, refused for classes 1 to 8 |
| 8. Enquiries | Yes | Yes |
| 9. Report and delete | Figures and download | Yes, including deletion after the period |

## Found by the full run, and repaired

- Lines in two database files were too long, and two tables of applicant fees did not match the program's description of
  them. Migration 0028 brings them together.

## Success criteria not proven

- SC-001 and SC-002 are times for real people (a family applying in under 10 minutes, staff admitting in under 2). Only
  automatic journeys were run.
- SC-009: see the [accessibility review](accessibility.md). Keyboard-only use was not tried.

## Only people can confirm

- That the screens make sense to office staff and to parents.
- Online payment of a family in a real browser, and Razorpay in its test mode.
- The privacy notice, the deletion period and the rules for classes 1 to 8, by a lawyer.
