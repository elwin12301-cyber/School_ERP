# Validation: Tenant Foundation, Login and Roles

**Date**: 2026-12-30 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop, 12-core computer. The project's database and uploads
were deleted, then everything was started with the commands in [quickstart.md](../quickstart.md).

**Result**: Every automated check passes. Scenario 5 passes only against a simulated Google.

## Checks

| Check | Result |
|---|---|
| `scripts/check.ps1` | Passed: 197 backend tests, 10 web tests, style, types, dependency and secret scans. One known dependency problem is accepted: see [security.md](security.md) |
| `npm --prefix e2e test` | 29 passed. 1 skipped by design: the keyboard journey does not run on the phone profile |
| `scripts/load-test.ps1` | 95% of 2,043 sign-ins within 0.66 seconds; 0 failures |

The load test ran on this computer before the last small fixes to email and activity recording. It
does not predict the speed of a production server.

## Scenarios

Automated tests ran these. No person followed the steps by hand.

| Scenario | Result | Test |
|---|---|---|
| 1. Onboard a school | Passed | Browser: `onboarding.spec.ts` |
| 2. Separate customers | Passed | Browser: `quickstart.spec.ts`; backend: `tests/isolation` |
| 3. Limit roles by campus | Passed | Browser: `quickstart.spec.ts`, `roles.spec.ts` |
| 4. Recover and control access | Passed | Browser: `password.spec.ts`, `quickstart.spec.ts`. The 15-minute wait was tested with a simulated clock |
| 5. Google sign-in | **Partly** | Backend only, with a simulated Google: `test_google.py`, `test_google_attacks.py` |
| 6. Suspend and restore | Passed | Browser: `onboarding.spec.ts`; backend: `test_suspension.py` |

## Success criteria

| Criterion | Status |
|---|---|
| SC-001 Onboarding under 10 minutes | An automated journey takes well under a minute. Not timed with a person |
| SC-002 90% of staff activate without help | Not measured. Needs real users |
| SC-003 All cross-customer attempts refused | Met by the isolation tests |
| SC-004 95% of sign-ins within 2 seconds | Met on this computer |
| SC-005 Access ends within 1 minute | Met: it ends on the next request |
| SC-006 All listed actions recorded | Met by `test_audit_coverage.py` |
| SC-007 90% recover a password without help | Not measured. Needs real users |
| SC-008 Phone, keyboard and WCAG 2.2 AA | Partly: see [accessibility.md](accessibility.md) |

## Found and fixed by this validation

- On a first start, the worker stopped for good before the database was prepared, so no email was
  sent. It now waits and tries again.
- Trying to reset the access of a hidden colleague was refused but not recorded. It is now recorded.
