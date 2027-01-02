# Research and Decisions: Inventory and assets

**Date**: 2027-01-02

## R1. One module

- **Decision**: One module `inventory`. It uses the staff records, academics (today's date), access and audit. Nothing
  uses it. It sends no messages and charges no fees.

## R2. Balances and entries

- **Decision**: Every change is an entry that is only added. A balance row per store and item holds quantity and value,
  updated in the same transaction while the row is locked. The database refuses a quantity below zero.
- **Alternatives**: Adding up all entries each time (slow, and cannot stop two people issuing the last item).

## R3. Value of stock

- **Decision**: Average cost. A receipt adds its price; an issue takes away the average. Values are whole paise, and the
  last unit takes whatever is left, so nothing is lost to rounding.

## R4. Two levels of approval

- **Decision**: The request total is the sum of the estimated prices. Up to the school's limit one approval by a holder of
  `inventory.approve` is enough. Above it a holder of `inventory.approve_high` must also approve. The requester and the
  two approvers are three different people. The database checks the same.
- **Decision**: An order may not total more than the approved request. A dearer price needs a changed request, which is
  approved again.
- **Limit not set**: every request needs both levels.

## R5. Departments

- **Decision**: A department is the text already kept on staff records. Issues offer those texts and allow typing one.
  No new list of departments.

## R6. Assets bought

- **Decision**: An item is either consumable or an asset. Receiving an asset item creates one asset per unit at the order
  price, and does not add a stock balance.

## R7. Storekeeper role

- **Decision**: A new standard role, Storekeeper. Custom roles do not change. Teachers may raise requests.

## R8. Labels, files

- **Decision**: The Code 128 labels of feature 012 are reused. Imports take up to 5,000 rows, are checked first and saved
  only when no row has a fault. The report can be downloaded as a spreadsheet with the tools already present.

## R9. Payments

- **Decision**: The invoice and its payment are kept on the receipt: number, amount, date, method, reference. No bank
  details of suppliers, and no money moves.
