# Security Review: Staff and Human Resources

**Date**: 2027-01-02 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in the program. This is a self-review. It does not replace the
independent review that the constitution requires. This feature holds salaries, bank accounts and identity numbers.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| One customer, school or campus reaches another's | The same rules as every other feature, and rules in the database | `backend/tests/isolation` |
| A person reads another's salary or documents | Own pages answer only for the signed-in person. Salaries need a payroll permission, documents their own permission | `test_hr_payroll.py`, isolation tests |
| Identity numbers or bank accounts are read from the database | Stored encrypted. Showing them needs a fresh confirmation and is recorded | `test_hr_payroll.py` |
| One person pays themselves | The preparer cannot approve. Nobody approves a month in which they are paid, or records their own salary or advance | `test_hr_payroll.py` |
| An approved month is changed | Refused by the program and by a rule of the database | `test_hr_tables.py` |
| What was recorded is rewritten | Leave entries, salaries, rates, closed months and letters can only be added | `test_hr_tables.py` |
| A person who left keeps access | Account, sessions, roles and teaching end the day after | `test_hr_leaving.py` |
| Office staff disable a leader's account through a last day | Only for an account whose roles the person's own reach. Never one's own | `test_nobody_ends_themselves_or_someone_who_reaches_further` |
| A list is taken away unnoticed | Separate permissions, and an event in the history | `test_hr_reports.py` |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data and money | Include this feature in the review already required |
| 2 | The rates and the calculation were not checked by an accountant | Blocks real salaries | Compare one month with the present payroll |
| 3 | The notice to staff and how long records are kept need a lawyer. Nothing is deleted yet after the proposed periods | Blocks real data | Ask before the first school |
| 4 | Access ends only while the worker runs | Medium | Monitor the worker in production |
| 5 | An account kept because it is the last administrator's is only written to the log | Low | Refused already when the day is set |
| 6 | Reasons that staff write by hand stay in the activity history | Medium | Tell staff not to write private details |
