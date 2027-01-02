# Permission Contract: Inventory and assets

Adds to the permission contracts of features 001 to 012, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `inventory.view` | Stores, balances, orders, assets and reports | Organization | Campus | No |
| `inventory.request` | Raise a purchase request and change one's own | Organization | Campus | No |
| `inventory.stock` | Issue, return, receive, report faults, count and scan | Organization | Campus | No |
| `inventory.manage` | Stores, items, suppliers, orders, assets, disposal requests; settings and items for the whole school | Organization | Campus | Yes |
| `inventory.approve` | First approval of a purchase; disposals; count differences | Organization | School | Yes |
| `inventory.approve_high` | Second approval above the school's limit | Organization | School | Yes |
| `inventory.pay` | Record supplier invoices and mark them paid | Organization | School | Yes |

| Role | Permissions |
|---|---|
| Organization administrator, school administrator | All |
| Storekeeper (new) | `inventory.view`, `inventory.request`, `inventory.stock`, `inventory.manage` |
| Principal | `inventory.view`, `inventory.approve` |
| Accountant | `inventory.view`, `inventory.pay` |
| Librarian, teacher | `inventory.request` |

## Rules

- A school that has not turned inventory on, and whatever is outside a person's campuses, look as if they did not exist.
- Nobody decides on their own request, disposal or count, and the two approvals of a purchase are two people.
- `GET /me/inventory` shows a staff member only what is issued to them, their assets and their own requests.
- Someone with `inventory.request` but not `inventory.view` can list the items to ask for and their own requests only.
