# Data Model: Transport

All tables have `id`, `organization_id` with forced row security, and the usual times and version where changed.

| Table | Holds | Rules in the database |
|---|---|---|
| `transport_settings` | school: enabled, fee_head_id, one_way_percent (1-100), warning_days | one per school |
| `transport_vehicles` | school, campus, registration, seats, hired, contractor, off_road, checks (GPS, camera, speed governor, attendant) | registration unique in the school; seats > 0 |
| `transport_crew` | school, campus, kind (driver, attendant), staff_id or full_name, user_id, licence_number (encrypted), status | |
| `transport_papers` | vehicle_id or crew_id, kind, number, ends_on, file_key, warned_soon, warned_ended | exactly one owner |
| `transport_routes` | school, campus, name, vehicle_id, driver_id, attendant_id, status | name unique in the school |
| `transport_stops` | route_id, position, name, morning_at, afternoon_at, status | |
| `transport_stop_amounts` | stop_id, year_id, amount (per instalment, in paise) | amount >= 0 |
| `transport_allocations` | school, student_id, route_id, board_stop_id (morning), leave_stop_id (afternoon), starts_on, ends_on | at least one stop; no overlap for a student in a direction |
| `transport_trips` | route_id, on, direction, vehicle_id, driver_id, attendant_id, reason, closed_at, closed_by | one per route, day, direction |
| `transport_marks` | trip_id, student_id, mark (boarded, not_boarded, handed_over), at, by, reason | only added |
| `transport_events` | school, vehicle_id, route_id, at, kind (breakdown, accident, safety, other), what, action, told, by | only added |
| `transport_maintenance` | vehicle_id, on, kind (service, repair), what, cost, next_due_on, by | |
| `transport_devices` | vehicle_id, provider, device_id, latitude, longitude, seen_at | one per vehicle |

The account of the tracking provider (key and secret, encrypted) is part of `transport_settings`.

## Changes

- `fee_heads`: `managed_by` (null or `transport`).
- `comm`: audience `routes`; event `missed_bus`.

## States

- Trip: open, then closed. A correction after closing needs a reason.
- Allocation: starts on a date, may end on a date. Never deleted once a trip or charge refers to its days.
