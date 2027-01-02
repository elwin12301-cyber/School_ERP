# School ERP

A multi-tenant ERP for Indian schools. Eight features are in place:

| Feature | What it offers | Documents |
|---|---|---|
| 001 Tenants, sign-in and roles | Customers (tenants), schools and campuses, sign-in, two-step verification, roles, suspension, activity history | [Specification](specs/001-tenant-identity-access/spec.md), [plan](specs/001-tenant-identity-access/plan.md), [API](specs/001-tenant-identity-access/contracts/openapi.yaml), [reviews](specs/001-tenant-identity-access/reviews/) |
| 002 Academic setup | Academic years and terms, boards, classes, sections, subjects, subject combinations, teachers, and preparing the next year | [Specification](specs/002-academic-setup/spec.md), [plan](specs/002-academic-setup/plan.md), [API](specs/002-academic-setup/contracts/openapi.yaml), [reviews](specs/002-academic-setup/reviews/) |
| 003 Student records | Students, guardians, places in classes, search, import from Excel, promotion, leaving and transfer, documents, consents and houses | [Specification](specs/003-student-records/spec.md), [plan](specs/003-student-records/plan.md), [API](specs/003-student-records/contracts/openapi.yaml), [reviews](specs/003-student-records/reviews/) |
| 004 Student attendance | Marking on a phone, school days, absences, corrections, leave, monthly registers and percentages | [Specification](specs/004-student-attendance/spec.md), [plan](specs/004-student-attendance/plan.md), [API](specs/004-student-attendance/contracts/openapi.yaml), [reviews](specs/004-student-attendance/reviews/) |
| 005 Fees | Fee plans, charging, collecting with receipts, overdue fees, concessions, corrections, closing the day and reports | [Specification](specs/005-fees/spec.md), [plan](specs/005-fees/plan.md), [API](specs/005-fees/contracts/openapi.yaml), [reviews](specs/005-fees/reviews/) |
| 006 Exams and report cards | Exams and plans of each class, grades, marks, checking and publishing, report cards, corrections, remarks, timetable and result sheets | [Specification](specs/006-exams-report-cards/spec.md), [plan](specs/006-exams-report-cards/plan.md), [API](specs/006-exams-report-cards/contracts/openapi.yaml), [reviews](specs/006-exams-report-cards/reviews/) |
| 007 Parent portal and online payment | Access for parents by a printed letter, attendance, results, exams, fees and leave on a phone, online payment with Razorpay, refunds and bank transfers | [Specification](specs/007-parent-portal/spec.md), [plan](specs/007-parent-portal/plan.md), [API](specs/007-parent-portal/contracts/openapi.yaml), [reviews](specs/007-parent-portal/reviews/) |
| 008 Admissions | Enquiries, admission rounds with seats, applications from families without an account or at the office, documents, tests and interviews for higher classes, offers and waiting lists, fees, admission into student records, figures and downloads | [Specification](specs/008-admissions/spec.md), [plan](specs/008-admissions/plan.md), [API](specs/008-admissions/contracts/openapi.yaml), [reviews](specs/008-admissions/reviews/) |
| 009 Staff and payroll | Staff records and documents, leave, staff attendance, salaries with salary slips and a bank file, the last working day and letters, reports | [Specification](specs/009-staff-hr/spec.md), [plan](specs/009-staff-hr/plan.md), [API](specs/009-staff-hr/contracts/openapi.yaml), [reviews](specs/009-staff-hr/reviews/) |

Every change follows the [constitution](.specify/memory/constitution.md).

## First start

You need Docker Desktop. For tests and web development you also need Node.js 26. Run in PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose exec api erp migrate
docker compose exec api erp create-platform-admin --username you --name "Your Name" --operator "Your Name" --reason "First setup"
```

The last command prints a temporary password. Sign in with it at <http://admin.localhost:8080>, then
use "Onboard a customer". Invitation emails arrive at <http://localhost:8025>.

| Address | What it is |
|---|---|
| `http://admin.localhost:8080` | Platform administration |
| `http://{slug}.localhost:8080` | One customer's application |
| `http://localhost:8025` | Every email the system sends in development |

## Daily commands

