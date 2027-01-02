# Security Review: Admissions

**Date**: 2027-01-02 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in the program. This is a self-review. It does not replace the
independent review that the constitution requires. This feature adds pages that anybody can reach without an account.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| A stranger reads an application | Number and secret code together. Only a hash of the code is kept. A wrong number and a wrong code look the same | `test_a_family_applies_and_comes_back`, `test_five_wrong_codes_block_the_number` |
| A family sees another family's application or payment | The session names one application, and every answer is limited to it | `test_a_family_sees_only_its_own_payment`, isolation tests |
| One customer, school or campus reaches another's | The same rules as every other feature, and rules in the database | `backend/tests/isolation`, `test_a_campus_sees_only_its_own_rounds` |
| A program sends many forms | Counted by address and by school in each hour | `test_the_public_pages_limit_one_sender` |
| A harmful file is uploaded | Scanned before it is stored, pictures are drawn again, files are only downloaded, never shown in the page | `test_a_harmful_file_is_refused` |
| Young children are tested or interviewed, against the law | Refused by the program and again by a rule of the database | `test_classes_one_to_eight_have_no_test_or_interview`, `test_a_class_1_to_8_has_no_test_or_interview` |
| The system decides on a child | Checks only show a result. Every decision is taken by a person | Code review, `test_a_check_that_is_not_met_needs_a_reason` |
| A draw is repeated until it suits | Every draw is kept, and another one needs a reason | `test_a_draw_is_kept_and_another_needs_a_reason` |
| A family pays twice or changes the amount | The rules of feature 007: the server names the amount, and only the provider's answer enters it | `test_a_family_pays_once_and_gets_a_receipt`, `test_admission_online.py` |
| One person sends money out | A refund needs a second person | `test_money_is_returned_only_by_two_people` |
| A list is taken away unnoticed | A separate permission, a fresh confirmation of identity, and an event in the history. Text is never run as a formula | `test_the_download_holds_the_round_and_is_recorded` |
| Details of children are kept for ever | Deleted every night after the school's period | `test_details_of_those_not_admitted_are_deleted_after_the_period` |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data and money | Include this feature in the review already required |
| 2 | Razorpay was never used for real, not even its test mode | Blocks real money | Task T045 of feature 007 |
| 3 | The privacy notice, the periods and the rules for children's data need a lawyer | Blocks real data | Ask before the first school |
| 4 | Anyone who guesses application numbers, which follow one another, can block a family's access for an hour with wrong codes. Nothing can be read that way | Medium, accepted | The office can still help. Change the numbers if it happens |
| 5 | A program using many addresses can use up a school's limit of 300 forms an hour | Medium, accepted | The office can enter applications. A check against programs can be added at the web server |
| 6 | Receipts of fees keep the child's name after the application was deleted, as accounts must | Medium, accepted | Ask the lawyer how long receipts are kept |
| 7 | Reasons that staff write by hand stay in the activity history, and could contain a name | Medium | Tell staff not to write names in reasons |
| 8 | Deletion does not reach backups | Low | Decide how long backups are kept before production |
| 9 | Details are deleted by a nightly job that starts with the first sign-in. A school where nobody ever signs in is not cleaned | Low | Backups and monitoring in production should also watch the job |
