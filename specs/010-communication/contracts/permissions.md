# Permission Contract: Communication

Adds to the permission contracts of features 001 to 009, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `message.setup` | Turn the feature on, ways, quiet hours, automatic notices, preferences of guardians | Organization | School | Yes |
| `circular.send` | Write, approve and withdraw circulars for schools, campuses, classes and staff; delivery records | Organization | Campus | Yes |
| `circular.section` | Write to sections the person teaches, or any section for holders of `circular.send`; own records | Organization | Campus | No |
| `circular.alert` | Send emergency alerts | Organization | Campus | Yes |
| `message.converse` | Write with guardians of students the person teaches | Organization | Campus | No |
| `message.oversee` | Open a conversation with a reason | Organization | Campus | Yes |

| Role | Permissions |
|---|---|
| Organization administrator | All |
| School administrator | `message.setup`, `circular.send`, `circular.section`, `circular.alert`, `message.converse` |
| Principal | `circular.send`, `circular.section`, `circular.alert`, `message.converse`, `message.oversee` |
| Teacher | `circular.section`, `message.converse` |
| Others | None. Custom roles do not change |

`message.converse` reaches only the guardians of students the person teaches, so it does nothing for an administrator
who teaches nobody. Administrators hold it so that they can give and manage the teacher role (feature 001).

## Own things

Operations under `/me/circulars`, `/me/preferences` use the access rule `session`: a signed-in staff account.
Operations under `/family` use the rule `guardian` of feature 007, and answer only about their own children.

## Rules

- All operations answer "not found" for a school that has not turned the feature on.
- A circular for a school, a campus or staff is approved by someone other than its writer.
- Sending an alert, and setting a provider account, need a confirmation of identity from the last 10 minutes.
- The activity history holds no message texts, addresses or secrets.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `already_sent` | 409 | A sent circular cannot change |
| `needs_approval` | 409 | Another person must approve it first |
| `nobody_to_reach` | 409 | The audience has no one |
| `way_not_set_up` | 409 | Set up and test this way first |
| `not_your_student` | 404 | Answered as "not found" |

The refusal `own_request` of earlier features is used for approving one's own circular.

## Circular operations

The operations under `/comm/schools/{school_id}/circulars`, `/circular-count` and `/comm/circulars/{circular_id}` are
open to two kinds of writer, so their access rule is `session` and the program then requires `circular.send`, or
`circular.section` for the person's own sections and own circulars. Anyone else is answered "not found".
Alerts also require `circular.alert`.