| To do this | Run |
|---|---|
| Start or stop | `docker compose up -d`, `docker compose stop` |
| Show the latest web changes | `docker compose up -d --build proxy` |
| Install tools for web work and tests | `npm --prefix frontend ci; npm --prefix e2e ci; npm --prefix e2e run browsers` |
| Run every check | `./scripts/check.ps1` |
| Run browser journeys | `npm --prefix e2e test` |
| Run the load test | `./scripts/load-test.ps1` |
| Time the academic setup screens | `docker compose exec api python -m tests.load.academic_timing` |
| Time student search and import | `docker compose exec api python -m tests.load.student_timing` |
| Time attendance | `docker compose exec api python -m tests.load.attendance_timing` |
| Time fees | `docker compose exec api python -m tests.load.fee_timing` |
| Time exams | `docker compose exec api python -m tests.load.exam_timing` |
| Time the parent portal | `docker compose exec api python -m tests.load.portal_timing` |
| Time admissions | `docker compose exec api python -m tests.load.admission_timing` |
| Time staff and payroll | `docker compose exec api python -m tests.load.hr_timing` |
| Create a demonstration school | `npm --prefix e2e run demo` (set `DEMO` for another address) |
| Fill in the login of demonstration schools | set `ERP_DEMO_SLUGS`, `ERP_DEMO_USERNAME` and `ERP_DEMO_PASSWORD` in `.env`, then `docker compose up -d api` |
| Create a migration | `docker compose exec api alembic revision -m "what changes"` |
| Update web API types after a contract change | `npm --prefix frontend run api` |
| Read server logs | `docker compose logs -f api worker` |

If PowerShell refuses to run a script, use
`powershell -ExecutionPolicy Bypass -File scripts/check.ps1`.

The API reloads by itself when Python files change. Restart the worker after a change:
`docker compose restart worker`.

## Academic setup

Open "Academic setup" as an organization or school administrator. The screen lists the steps that are
left. Principals can assign teachers. Other staff can look, and teachers see their own classes on the
overview.

- A school has one current year. Making another year current closes it, and a closed year cannot change.
  Only an organization administrator can open it again for corrections.
- "Prepare next year" copies a year. It shows what will be copied before saving anything.
- Suggested board and class names are common names, not an official list.

### When updating a system that already has customers

Run `docker compose exec api erp migrate`. It gives the new permissions to the standard roles. Custom
roles do not change, which has two effects:

- People who have only a custom role do not see academic setup until its permissions are added to
  that role.
- Nobody can give a role that contains permissions they lack. Someone with a custom administrator role
  therefore cannot give standard roles until that role has the new permissions. An organization
  administrator can add them under Roles.

## Student records

**Do not enter real students yet.** Legal review, an independent security review and a tested backup come
first. See "Before production".

Open "Students" to add, find or load students. Classes and sections must exist in academic setup.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.
- **Principals must set up two-step verification at their next sign-in**, because they can open identity
  documents and safety notes. So must anyone whose custom role can assign teachers.
- Teachers see only the students they teach today. Teachers of an optional subject see a student after the
  subject choice is recorded.
- Start the worker again after updating, because it checks and saves import files.

## Student attendance

Open "Attendance" and set the school days first. Until then, every day counts as a school day.

- Class teachers mark their own section from the overview. Subject teachers see no attendance.
- After the time limit, only principals and administrators can change a register, with a reason.
- The percentage is for information. The system does not decide who may sit an examination. Check your board's
  own rule before relying on it.
- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Fees

**Do not record real money yet.** First, an accountant must confirm the receipt, tax questions and how long accounts
are kept, and a daily backup must have been restored successfully. See "Before production".

Open "Fees", then "Fee setup". Add the kinds of fees, the instalments and the amounts of each class. Then use "Charge a
class", which shows what will happen before anything is saved.

- **Nothing is ever deleted.** A wrong receipt or charge is cancelled by a second entry, and both stay visible.
- **A second person must approve** every concession, cancellation and refund. Each school therefore needs an
  accountant and also a principal or administrator.
- Parents can pay online once the school has connected its own payment account. See "Parent portal".
- Changing a plan never changes what was already charged. "Students to check" lists the differences.
- Late fees are only suggested. Staff add them, or give a reason for leaving them out.
- The system does not check tax or the fee limits of your state.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.
- **Accountants must set up two-step verification at their next sign-in.** So must anyone whose custom role can charge,
  collect, approve or download fees.

## Exams and report cards

