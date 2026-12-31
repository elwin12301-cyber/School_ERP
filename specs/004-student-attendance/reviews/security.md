# Security Review: Student Attendance

**Date**: 2026-12-31 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in this feature. This is a self-review. It does not replace the
independent review that the constitution requires. The reviews of the earlier features still apply.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| Another customer, school, campus or section | Forced row security on all 10 tables; one file decides which sections a person reaches | `tests/isolation/`: all 22 operations; `test_who_may_mark` |
| Names or contacts shown to the wrong staff | They come only through the rules of feature 003 | `test_the_day_of_a_campus`: roles without student permissions |
| Cleaning up old absences | Time limit, reason and visible history. Leave follows the same rule | `test_after_the_time_limit`, `test_old_absences_cannot_be_cleaned_up_with_leave` |
| Raising percentages by adding holidays | The number of affected registers must be confirmed, and is recorded. Marks are never deleted | `test_days_off_cannot_be_marked_and_keep_their_marks` |
| Changing a closed year | Same lock and status check as the other features | `test_a_closed_year_never_changes` |
| Health details | Only general kinds of reason. The screens ask not to write more | `test_no_staff_card_or_biometric_data`, screens |
| Attendance in the activity history | Values hidden from readers without the permission | `test_the_history_hides_attendance` |
| Children's data left on shared phones | Marks are kept only on the open page | Review of the code: no browser storage is used |
| Changes without a trace | Every change and download leaves an event | `test_every_change_and_download_leaves_an_event` |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data | Include this feature in the review already required |
| 2 | A note can still contain medical details if someone writes them | Low, accepted | The screens warn. Train staff |
| 3 | A new class teacher sees the marks of the present students from before they took over the section | By design | They need them for the monthly register |
