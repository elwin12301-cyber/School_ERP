# Validation Guide: Parent Portal and Online Payment

**Status**: Written before the build. Results will be added to `reviews/validation.md`.

## Prerequisites and start

```powershell
docker compose up -d --build
docker compose exec api erp migrate
```

Use the demonstration school (`npm --prefix e2e run demo`). You need an administrator, a class teacher, a principal, an
accountant, and a child with two guardians, a brother or sister, fees and published results. **Use only invented families and
the invented provider or Razorpay's test mode. Never real money.**

## Automated checks

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api python -m tests.load.portal_timing
```

Expected: all pass. Isolation covers every operation in the [API contract](contracts/openapi.yaml).

## Scenarios

### 1. Give access (Story 1)

Write the privacy notice. Give the mother access to both children, print the letter and open it in another browser. Try it
again, and with wrong digits. Withdraw one child.

Expected: the letter works once. The child disappears from the mother's phone within a minute. The father sees nothing.

### 2. See the child (Story 2)

On a phone, compare attendance, a report card and the exam timetable with the staff screens. Publish another exam with
release tomorrow. Change the child's number in the address to another child.

Expected: figures agree. Nothing shows that the later exam has results. The other child is "not found".

### 3. Fees (Story 3)

Compare dues and a receipt with the accountant's screen. Turn fees off for the father and sign in as the father.

Expected: figures agree. The father sees everything except fees.

### 4. Pay (Story 4)

Pay two instalments. Let one payment fail. Close the page during a third. Pay the same dues at the office while an
online payment is running.

Expected: one receipt for each confirmed payment, also after closing the page. The double payment becomes an advance.

### 5. Connect and compare (Story 5)

Enter wrong keys, then right ones. Turn payment on. Let the invented provider settle ten payments, with one missing and one
of another amount.

Expected: wrong keys are refused, and no screen shows the secret again. Exactly two differences are listed.

### 6. Leave (Story 6)

Ask for three days as the mother and accept as class teacher. Ask again and refuse.

Expected: the register shows leave for the accepted days only. The mother reads the reason.

### 7. Refund (Story 7)

Ask for a refund of the double payment as the accountant and approve it as the principal. Let the provider refuse another.

Expected: the account matches after each step. The refused money is an advance again.

### 8. Who uses it (Story 8)

Open the list of the class.

Expected: each guardian has the right state. A new letter makes the earlier one useless.

## With Razorpay's test mode

Before any school uses it, repeat scenarios 4, 5 and 7 with a free test account of the project owner. Messages from the
provider need an address that the internet can reach. Without one, the timer finds the payments instead. What was and was
not tried is written in the validation report.

## What only people can confirm

- Trial with parents on their own phones, and with a screen reader.
- Independent security review of payments and access.
- Lawyer's answer on children's data and the privacy notice.
- Each school's contract with the provider, and one small real payment and refund before opening it to families.
