# Research: Tenant Foundation, Login and Roles

**Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

Sources were checked on 2026-12-29 through web search results; the full pages were not all read.
Statements marked **unverified** are engineering judgement or need confirmation.

## R1. Tenancy model

**Decision**: One shared database. Every customer-owned table has `organization_id`, enforced by both
application code and PostgreSQL row-level security (RLS).

| | Shared tables with tenant ID | Schema per tenant | Database per tenant |
|---|---|---|---|
| Isolation | Good only if enforced by the database as well as code | Better, but a wrong schema setting still leaks | Strongest |
| Cost at small scale | Lowest | Low | Highest |
| Migrations | Run once | Run once per customer | Run once per customer, across databases |
| Restore one customer | Hard; needs a selective restore | Moderate | Easy |
| Many small schools | Good fit | Catalogue and migrations grow with customers | Connections and operations grow with customers |
| One very large customer | Can affect others | Can affect others | Isolated |

**Rationale**: Many small schools at low cost is the expected case. RLS covers the main weakness, a
forgotten filter in code. Because every row carries its organization, a customer that contractually
requires a dedicated database can later be moved to a separate deployment.

**Accepted drawbacks**: Restoring one customer needs a tested procedure before production. A heavy
customer can slow others, so usage must be monitored.

## R2. Making row-level security effective

**Decision**:

- The application connects as a role that neither owns tables nor has `BYPASSRLS`. Tables also use
  `FORCE ROW LEVEL SECURITY`.
- The organization is set for the current transaction only, so a pooled connection cannot carry it to
  the next request. With no organization set, no rows are visible.
- Foreign keys between customer tables include `organization_id`.

**Rationale**: PostgreSQL normally exempts table owners from RLS, and superusers and `BYPASSRLS` roles
always bypass it. If RLS is enabled and no policy exists, access is denied
([PostgreSQL documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)). Foreign key
checks also bypass RLS, so a key without the organization could reference another customer's row.
This last point is from prior knowledge of the same documentation and will be proven by a test.

**Alternatives considered**: Application filters alone, rejected because one omission leaks data.

## R3. Backend

**Decision**: Python 3.14, FastAPI, SQLAlchemy 2, Alembic, psycopg 3 and Pydantic. Database access is
synchronous.

