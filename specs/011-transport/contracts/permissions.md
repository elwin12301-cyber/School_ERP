# Permission Contract: Transport

Adds to the permission contracts of features 001 to 010, whose rules and refusals apply unchanged.

| Permission | Allows | Highest scope | Lowest useful scope | Administrative |
|---|---|---|---|---|
| `transport.view` | See vehicles, crew, routes, allocations, trips and events | Organization | Campus | No |
| `transport.manage` | Settings, vehicles, crew, routes, allocations, trips, events, maintenance | Organization | Campus | Yes |
| `transport.fees` | Set amounts for stops and charge what does not match | Organization | School | Yes |
| `trip.mark` | Mark and close the trips of routes the person is crew of that day | Organization | Campus | No |
| `transport.location` | See the last known place of vehicles | Organization | Campus | Yes |

| Role | Permissions |
|---|---|
| Organization administrator | All |
| School administrator | All |
| Principal | `transport.view`, `transport.location` |
| Accountant | `transport.view`, `transport.fees` |
| Teacher, other staff | `trip.mark` |

Custom roles do not change.

## Rules

- All operations answer "not found" for a school that has not turned transport on.
- Settings belong to the school; the tracking account needs a confirmation of identity from the last 10 minutes.
- Seeing a crew member's licence number needs `transport.manage` and a confirmation, and is recorded.
- `trip.mark` alone gives no list of vehicles, routes or other students.
- A route notice also needs `circular.send` of feature 010, and an alert `circular.alert`.
- Operations under `/family` use the rule `guardian` of feature 007 and answer only about their own children.
- The activity history holds no licence numbers, secrets or positions.

## New refusals

| Code | Status | Meaning |
|---|---|---|
| `no_seat` | 409 | The vehicle is full |
| `overlaps` | 409 | The student already rides in that direction on those days |
| `trip_closed` | 409 | A correction needs a reason |
| `no_amount` | 409 | Set the amount of the stop for the year first |
| `in_use` | 409 | It is used by an allocation or trip and cannot be removed |
