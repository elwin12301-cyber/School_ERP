# Validation: Library (feature 012)

**Date**: 2027-01-02. Invented data only.

## Results

| Check | Result |
|---|---|
| `scripts/check.ps1` (style, types, module boundaries, database matches models, tests, audits, secret scan) | All passed: 994 server tests, 12 web tests, 30 boundary contracts |
| Library server tests, after the report date fix | 17 passed |
| All browser tests, desktop and phone | 93 passed, 7 skipped |

The report date fix was made while `check.ps1` was running; the library tests and the whole browser run were done
after it.

## Found and fixed

- Choosing the fee head of one feature cleared another feature's choice. `fees/managed.py` now handles each on its own.
- The library report counted overdue books by the server's date instead of the school's.
- The principal, who approves waived staff fines, was refused the list of fines. Now covered by a test.
- The library's lists used a style that did not exist and showed as cramped bullet lists.

The last two were found from screenshots after the runs above. The 17 library tests and 3 contract tests passed
after them; the browser tests were run again with the new theme.

## Not done or not measured

- Bar code labels and scanning were not tried with a physical printer or scanner.
- The performance criteria SC-001 and SC-002 were not measured.
- A student's fine stays "open" when no fee head is chosen or there is no current year.
- A reservation for a title whose last copy is then reported lost stays waiting until someone cancels it.
- No legal research was done. Retention periods are unverified, and the school confirms its right to share each
  digital item.
- The security review was done by the author of the code, not independently.
