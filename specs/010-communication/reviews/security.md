# Security Review: Communication

**Date**: 2027-01-02 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in the program. This is a self-review. It does not replace the
independent review that the constitution requires.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| One customer, school or campus reaches another's | The same rules as every other feature, and rules in the database | `backend/tests/isolation` |
| A family reads news or a file meant for others | Only recorded recipients get it; withdrawn access ends at once | `test_comm_circulars.py` |
| One person sends to a whole school | A second person approves; a changed draft is approved again | `test_comm_circulars.py` |
| A false alert | Own permission and a fresh confirmation | `test_comm_delivery.py` |
| A sent notice or message is rewritten | Refused by rules of the database | `test_comm_tables.py` |
| Private facts on a phone or in mail | Automatic notices and message mails say only that there is news | `test_comm_automatic.py` |
| Others read a conversation | Only its two people; a leader only with a recorded reason | `test_comm_threads.py` |
| Provider secrets are read from the database | Stored encrypted and never shown again | Reading the code |
| Messages are sent twice | A delivery is marked before the provider is called and never repeated if unsure | `test_comm_delivery.py` |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data | Include this feature in the review already required |
| 2 | Consent, notices to families and retention need a lawyer. Nothing is deleted yet | Blocks real data | Ask before the first school |
| 3 | No real SMS or WhatsApp provider has been tried; SMS registration in India is not done | Blocks SMS and WhatsApp | Choose a provider and register |
| 4 | A circular that may or may not have reached the provider is shown as "not known" and left for the school | Low | By design, so that nothing is sent twice |
| 5 | An email circular carries its title and text, so it is only as private as the family's mailbox | Accepted by the owner | None |
