# Implementation Plan: Tenant Foundation, Login and Roles

**Branch**: `001-tenant-identity-access` (not created; no git repository yet) | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2026-12-29, including the changes from the candidate stack

**Input**: Feature specification from `/specs/001-tenant-identity-access/spec.md`

## Summary

Build the base that every later ERP module uses: customers with schools and campuses, staff login, and
roles limited to a school or campus. The backend is one FastAPI application organized into modules, with
a React web application and a PostgreSQL database shared by all customers. Customer separation is
enforced twice: by application code and by the database's row-level security.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26, build and test only (frontend)

**Primary Dependencies**: FastAPI, SQLAlchemy 2, Alembic, psycopg 3, Pydantic, argon2-cffi, pyotp,
Authlib, Pillow; React, Vite, React Router, TanStack Query, React Aria Components, i18next

**Storage**: PostgreSQL 18; file storage adapter (local disk in development, object storage in production)

**Testing**: pytest against a real PostgreSQL database, Vitest, Playwright with axe, Locust

**Target Platform**: Linux containers; current Chrome, Edge, Safari and Firefox on phones and desktops

**Project Type**: Web application

**Performance Goals**: 95% of password sign-ins within 2 seconds with 1,000 signed-in users across 100
organizations (SC-004)

**Constraints**: Access removal within 1 minute; no cross-customer access; WCAG 2.2 AA; all text
translatable

**Scale/Scope**: 37 requirements, 60 API operations, about 20 screens

Exact dependency versions will be fixed in lock files during setup. Reasons and alternatives for each
choice are in [research.md](research.md).

### Changes from the candidate stack

| Candidate | Plan | Reason |
|---|---|---|
| FastAPI, PostgreSQL, Docker | Confirmed | See R1, R3 and R5 |
| Next.js | React with Vite | Signed-in screens gain little from server rendering, and it avoids a second public server (R4) |
| Redis | Deferred | PostgreSQL is enough at this scale (R6) |
| pgvector | Deferred | No search or AI in this feature |
| Terraform | Deferred | Needs a cloud provider decision, before the first shared environment |

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | `organization_id` everywhere, forced RLS, organization taken from the session, cross-customer test of every operation |
| II. Configuration Over Hardcoding | Pass | Organization settings, translation files, adapters for email, storage and scanning. No board rules in this feature |
| III. Security and Children's Privacy | Pass | Deny by default, permission declared per operation, hashed or encrypted secrets, malware scanning, audit log. No student data collected |
| IV. Governed AI | Not applicable | No AI in this feature |
| V. Financial and Academic Record Integrity | Not applicable | No financial or academic records |
| VI. Modular Monolith First | Pass | One backend; module boundaries checked automatically |
| VII. Evidence Over Assumption | Pass | Sources dated, unverified points marked, legal review listed |
| VIII. Specification Before Code | Pass | Spec approved 2026-12-29; code waits for approval of this plan |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations. Production release has additional gates listed under Release gates.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> P[Reverse proxy]
  P --> W[React static files]
  P --> A[FastAPI application]
  A --> D[(PostgreSQL 18)]
  J[Worker, same codebase] --> D
  J --> M[Email service]
  A --> G[Google sign-in]
  A --> C[ClamAV]
  A --> F[File storage]
  A --> H[Pwned Passwords]