Open "Exams", then "Exam setup". Add the grades, the exams of the year, and the plan of each class: what each exam is out
of, and how much it counts. A finished plan can be copied to other classes.

- Subject teachers enter and submit marks. Class teachers add grades without marks, and remarks.
- **The principal checks and publishes.** So can an organization administrator. Teachers and school
  administrators cannot publish.
- **Publishing is final.** A mistake is changed by a correction that a second person approves. Then a revised report
  card is issued, and the earlier one is kept.
- The suggested grades are examples. Enter the marks, pass marks and grades that your board and state require.
- Absent counts as 0. Exempt is left out. Grace marks and "best of" rules are not supported.
- The system does not promote or hold back anyone, and sends no messages. Parents with access see
  published results in the portal.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.
- Before the first exam, assign each subject to a teacher in academic setup. Teachers see only their own mark sheets.

## Parent portal

1. Open "Students" and write the privacy notice for families. Without it nobody gets access. Ask a lawyer to check it.
2. Open a class and choose "Portal access". Give access, then print the letters. Each letter has a code that works once,
   for seven days, and only together with the last four digits of the parent's phone number.
3. Parents open the school's address, choose "I have a letter from the school" and set their own password.

- Parents see only their own children, and only results that were published. The principal can set a later time.
- Access to fees can be turned off for one parent. Access can be withdrawn at any time and ends at once.
- A parent who forgot the password gets a new letter. The system sends no text messages.

### Online payment

**Do not take real money yet.** Razorpay has not been tried with a real test account. See the
[validation](specs/007-parent-portal/reviews/validation.md).

Each school uses its own Razorpay account, and the money goes directly to the school. An organization administrator
opens "Fees", "Online payments", "Online payment setup", enters the keys, and enters the address shown there as the webhook
on Razorpay's page. Then turn on "Families can pay online".

- Only Razorpay's own answer enters a payment. A parent's screen or a message alone is never enough.
- Money paid online goes back only through Razorpay, after a second person has approved it.
- Every night the transfers to the bank are compared with the accounts. Look at "Differences" each morning.
- On a development system, "Invented provider" plays through payments without any money. Production does not offer it.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Admissions

Open "Admissions", then "Admission setup". Turn admissions on, add a round with its classes and seats, write the privacy
notice and open the round. Families then apply at the school's address followed by `/admissions`.

- A family needs no account. It gets an application number and a secret code. The office can give a new code.
- **Classes 1 to 8 have no test or interview**, and no school can turn one on.
- The system checks age, previous class and documents, and only shows the result. A person decides. Who may be offered
  a place can be drawn by lot.
- A person with the right to admit turns an accepted applicant into a student, without typing again.
- "Admission figures" shows seats and applications by class, and where families came from. A download asks the person
  to confirm who they are.
- Details and files of applicants who were not admitted, and of closed enquiries, are deleted after the period the
  school sets (12 months unless changed, at most 24). The number, class and dates stay.
- Fees online use the school's payment account. See "Online payment": **do not take real money yet.**
- The system sends no messages to families. They see the news when they open their application.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Staff and payroll

Open "Staff records", then "Staff settings", and turn staff records on. Add each person, with their sign-in account if
they have one. Set the kinds of leave, then record attendance and close each month.

- A staff member sees "My record": their details, leave, attendance and salary slips.
- Under "Payroll" the accountant sets the parts of a salary, the rates and each salary, and prepares a month. **Another
  person approves it, and nobody approves a month in which they are paid.** An approved month cannot change.
- **The system does not know the legal rates.** The school enters the provident fund, state insurance and professional
  tax rates that its accountant has checked. Income tax is typed in. Compare a month with the present payroll before
  relying on it.
- A last working day ends sign-in and roles on the day after. The worker must be running.
- Recruitment and performance reviews are not included.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Communication

Open "Circulars", then "Communication settings", and turn communication on for the school.

- Teachers write to their own sections. **A notice to the whole school, a campus or all staff needs a second person's
  approval.** Emergency alerts need their own permission and go at once.
- Families see "School news" in the portal and write with their child's teachers under "Messages". Neither side sees a
  phone number or email address. A leader may open a conversation only with a reason, which is recorded.
- Automatic notices (absence, results, fees, leave, admission) are off until the school turns each one on. Outside the
  portal they only say that there is news.
- Email goes through the server's own mail settings. **No real SMS or WhatsApp provider is connected.** The invented
  one is for testing and is not offered in production. In India the sender and each SMS text must be registered first.
