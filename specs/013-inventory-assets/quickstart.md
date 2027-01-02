# Validation Guide: Inventory and assets

Prerequisites and commands are those of the [README](../../README.md). Use invented people and things only.

| Scenario | Do | Expected |
|---|---|---|
| 1. Stock | Turn on; add a store and an item; give an opening quantity; issue some to a teacher; try to issue too much | Balance falls; too much is refused |
| 2. Buying | Raise a request above the limit; approve as principal, then as administrator; order; receive part; record and pay the invoice | Own approval refused; only the received part enters stock |
| 3. Assets | Receive a projector; give it to a teacher; move it; print its label | A number, a history and a label |
| 4. Disposal | Report a fault, record the repair, ask to dispose, approve as another person | Gone from use, history kept |
| 5. Checks | Count one item short; scan all assets but one; open the report | Difference waits for approval; one asset missing |

## What only people can confirm

- The storekeeper: that issuing is quick and printed labels read with their scanner.
- The auditor: what purchase and disposal records the school must keep, and for how long.