```

The browser reaches the web application and API through one address, so the session cookie stays on that
address. The API and worker share code but run as separate processes. If Google, Pwned Passwords, email
or ClamAV is down, password sign-in still works. Uploads are refused while scanning is unavailable.

### How a request is checked

1. Look up the session by the hash of its cookie, then set its organization for this transaction.
2. Refuse and audit the request if the web address belongs to a different organization.
3. Refuse suspended organizations, inactive users and incomplete sign-ins.
4. Load current permissions from the database and compare them with the operation's declaration.
5. Filter by school and campus in application code. RLS independently limits rows to the organization.

RLS separates **organizations** only. School and campus limits depend on application code, so every
operation needs out-of-scope tests as well.

### Module boundaries

| Module | Owns | Offers other modules |
|---|---|---|
| organizations | Organizations, schools, campuses | Status and hierarchy lookups |
| access | Permissions, roles, assignments | Permission and scope checks |
| identity | Users, credentials, sessions, tokens | Current user; invite user; end sessions |
| audit | Audit events | Record and search events |
| platform_admin | No tables | Onboarding and suspension, using the modules above |

Modules call each other's published interfaces and never query each other's tables. Onboarding uses one
database transaction passed through those interfaces, so it either completes or leaves nothing.

## Project Structure

### Documentation (this feature)

```text
specs/001-tenant-identity-access/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── openapi.yaml
│   └── permissions.md
├── checklists/requirements.md
└── tasks.md               # created next by /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── src/erp/
│   ├── main.py            # API entry point
│   ├── worker.py          # background job entry point
│   ├── cli.py             # creates, deactivates and resets platform administrators
│   ├── core/              # settings, database, tenant context, jobs, errors
│   ├── adapters/          # email, file storage, malware scan, Google, password check
│   └── modules/
│       ├── organizations/
│       ├── access/
│       ├── identity/
│       ├── audit/
│       └── platform_admin/
├── migrations/
├── locales/               # email text
└── tests/
    ├── unit/
    ├── integration/
    ├── contract/
    ├── isolation/
    └── load/
frontend/
├── src/
│   ├── api/               # generated from openapi.yaml
│   ├── components/
│   ├── features/          # sign-in, account, users, roles, schools, audit, platform
│   └── locales/
└── tests/
e2e/                       # Playwright journeys
infra/                     # proxy and database setup
compose.yaml
```

**Structure Decision**: Separate `backend` and `frontend` in one repository. Each backend module contains
its own routes, logic, tables and public interface. An import check fails the build if a module reaches
into another's internals.

## Testing approach

| Risk | Test |
|---|---|
| Cross-customer leak | Run every OpenAPI operation as customer A against B's identifiers. A new operation without a case fails the build |
| Table added without protection | Inspect the database: every table with `organization_id` must force RLS and use organization-aware foreign keys |
| Tenant context left on a pooled connection | Alternate customers over one connection, including after errors |
| Wrong school or campus | Run scoped operations against another school and campus |
| Undeclared permission | Compare all routes with the contract |
| Privilege escalation | Attempt self-assignment, wider roles, and resets of higher-privileged users |
| Two administrators removed at once | Run both removals concurrently; one must fail |
| Login attacks | Lockout, unknown users, reused codes and links, wrong `Origin`, altered Google state |
| Lost or altered audit history | Trigger every FR-033 action; attempt changes as the application role |
| Partial onboarding | Force a failure at each step and confirm nothing remains |
| Accessibility and language | axe, keyboard journeys, a phone-size screen, right-to-left and long-text checks, plus manual review |
| Slow sign-in | Locust with 1,000 sessions across 100 organizations |

SC-001, SC-002 and SC-007 measure people, so they need a small usability trial with school staff.

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Local environment, database roles, tenant protection and audit recording | 2, 8 |
| 2 | Onboarding, invitations, password login and administrator MFA | 1, 3, 6 |
| 3 | Schools, campuses, users and roles | 1, 4 |
| 4 | Session controls and suspension | 6, 7 |
| 5 | Google sign-in | 5 |
| 6 | Audit search, accessibility, load and security testing | 8 |

Steps 1 to 3 give the first usable version, tested with invented data only. Mandatory administrator MFA
is brought forward to step 2 because Story 1 needs it.

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| Error in our own login code | Medium | High | Maintained libraries, attack tests, independent review |
| School or campus check omitted | Medium | High | Shared scope check and automatic out-of-scope tests |
| Restoring one customer from a shared database is difficult | Medium | Medium | Write and rehearse a restore procedure before production |
| Schools sharing one IP address are slowed together | Medium | Medium | Count different accounts, not all failures; adjust using real data |
| Staff forget their organization's web address | High | Low | Include it in every account email |

## Release gates

Before production: cloud region, domain and email provider chosen; infrastructure code written;
independent security review completed; backup restoration rehearsed; monitoring and rollback in place;
retention periods legally reviewed.

## Complexity Tracking

No constitution violations to justify.
