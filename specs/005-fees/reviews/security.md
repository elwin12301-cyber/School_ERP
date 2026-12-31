# Security Review: Fees

**Date**: 2026-12-31 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in this feature. This is a self-review. It does not replace the
independent review that the constitution requires. The reviews of the earlier features still apply.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| Another customer, school or campus sees or changes fees | Forced row security on all 16 tables. Every operation checks the student or the school | `tests/isolation/`: all 34 operations; `test_nobody_else_sees_fees` |
| Someone rewrites the past | The application has no database right to change or delete accounting rows | `test_the_past_cannot_be_rewritten` |
| Someone approves their own request | Refused by the program, and by the database | `test_nobody_decides_about_their_own_request`, `test_even_an_administrator_cannot_approve_their_own_request` |
| Money recorded twice after a lost connection or by two people | One key for each form, a lock for each student, and the balance that was seen | `test_saving_again_never_doubles`, `test_two_collectors_at_once`, browser test |
| Missing or repeated receipt numbers | The number is taken together with the payment | `test_receipt_numbers_have_no_gaps` |
| Wrong balances | One file writes entries and stops if an account does not add up | `test_random_accounts_always_add_up`, `test_a_damaged_account_is_stopped` |
| A collector changes a closed day | New entries are refused. The closed day keeps what was counted | `test_closing_the_day` |
| A stolen password of an accountant | Two-step verification is required, and downloads ask for confirmation | Permission tests, `test_every_change_and_download_leaves_an_event` |
| Amounts in the activity history | Hidden from readers without the permission | `test_every_change_and_download_leaves_an_event` |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data | Include this feature in the review already required |
| 2 | One person with two accounts could approve their own request | Medium | Schools must not give a person two accounts. Review the staff list regularly |
| 3 | A collector can record a cheque as returned without approval | Low, accepted | The entry, the person and the reason stay visible. Compare with the bank statement |
| 4 | A reference can contain a full card number if someone types it | Low | Train staff to enter only the slip number |
| 5 | The owner of the database can still change rows | Low, accepted | Limit access to the server. Compare backups |
