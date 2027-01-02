# Permission Contract: Admissions

Adds to the permission contracts of features 001 to 007, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `admission.view` | See rounds, enquiries, applications and reports | Organization | Campus | No |
| `admission.setup` | Settings, notice, rounds and classes | Organization | Campus; settings and notice need School | Yes |
| `admission.handle` | Record enquiries, enter and check applications, plan steps, new codes | Organization | Campus | No |
| `admission.result` | See and record results of tests and interviews | Organization | Campus | No |
| `admission.decide` | Offer, waiting list, not selected, draw | Organization | Campus | Yes |
| `admission.admit` | Admit, together with `student.manage` | Organization | Campus | No |
| `admission.fee` | See whom to charge and take fees of applicants | Organization | Campus | No |
| `admission.export` | Download lists | Organization | Campus | Yes |

| Role | Permissions |
|---|---|
| Organization administrator | All eight |
| School administrator | `view`, `setup`, `handle`, `result`, `admit`, `export` |
| Principal | `view`, `result`, `decide` |
| Accountant | `fee` |
| Others | None. Custom roles do not change |

Refunds of applicant fees use `fee.request` and `fee.approve`, always by two people.

## Access rules that are not permissions

| Rule | Meaning |
|---|---|
| `public` | The admission page, the enquiry and sending an application. Limited per address |
| `applicant` | A session for one application, opened with number and code. Everything else is "not found" |

## Rules

- All operations answer "not found" for a school that has not turned admissions on.
- `admission.fee` alone shows number, child's name, class, state and amounts, and nothing else.
- Document downloads need `admission.view` and are audit logged. Names of applicants are not written to the history.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `wrong_code` | 400 | Number or code is wrong. Not told apart |
| `round_closed` | 409 | The school takes no applications now |
| `notice_missing` | 409 | Write the privacy notice first |
| `screening_forbidden` | 409 | No test or interview for classes 1 to 8. Use a draw |
| `seats_full` | 409 | No seat is free. A reason is needed to go on |
| `offer_expired` | 409 | The last day has passed |
| `already_admitted` | 409 | The student exists already |
| `too_many_attempts` | 429 | Try again later |
