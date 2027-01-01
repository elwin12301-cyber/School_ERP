# Security Review: Parent Portal and Online Payment

**Date**: 2027-01-01 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in the program. This is a self-review. It does not replace the
independent review that the constitution requires, and that is more important here than in any earlier feature: people
outside the school sign in, and money moves. The reviews of the earlier features still apply.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| A parent sees another child | One check before every answer. Other children, those of other customers and invented numbers look the same | `test_a_guardian_reaches_only_own_children` tries every operation for guardians |
| A parent uses something made for staff | Accounts of guardians hold no role, and every operation of staff refuses them | `test_a_guardian_reaches_only_what_is_made_for_guardians` |
| Access goes on after it was withdrawn | Nothing is remembered between requests | `test_withdrawn_access_ends_at_once`, browser test |
| A lost letter is used by a stranger | The code works once and for seven days, only with digits of the phone number, and wrong tries are limited | `test_wrong_letters_all_look_the_same`, `test_a_letter_ends_after_seven_days_and_with_the_access` |
| A contact who must not have access gets it | A restricted note is never passed over, also not for a whole class | `test_a_restricted_note_needs_someone_who_may_read_it`, `test_a_whole_section` |
| Unpublished results are seen, or noticed | The portal reads only what was published and released, and says nothing about the rest | `test_only_published_results`, `test_results_with_a_later_time` |
| A false message enters a payment | A message only makes the system ask the provider. Its signature is checked too | `test_a_message_alone_is_not_a_payment`, `test_false_messages` |
| One payment is entered twice, or lost | A number of the provider is entered once, guarded by the database. A timer and the nightly comparison find what was missed | `test_everybody_asks_at_once`, `test_any_order_of_events`, `test_a_lost_connection` |
| The browser changes the amount | The server calculates it from the dues | `test_the_server_decides_the_amount` |
| The provider's keys are stolen | Encrypted in the database, never shown again, not in the history or logs. Changing them needs a fresh confirmation of identity | `test_secrets_are_never_shown_or_kept_readable`, `test_no_secret_is_stored_shown_or_logged` searches every table |
| One person sends money out | A refund needs a second person, and goes back only to the payer, by the provider | `test_two_people_return_money`, `test_online_money_does_not_leave_at_the_office` |
| A refund is sent twice, or believed refused when it was sent | Each refund has its own number at the provider. No answer is never a refusal | `test_a_lost_answer_does_not_send_twice`, `test_wrong_keys_are_not_a_refusal` |
| A program of the provider misuses the parent's session | None runs in our pages. Only the payment page may send a form, and only to the provider | `infra/proxy/Caddyfile`. The header was read for four addresses |
| Details of the payer are collected | Card numbers, UPI addresses, phone and email of the payer are not stored | `test_nothing_about_the_payer_is_kept` |
| The invented provider is used in production | It is neither offered nor served there | `test_real_and_test_keys_never_mix` and code review |
| Something happens without a trace | Every change and download leaves an event | `test_every_change_and_download_leaves_an_event` |

## Found and fixed in this review

- While a school was suspended, staff could not withdraw a parent's access, although parents could still sign in. Now
  they can.
- Accountants of a suspended school could still close differences. Now they cannot.
- The rule that lets the payment page send a form to the provider did not take effect. It is now tested with real
  answers of the web server.

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data and money | Include this feature in the review already required |
| 2 | Razorpay was never used for real, not even its test mode | Blocks real money | Task T045. Needs a free test account of the project owner |
| 3 | The privacy notice and the rules for children's data need a lawyer | Blocks real data | Ask before the first school |
| 4 | Parents have no second step at sign-in | Medium, accepted | They see only their own children, and cannot move money except by paying |
| 5 | Someone who takes the letter and knows the phone number can open it before the parent | Medium | Hand over letters personally where there is a dispute. The parent then sees that the letter was used |
| 6 | The owner of the database, with the server's key file, can read the provider's keys | Medium, accepted | Limit access to the server. Keep the key file apart from backups |
| 7 | A bank can take money back months later | Low | It is listed as a difference, and the dues are opened again |