- The worker must be running, or nothing is sent.

### When updating a system that already has customers

- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Transport

Add an optional fee head such as "Transport" under Fees, then open "Transport setup", turn transport on and choose it.

- Add vehicles and crew, then routes with their stops. Set the amount of each stop for the year: it is charged for each
  fee instalment still to come, once. A student pays the dearer of their two stops, or the school's share for one way.
- **Ending or changing a student's transport asks for the later charges to be taken back; a second person approves.**
  Afterwards "Charge what is missing" charges the new amount.
- **At the start of a new year**, set the stop amounts and press "Charge what is missing": nothing is charged by itself.
- Crew need a sign-in account (Teacher or Other staff) to mark boarding on a phone, and see only their routes that day.
  Closing a trip tells families about a child who did not board, if the school turned that notice on in Communication.
- **No real tracking service is connected**, and there is no live view: only the last place a device reported, for staff.
- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Library

Add an optional fee head such as "Library" under Fees, then open "Library setup", turn the library on, choose it and set
how many books students and staff may take, for how long, and the daily fine.

- Add titles and their copies in the catalogue, or import them from a spreadsheet. Labels with bar codes can be printed.
  A scanner that types like a keyboard can be used at the desk; none was tried with a real device.
- The librarian lends and returns at the "Library desk". A returned book that someone reserved is kept aside for them.
- Students' fines are charged through fees when the chosen fee head and a current year exist; otherwise they stay open.
  Staff fines are recorded, then marked paid or waived with a second person's approval. Salary is not touched.
- Parents search, reserve for their own children and see loans. Staff see their own under "My library".
- Digital items are files or links. **The school confirms that it may share each one.**
- `erp migrate` gives the new permissions to the standard roles. Custom roles do not change.

## Platform administrator accounts

These commands need access to the server. Each requires the operator's name and a reason, which are
kept in the activity history.

```powershell
docker compose exec api erp reset-platform-admin-mfa --username NAME --operator "YOU" --reason "WHY"
docker compose exec api erp deactivate-platform-admin --username NAME --operator "YOU" --reason "WHY"
```

## Google sign-in

Create an OAuth client in Google Cloud with the redirect address
`http://localhost:8080/api/v1/auth/google/callback`. Put its ID and secret in `.env`, then run
`docker compose up -d`. Without them, the Google buttons stay hidden.

## Where things are

| Folder | Contents |
|---|---|
| `backend/src/erp/modules` | Business modules. Each offers `public.py` to the others; `lint-imports` enforces it |
| `backend/src/erp/core` | Shared rules: request checks, organization context, jobs, errors |
| `backend/tests/isolation` | Proof that customers, schools and campuses stay separate |
| `frontend/src/features` | Screens, one folder per area |
| `frontend/src/locales` | All visible text. A new `<language>/common.json` adds a language |
| `e2e` | Browser journeys and accessibility checks |

A new API operation must declare `x-permission`, appear in `openapi.yaml`, and have a case in
`backend/tests/isolation/test_all_operations.py`. The tests fail otherwise.

## Before production

The settings here are for one computer. Production needs HTTPS, `ERP_ENVIRONMENT=production`, new
passwords and encryption keys, a real mail server, backups, and an independent security review. It
refuses to start with the example key, without HTTPS, or without `ERP_SMTP_TLS=true`.

Each API process opens up to `ERP_DB_POOL_SIZE` + 5 database connections, plus 5 for platform
administration. Keep the total for all processes below PostgreSQL's `max_connections` (100 by
default). The load test uses 8 processes with a pool of 5.

## Problems

| Sign | Cause and fix |
|---|---|
| "No organization at this address" | The part before `.localhost` is not a customer's web address |
| A `.localhost` address does not open | Use a current Chrome, Edge or Firefox |
| Logo upload says files cannot be checked | ClamAV needs a few minutes at first start: `docker compose ps clamav` |
| "This request came from another address" | The browser address must match `ERP_PUBLIC_SCHEME` and `ERP_BASE_HOST` |
| Code from the phone is refused | Each code works once, and the clocks must agree. Wait for the next code |
| Port already in use | Another program uses 8080, 8025, 54329 or 33109. Change the port in `compose.yaml` |
| Start again with an empty system | `docker compose down -v` deletes **all** local data, including virus definitions |
