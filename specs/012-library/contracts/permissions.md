# Permission Contract: Library

Adds to the permission contracts of features 001 to 011, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `library.view` | See the catalogue and reports without borrower names | Organization | Campus | No |
| `library.lend` | Lend, return, reserve, see borrowers, record fines and payments | Organization | Campus | No |
| `library.manage` | Titles, copies, import, stock checks, digital items; settings with it for the whole school | Organization | Campus | Yes |
| `library.approve` | Approve waiving a staff fine and writing off missing copies | Organization | School | Yes |

| Role | Permissions |
|---|---|
| Organization administrator, school administrator | All |
| Librarian | `library.view`, `library.lend`, `library.manage` |
| Principal | `library.view`, `library.approve` |

Custom roles do not change. Removing a student's charged fine uses `fee.approve` of feature 005.

The list of fines asks for `library.view` at the door and then shows it only to someone who also holds
`library.lend` or `library.approve` at the campus.

The list of stock checks likewise asks for `library.view` at the door and then for `library.manage` or
`library.approve` at the campus.

## Rules

- All operations answer "not found" for a school that has not turned the library on.
- A signed-in staff member sees their own loans, fines and staff digital items (`/me/library`).
- Operations under `/family` use the rule `guardian` of feature 007 and answer only about their own children.
- Nobody approves a waiver or write-off that they asked for.
- The activity history of the library names copies, not borrowers' reading.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `not_available` | 409 | The copy is not free for this borrower |
| `limit_reached` | 409 | At the limit or overdue; a reason is needed |
| `no_renewal` | 409 | No renewals left, or someone is waiting |
| `own_request` | 409 | Someone else must decide (existing code) |
