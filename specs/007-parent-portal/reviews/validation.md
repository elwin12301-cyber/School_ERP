# Validation: Parent Portal and Online Payment

**Date**: 2027-01-01 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop. Invented families and the invented payment provider only.

**Result**: every automatic check passes. **Razorpay itself was never used**, and no parent or accountant has tried the feature yet.

| Check | Result |
|---|---|
| `scripts/check.ps1` | All checks passed: 804 server tests, 10 web tests, style, types, module boundaries, migrations, packages and secrets |
| `npm --prefix e2e test` | 77 passed, 7 skipped (keyboard tests, which run only at desktop size), 2 ran out of time. Both were the academic screens, while other tests used the same computer. With more time allowed, both passed on their own in 34 seconds |
| Isolation tests | Cover every operation of all seven features, for other customers, other schools, guardians and platform administrators |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Give access | Yes | Yes |
| 2. See the child | Yes, also at phone size | Yes, compared with what staff see |
| 3. Fees | Yes. Turning fees off: no | Yes, including fees turned off |
| 4. Pay | Yes: cancelled, failed, without an answer, paid, and paid in part | Yes, including a closed page, the office at the same time, and random orders of events |
| 5. Connect and compare | Yes, with wrong keys and one unknown line | Yes, including missing lines and other amounts |
| 6. Leave | Yes, accepted | Yes, also refused |
| 7. Refund | Yes, with a second person | Yes, including refusals, lost answers and chargebacks |
| 8. Who uses it | Yes | Yes |

## Found by the full run, and repaired

- A cash refund of money that was paid online could be asked for. It was refused only when the second person approved it, so no
  money could leave. Now it is refused at once.
- Three tests were wrong, not the product: the stand-in user of the ledger tests, a privacy notice that was already read, and a
  count of operations.
- The secret scan reported two sample order and payment numbers. They are not keys, and are now allowed by exact value.

## Not tried: Razorpay (task T045)

The adapter was written from Razorpay's documentation and tested with invented answers in the same form. Before any school
takes money, these must be tried with a free test account of the project owner:

- A payment, a failed payment, a refund and a transfer, by UPI and by card.
- Whether Razorpay's page opens without the parent's phone number and email address, which we do not send.
- Whether the browser is led over another address on the way, which our rule for the payment page would block.
- The signed messages. They need an address that the internet can reach.

## Speed

1,000 invented guardians, in a school with 5,000 students, each opened eight pages, and every fourth saved the report card as a
PDF file. Eight were served at any moment. Measured inside the server, without network and browser, and with the test
program on the same processor. Run `python -m tests.load.portal_timing` to repeat it.

| Measured | Usual | 95% within |
|---|---|---|
| The list of children | 0.37 s | 0.66 s |
| Overview of a child | 0.81 s | 1.02 s |
| Attendance | 0.52 s | 0.68 s |
| Results | 0.34 s | 0.45 s |
| A report card | 0.33 s | 0.42 s |
| Exams | 0.45 s | 0.60 s |
| Fees | 0.45 s | 0.57 s |
| Leave | 0.33 s | 0.42 s |
| Report card as PDF | 0.56 s | 1.32 s |

- SC-007 is met on the server: 8,250 requests took 8 minutes, and 95% of all answers came within 0.84 seconds.
- Two slow places were found and repaired: attendance read the registers of the whole school, and PDF files took 11 seconds
  because they were made in the same process as the pages.
- SC-009 (a receipt within a minute) holds with the invented provider. With Razorpay it was not measured.

## What only people can confirm

- Everything in the [guide](../quickstart.md) under this heading, and the release gates of features 001, 003 and 005.
- SC-001 and SC-002: how long a school and a parent need for the first steps.
