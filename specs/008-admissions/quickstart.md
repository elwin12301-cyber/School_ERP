# Validation Guide: Admissions

**Status**: Written before the build. Results will be added to `reviews/validation.md`.

Start as for the earlier features, then `npm --prefix e2e run demo`. Use only invented families and the invented provider.

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api python -m tests.load.admission_timing
```

| Scenario | Do | Expected |
|---|---|---|
| 1. Open a round | Classes 1 and 11 with seats, ages, documents, fees | Hidden until opened; only these classes offered |
| 2. Apply | On a phone, with two documents; another at the office | Number and code once; both in the list |
| 3. Check | One complete, one missing a document, one too young | Reasons shown; nothing refused by itself |
| 4. Decide | Three seats, six applicants, a draw, one offer expires | Order kept; warning beyond three |
| 5. Admit | An applicant with a sister at the school | Same guardians; one student |
| 6. Fees | Application fee online, admission fee in cash, admit | Once each; day and reports add up |
| 7. Steps | A test for class 11, then try for class 1 | Class 1 is refused |
| 8. Enquiries | Record, call back, turn into an application | Nothing typed twice |
| 9. Report and delete | Compare figures; move the date past the period | Figures match; names and files gone |

## What only people can confirm

Trial with parents and office staff; screen reader; independent security review of the public pages; lawyer's answers
in the specification; the school's accountant on applicant receipts.