**Rationale**: FastAPI generates the API description that Principle VI requires, validates input, and
suits the later AI features. FastAPI has supported Python 3.14 since 0.118.3, and the newest release
found was 0.163.0 ([release notes](https://fastapi.tiangolo.com/release-notes/)). Synchronous access is
simpler to reason about for transaction-scoped tenancy.

| Alternative | Why not chosen |
|---|---|
| Django | The strongest alternative. It includes login, forms and an admin site, but its user model and admin need heavy changes for per-organization accounts and scoped roles |
| NestJS (TypeScript) | One language throughout, but a weaker fit for later AI and document work |
| Hosted identity service or Keycloak | Less login code to own. Rejected for now because of cost or another system to operate, and because per-organization accounts, admin resets and audit rules would still need custom work. Reconsider if customers ask for SAML |

**Accepted drawback**: FastAPI has no complete login system, so this feature must build one. Password
hashing, TOTP and OpenID Connect use maintained libraries (argon2-cffi, pyotp, Authlib), never our own
cryptography. An independent security review is required before production.

## R4. Frontend

**Decision**: React with TypeScript, built with Vite as a static application. **This changes the
candidate stack, which named Next.js.**

**Rationale**: Every screen in this feature is a form or a signed-in dashboard, so server rendering
brings little benefit. A static build needs no Node.js server in production and keeps sessions and
permissions in one place, the backend. Self-hosted Next.js would add a public server to patch: its
2026 advisories include issues specific to self-hosting
([November](https://nextjs.org/blog/november-2026-security-release),
[October](https://nextjs.org/blog/nextjs-security-update-october-14-2026)).

**Alternatives considered**: Next.js 16, the current Active LTS
([support policy](https://nextjs.org/support-policy)). It is better for public, search-indexed pages.
If those are needed, such as an admissions site, they can be a separate small application.

**Supporting choices**: React Router; TanStack Query; React Aria Components for accessible controls and
right-to-left support; i18next for translations; an API client generated from the OpenAPI contract.

## R5. Database version

**Decision**: PostgreSQL 18, latest minor release.

**Rationale**: PostgreSQL 19 was released on 2026-11-19 and is too new to be worth the risk. An 18.7
release exists ([release notes](https://www.postgresql.org/docs/release/18.7/)). pgvector is not
installed until a feature needs it. Availability of version 18 must be confirmed when a cloud provider
is chosen.

## R6. Redis

**Decision**: Do not use Redis in this feature. Sessions, attempt counters and background jobs use
PostgreSQL.

**Rationale**: The target is 1,000 signed-in users. PostgreSQL makes ending a session immediate and lets
a job be queued in the same transaction as the change that caused it. It also leaves one fewer store
in which customers' data must be kept apart.

**Revisit when**: load tests miss SC-004, or a later feature needs caching or live updates.

## R7. Web addresses and Google sign-in

**Decision**:

- Each organization uses `{slug}.{platform domain}`. Platform staff use `admin.{platform domain}`.
- Google returns to one fixed address, `auth.{platform domain}`. The user is then sent to their
  organization's address with a single-use code valid for 60 seconds, bound to the browser that began.
- The link stores Google's `sub` identifier, not the email address. Domain limits use Google's hosted
  domain claim (`hd`), not the text of the email address.

**Rationale**: Google redirect addresses must match exactly and cannot contain wildcards
([web server guide](https://developers.google.com/identity/protocols/oauth2/web-server)). `sub` is unique
and never reused, whereas the email address can change
([OpenID Connect guide](https://developers.google.com/identity/openid-connect/openid-connect)).

**Alternatives considered**: Registering an address for each customer, rejected as a manual onboarding
step.

## R8. Sessions

**Decision**: A random token in a secure, HTTP-only cookie limited to the exact host. Only its hash is
stored. The session and permissions are read from the database on every request.

**Rationale**: Access must end within 1 minute, and this does so on the next request. Customer
subdomains count as the same site to browsers, so `SameSite` alone does not stop one customer's address
from sending requests to another. Every change request must therefore also have an exact `Origin` match.

**Alternatives considered**: Self-contained tokens (JWT) with refresh rotation, as the brief suggests.
Rejected for the browser because they remain valid until expiry unless a server check is added. They
can be considered for a future mobile app.

## R9. Passwords, MFA and guessing limits

**Decision**:

- Argon2id with at least 19 MiB memory, 2 iterations and parallelism 1, tuned on the target server
  ([OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)).
- New passwords are checked with the free Pwned Passwords service, which receives only the first 5
  characters of a hash ([API](https://haveibeenpwned.com/API/v3)). If it is unavailable, a bundled list
  of common passwords is used. Its rate limits are unverified.
- MFA uses standard 6-digit authenticator codes. Each code works once. Secrets are encrypted with a key
  held outside the database. Ten recovery codes are issued and stored as hashes.
- An account is blocked for 15 minutes after 5 failures in 15 minutes. Unknown usernames behave the
  same way.
- An IP address is slowed only after failures against 10 different accounts in 15 minutes, because
  a whole school may share one address. This threshold is a starting value.

**Accepted drawback**: Someone can deliberately block a known username for 15 minutes.

## R10. Background work and email

**Decision**: A PostgreSQL job table read by a worker process from the same codebase. Email goes through
an adapter; development uses a local mail catcher. The worker creates invitation and reset tokens when
it sends the message, so raw tokens are never stored in the job.

**Alternatives considered**: Celery with Redis, rejected with R6. The production email provider is an
open choice that affects configuration only.

## R11. Logo uploads

**Decision**: Accept PNG, JPEG or WebP up to 1 MB, scan with ClamAV, then re-encode. SVG is refused
because it can contain scripts. Storage uses an adapter: local disk in development and cloud object
storage in production.

**Rationale**: Principle III requires malware scanning for every upload, and later features need it too.

## R12. Data protection

Rule 8(3) of the Digital Personal Data Protection Rules 2025 is reported to require personal data,
traffic data and processing logs to be kept for at least one year. It belongs to the group of rules
starting 18 months after publication in November 2025, so about May 2027
([Bar and Bench](https://www.barandbench.com/law-firms/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025),
[government PDF](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf)).

**Design effect**: The proposed 1-year sign-in history is consistent with that reported minimum.
Retention stays configurable. This is not a compliance claim; **legal review is still required**.

## Open choices that do not block implementation

| Choice | Needed by |
|---|---|
| Cloud provider and Indian hosting region | Before the first shared test environment |
| Platform domain name | Before the first shared test environment |
| Production email provider | Before real invitations are sent |
| Legal review of retention periods | Before production |
