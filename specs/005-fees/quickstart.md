# Validation Guide: Fees

**Status**: Built. Results are in [reviews/validation.md](reviews/validation.md).

## Prerequisites and start

```powershell
docker compose up -d --build
docker compose exec api erp migrate
```

Use the demonstration school (`npm --prefix e2e run demo`). You need an administrator, a principal, an accountant and a
teacher. **Use only invented students and amounts.**

## Automated checks

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api python -m tests.load.fee_timing
```

Expected: all pass. Isolation covers every operation in the [API contract](contracts/openapi.yaml).

## Scenarios

### 1. Set up (Story 1)

Add tuition for everyone, admission for new students and transport as optional. Set three instalments and the amounts of
two classes. Copy the plan to next year with 10% more, rounded to 10 rupees.

Expected: each class shows its total. The copy is shown before saving.

### 2. Charge (Story 2)

1. Preview a class, then charge it. Charge it again.
2. Choose transport for one student and charge again.

Expected: the second time charges nobody. Then only the one student gets transport.

### 3. Collect (Story 3)

1. As the accountant, collect part of an instalment in cash, then the rest by cheque.
2. Collect for a brother and sister together, with more than they owe.
3. Turn the connection off while saving, and save again. Print a receipt twice.

Expected: receipt numbers follow each other. The extra money shows as an advance. Step 3 makes one receipt, and the
second print says "Copy".

### 4. Who owes (Story 4)

Open an account and check each balance by hand. Open the overdue list and record a call. Look for fees as the teacher.

Expected: the numbers agree. The teacher finds nothing about fees.

### 5. Concessions (Story 5)

As the accountant, ask for 50% off tuition for one student. Try to approve it. Approve it as the principal.

Expected: the accountant cannot approve. After approval the balance falls, and both the full amount and the concession
are visible.

### 6. Corrections (Story 6)

Ask to reverse a receipt, and approve it as another person. Record a returned cheque. Ask for a refund larger than the
advance.

Expected: all entries stay visible, the cancelled number is not used again, and the refund is refused.

### 7. Closing and reports (Story 7)

Close the accountant's day with 100 rupees too little. Collect again. Compare the report with the receipts.

Expected: a note is required. Nothing more can be collected that day by the same person. The totals agree.

### 8. Late fees (Story 8)

Set 50 rupees after 10 days, and open accounts that are 10 and 11 days late.

Expected: only the second suggests a late fee, and it is charged only when collected.

## Measured by people

SC-001 and SC-002 need a trial with an accountant and invented data.
