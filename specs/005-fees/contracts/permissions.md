# Permission Contract: Fees

Adds to the permission contracts of features 001 to 004, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `fee.view` | See plans, accounts, receipts, requests, overdue lists and reports | Organization | Campus | No |
| `fee.settings` | Set fee heads, plans, concession kinds and rules | Organization | School | Yes |
| `fee.charge` | Charge students, choose optional fees, add single charges | Organization | Campus | Yes |
| `fee.collect` | Record payments, use advances, record cheque results and calls, close the own day | Organization | Campus | Yes |
| `fee.request` | Ask for concessions, reversals and refunds | Organization | Campus | No |
| `fee.approve` | Approve or refuse requests of other people | Organization | Campus | Yes |
| `fee.export` | Download reports and lists | Organization | Campus | Yes |

Administrative permissions require MFA. **Accountants must therefore set up MFA at their next sign-in.**

## Standard roles

| Role | Added permissions |
|---|---|
| Organization administrator, school administrator | All seven |
| Principal | `fee.view`, `fee.request`, `fee.approve`, `fee.export` |
| Accountant | `fee.view`, `fee.charge`, `fee.collect`, `fee.request`, `fee.export` |
| Teacher, transport staff, librarian, other staff, platform administrator | None |

Custom roles do not change.

## Rules

- Names and contacts are shown only to people who may see the student in feature 003.
- Nobody may decide a request that they made, whatever their role. The database refuses it too.
- `fee.settings` given at campus scope has no effect.
- A school that a student has left keeps its account, and may still collect. The new school does not see it.
- Only the collector closes their own day.
- Downloads also need proof of identity within the last 10 minutes.
- Nothing can be recorded at a suspended or inactive school or campus. Dues of a closed year can still be paid.
- The audit history hides amounts and reasons from readers without `fee.view`.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `balance_changed` | 409 | The account changed since the page was opened |
| `more_than_owed` | 409 | An amount is larger than what is left to pay, or a concession larger than its charge |
| `more_than_advance` | 409 | A refund is larger than the money that can be returned |
| `day_closed` | 409 | The person has closed that day |
| `own_request` | 403 | People cannot approve their own request |
| `already_decided` | 409 | The request was decided or withdrawn |
| `plan_in_use` | 409 | The change would alter instalments that students were charged for |
