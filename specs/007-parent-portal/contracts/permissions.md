# Permission Contract: Parent Portal and Online Payment

Adds to the permission contracts of features 001 to 006, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `portal.view` | See which guardians have access. Class teachers: own section | Organization | Campus | No |
| `portal.manage` | Give and withdraw access, print letters, write the privacy notice | Organization | Campus; the notice needs School | Yes |
| `payment.view` | See online payments, settlements and differences | Organization | School | No |
| `payment.settings` | Connect a provider, turn online payment on or off | Organization | School | Yes |

Administrative permissions require MFA.

## Standard roles

| Role | Added permissions |
|---|---|
| Organization administrator | All four |
| School administrator | `portal.view`, `portal.manage`, `payment.view` |
| Principal | `portal.view`, `payment.view` |
| Accountant | `payment.view` |
| Teacher | `portal.view` |
| Transport staff, librarian, other staff, platform administrator | None |

Custom roles do not change.

## Existing permissions used here

| Permission | New use |
|---|---|
| `attendance.mark` | See and decide on leave requests, where the person may record leave |
| `fee.request`, `fee.approve` | Refund of an online payment, always by two people |
| `fee.collect` with `payment.view` | Close a listed difference, with a note |
| `result.publish` | Choose when families see results |

## Access rules that are not permissions

| Rule | Meaning |
|---|---|
| `guardian` | Signed in with a guardian account. Staff are refused. Every operation then checks the child (research R3) |
| `provider` | No sign-in. The message must be proved genuine, or nothing in it is trusted (research R12) |

## Rules

- A guardian account holds no permission and can never receive a role. The database refuses it too.
- A child without access looks the same as one that does not exist (404). The attempt is audit logged.
- Without fee access, dues, receipts and payment also return 404.
- Saving provider keys, turning payment on and printing letters need proof of identity within the last 10 minutes.
- Staff lists of accounts do not contain guardians. Names of guardians need `student.view_contacts`.
- Giving access to a guardian with a restricted note needs an explicit confirmation by someone who may read the note.
  Others are told to ask such a person.
- Confirmations of payments already started are received while payment is off or the organization is suspended.
- The audit history shows amounts of payments only to readers with a fee permission, as in feature 005.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `invalid_letter` | 400 | The code, digits or both are wrong, used, expired or withdrawn. The reason is not told apart |
| `notice_missing` | 409 | The school has not written its privacy notice |
| `phone_missing` | 409 | The guardian has no phone number, so no letter can be made |
| `restricted_note` | 409 | A restricted note exists. Must be confirmed |
| `notice_unread` | 403 | The guardian must be shown the notice first |
| `release_passed` | 409 | Families can already see these results |
| `payment_off` | 409 | The school does not take online payments now |
| `payment_running` | 409 | A payment for the same dues is being checked. Can be confirmed |
| `balance_changed` | 409 | The dues changed. Look at them again |
| `below_lowest` | 422 | The school's lowest amount for a part payment |
| `account_refused` | 409 | The provider did not accept the keys, or they are of the wrong kind (test or real) |
| `provider_unavailable` | 503 | The provider does not answer. Nothing was started |
| `use_refund` | 409 | An online receipt cannot be cancelled. Refund it |
