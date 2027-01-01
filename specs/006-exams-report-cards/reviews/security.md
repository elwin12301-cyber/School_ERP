# Security Review: Exams and Report Cards

**Date**: 2027-01-01 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in this feature. This is a self-review. It does not replace the
independent review that the constitution requires. The reviews of the earlier features still apply.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| Another customer, school or campus sees or changes marks | Forced row security on every table. Every operation checks the section or the school | `tests/isolation/test_all_operations.py` covers all 39 operations |
| A teacher sees or changes marks of others | Only assigned subjects, and only while assigned | `test_a_teacher_sees_only_their_own_sheets`, `test_a_teacher_who_no_longer_teaches_loses_access` |
| Results are seen before they are checked | Unpublished marks are shown to the subject teacher and to people who check | `test_a_class_teacher_does_not_see_unpublished_marks_of_others` |
| The principal publishes something else than was on the screen | The preview has a fingerprint, compared with the marks locked | `test_publishing_what_was_seen` |
| A published result is changed secretly | The application has no database right to change or delete what was issued | `test_what_was_issued_cannot_be_rewritten` |
| Someone approves their own correction | Refused by the program, and by the database | `test_nobody_approves_their_own_request`, `test_nobody_decides_about_their_own_correction` |
| Marks lost or overwritten | A version for each student. An older copy is refused for that student only | `test_sending_again_after_a_lost_answer`, `test_two_people_save_at_the_same_moment`, browser test |
| Wrong figures | Whole numbers only, and a second, separate calculation to compare with | `test_thousands_of_random_plans_agree_with_the_second_calculation`, `test_figures_by_hand` |
| A file with many children's results leaves the school | A permission of its own, a fresh confirmation of identity, and an entry in the activity history | `test_the_file_needs_a_fresh_confirmation`, `test_every_change_and_download_leaves_an_event` |
| A report card is held back because of fees, or shows them | Exams do not use the fees module (FR-026) | Module boundary check |
| AI changes marks (FR-022) | There is no AI in this feature | Code review |
| Results reach families by mistake (FR-036) | Nothing is sent to families | Code review |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data | Include this feature in the review already required |
| 2 | A principal or organization administrator with a second account could approve their own correction | Medium | Schools must not give a person two accounts |
| 3 | An organization administrator can enter marks and also publish them | Medium, accepted | Give this role to few people. Every step is in the activity history |
| 4 | Remarks are free text. Someone could write about health or family | Medium | The screen warns against it. The principal reads remarks before publishing |
| 5 | Nothing marks a printed card as genuine | Low | Compare it with the system when in doubt |
| 6 | The owner of the database can still change rows | Low, accepted | Limit access to the server |
