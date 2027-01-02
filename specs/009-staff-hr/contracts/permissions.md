# Permission Contract: Staff and Human Resources

Adds to the permission contracts of features 001 to 008, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `hr.view` | See staff records, who is away, and reports without salaries | Organization | Campus | No |
| `hr.setup` | Turn the feature on, leave types, weekly offs | Organization | School | Yes |
| `hr.manage` | Records, corrections, leaving and letters | Organization | Campus | Yes |
| `hr.document` | Add and open staff documents | Organization | Campus | Yes |
| `hr.attendance` | Record days, close months, approve changes | Organization | Campus | No |
| `hr.leave` | Approve leave and adjust balances | Organization | Campus | No |
| `hr.export` | Download lists | Organization | Campus | Yes |
| `payroll.prepare` | Salary parts, rates, salaries, advances, prepare and mark paid, see salaries | Organization | School | Yes |
| `payroll.approve` | See salaries and approve a month | Organization | School | Yes |

| Role | Permissions |
|---|---|
| Organization administrator | All nine |
| School administrator | `hr.view`, `hr.setup`, `hr.manage`, `hr.document`, `hr.attendance`, `hr.leave`, `hr.export` |
| Principal | `hr.view`, `hr.attendance`, `hr.leave`, `payroll.approve` |
| Accountant | `payroll.prepare` |
| Others | None. Custom roles do not change |

## Own record

Operations under `/me/staff` use the access rule `session`: a signed-in staff account that has a staff record. The person is taken from the
session. Without a record the answer is "not found".

## Rules

- All operations answer "not found" for a school that has not turned the feature on.
- Salaries and identity numbers appear in no operation of `hr.view` or `hr.manage`.
- Approving a month, downloading, and seeing whole identity numbers need a confirmation of identity from the last 10
  minutes.
- The activity history holds no amounts of salaries and no identity numbers.

- The list of payroll months and one month are open to holders of `payroll.prepare` or `payroll.approve` of the school. The contract
  marks them `session`, and the program checks the two permissions.
- Nobody approves a month in which they are paid, or one that they prepared.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `leave_overlaps` | 409 | Leave for these days exists already |
| `month_closed` | 409 | The month of attendance is closed |
| `month_locked` | 409 | An approved month cannot change |
| `rates_missing` | 409 | Enter the rates before preparing |

The refusals `own_request` and `last_administrator` of earlier features are used as well.
