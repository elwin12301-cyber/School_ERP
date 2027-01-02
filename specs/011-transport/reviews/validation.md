# Validation: Transport (feature 011)

**Date**: 2027-01-02. Invented data only.

## Results

| Check | Result |
|---|---|
| `scripts/check.ps1` (style, types, module boundaries, database matches models, tests, audits, secret scan) | All passed: 977 server tests, 10 web tests, 27 boundary contracts |
| All browser tests, desktop and phone | 89 passed, 2 failed, 7 skipped |
| The two failing files and the transport test, after fixes | 13 passed, 1 skipped |

The whole browser run was not repeated after the two fixes, and `check.ps1` was run before the second fix (the web
checks were repeated after it).

- `fees.spec.ts`: the new "Transport" menu entries also matched the test's search for a fee head. The test now looks
  only at the page content.
- `admissions.spec.ts`: Save could be pressed before the class list had arrived, and was then refused. Save now waits.

## Found in review and fixed

- A student who had left the school, whose allocation nobody had ended, stayed on trip lists and could be charged
  again. Both now skip them.

## Not done or not measured

- No real tracking provider is connected; only the invented one.
- SC-001, SC-002 and SC-005 (times to allocate, to mark 40 students and to send a notice to 50 families) were not
  measured.
- Charges for a new year are not made by themselves: the office sets the amounts and presses "Charge what is missing".
- Retention periods and the legal notes in the specification are unverified. Nothing is deleted automatically.
- The security review was done by the author of the code, not independently.
