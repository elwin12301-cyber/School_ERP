# Data Model: Inventory and assets

All tables have `id`, `organization_id` with forced row security, and the usual times and version where changed. Names
begin with `inv_`.

| Table | Holds | Rules in the database |
|---|---|---|
| `inv_settings` | school: enabled, approval_limit | one per school |
| `inv_stores` | school, campus, name, closed_at | name unique at the campus |
| `inv_items` | school, name, category, unit, kind (consumable, asset), reorder_level, active | name unique in the school |
| `inv_balances` | store_id, item_id, quantity, value | one per store and item; neither below zero |
| `inv_entries` | store_id, item_id, kind (opening, receipt, issue, return, correction, sent_back, count), quantity (signed), value, staff_id, department, issue_entry_id, reason, by | only added |
| `inv_suppliers` | school, name, contact, phone, email, address, tax_number, active | |
| `inv_requests` | school, campus, reason, state (waiting, second, approved, refused, ordered), total, asked_by, first_by, second_by, note | the three people differ |
| `inv_request_lines` | request_id, item_id, quantity, estimated_price | quantity above zero |
| `inv_orders` | request_id, supplier_id, number, state (open, part, received, cancelled), total | number unique in the school; one order per request |
| `inv_order_lines` | order_id, item_id, quantity, price, received | received not above quantity |
| `inv_receipts` | order_id, store_id, received_on, amount, note, invoice fields, paid fields | paid only with an invoice |
| `inv_assets` | school, campus, number, name, category, cost, bought_on, warranty_until, condition, place, custodian_staff_id, receipt_id, disposed_at | number unique in the school |
| `inv_asset_events` | asset_id, what, detail, by | only added |
| `inv_work` | asset_id, fault, reported_on, done_on, work, cost | |
| `inv_disposals` | asset_id, how, reason, proceeds, state, asked_by, decided_by | one waiting per asset; decider differs |
| `inv_stock_counts` and `inv_count_lines` | store, state (counting, waiting, done), counted by, decided by; item, expected, counted | one open per store; decider differs |
| `inv_asset_checks` and `inv_asset_seen` | campus, started_on, closed_at; asset seen | one open per campus; once each |

## States

- Request: waiting, then (above the limit) second, then approved or refused; approved becomes ordered.
- Order: open, part received, received; cancelled keeps what has arrived.
- Asset: in use, needs work (open work), waiting for disposal, disposed. Disposed assets stay in the register.
