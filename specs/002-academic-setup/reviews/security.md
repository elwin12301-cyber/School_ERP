# Security Review: Academic Setup

**Date**: 2026-12-30 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in this feature. This is a self-review. It does not
replace the independent review that the constitution requires before release.

The [review of feature 001](../../001-tenant-identity-access/reviews/security.md) still applies: its
sign-in, sessions, request checks and open findings are unchanged.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| Seeing or changing another customer's setup | Forced row security on all 11 new tables. References between tables also prove the customer, and the school or class | `tests/isolation/`: every operation is tried across customers |
| Reaching another school or campus | Scope is checked in code on every request. Hidden and missing items get the same answer | `test_school_and_campus_scope`, `test_academic_teacher_access` |
| Gaining access by being assigned as a teacher | An assignment grants no permission | `test_academic_teacher_access` |
| Existing customers gaining too much from the upgrade | Only standard roles get the new permissions | `test_permission_upgrade`; upgrade of a database copy in [validation.md](validation.md) |
| Changing a closed year | Status is checked again after waiting for other changes in the school | `test_academic_closed_years`: every changing operation, also while the year is being closed |
| Overwriting someone else's work | Each save names the version that the person saw | `test_academic_versions` |
| Copying sections or teachers without the right to create them | Copying needs those permissions for the whole school | `test_academic_year_copy` |
| Changes without a trace | Every changing operation records an event with its author | `test_audit_coverage` fails if a new operation is missing |
| Finding staff through teacher search | Needs `teaching.assign` at the campus. Returns only name, username and identifier of active staff there, 50 at most | `test_academic_teaching` |

The secret scan and the dependency checks found nothing new.

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks release | Include this feature in the review already required for feature 001 |
| 2 | Someone who removes a taught subject sees the names of its teachers, even without `teaching.view`. The specification requires this warning. Standard administrator roles already see teachers, so it concerns custom roles only | Low, accepted | Mention it when offering custom roles |
| 3 | There is no limit on the total number of years, classes, subjects or sections of a school. Each request is limited, and only administrators can add them | Low | Set limits with the pricing plans |
| 4 | A custom administrator role without the new permissions can no longer give standard roles, because nobody may give permissions they lack | By design | Described in the [README](../../../README.md) |
