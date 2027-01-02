# Implementation Plan: Communication

**Branch**: `feature/communication` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the project owner on 2027-01-02

**Input**: Feature specification from `/specs/010-communication/spec.md`

## Summary

Add one backend module, `communication`, for circulars, emergency alerts, automatic notices, conversations between
guardians and teachers, and delivery records. Earlier modules only report that something happened. Each delivery is its
own background job that is never repeated once the provider has been asked. Email and the portal are connected; SMS and
WhatsApp are adapters with an invented provider.

## Technical Context

**Language/Version**: Python 3.14 (backend); TypeScript on Node.js 26 (frontend). Unchanged

**Primary Dependencies**: As before. No new packages

**Storage**: PostgreSQL 18, existing file storage. Provider secrets encrypted with the server's key

**Testing**: pytest against PostgreSQL, Vitest, Playwright with axe. Invented people and the invented provider only

**Target Platform**: Linux containers; current browsers, family and staff screens for phones first

**Project Type**: Web application

**Performance Goals**: 95% of emails to 2,000 guardians within 10 minutes, of an alert within 2 minutes (SC-002);
screens within 2 seconds

**Constraints**: No message twice; no marks or money outside the portal; off until a school turns it on; WCAG 2.2 AA;
all text translatable

**Scale/Scope**: 23 requirements, 11 new tables, 43 API operations, 6 permissions, about 10 screens

There are no unresolved clarifications. Decisions and alternatives are in [research.md](research.md).

## Constitution Check

*GATE: checked before research and again after design.*

| Principle | Result | How the design complies |
|---|---|---|
| I. Tenant Isolation | Pass | Forced row security on every table; jobs run inside their organization; the recipient is taken from the session |
| II. Configuration Over Hardcoding | Pass | Rules, wording, times and ways are the school's settings; providers behind adapters |
| III. Security and Privacy | Pass | No private facts outside the portal, secrets encrypted, consent kept, conversations opened only with a reason |
| IV. Governed AI | Pass | No AI |
| V. Record Integrity | Pass | Sent circulars and messages cannot be changed, enforced by the database |
| VI. Modular Monolith First | Pass | One new module using published interfaces |
| VII. Evidence Over Assumption | Pass | Rules about SMS, WhatsApp and children's data are marked unverified |
| VIII. Specification Before Code | Pass | Code waits for approval of this plan and the task list |
| IX. Risk-Based Testing | Pass | See Testing approach |

**After design**: Pass, no violations.

## Architecture

```mermaid
flowchart LR
  AT[attendance] --> EV[core events]
  EX[exams] --> EV
  AD[admissions] --> EV
  EV --> CO[communication]
  CO --> ST[students]
  CO --> PO[portal]
  CO --> FE[fees]
  CO --> AC[academics]
  CO --> AX[access]
  CO --> Q[job queue]
  Q --> W[worker] --> P[email, SMS and WhatsApp adapters]
```

A change that causes a notice and the job for it are saved together. The worker turns an event into recipients and
deliveries, and sends each delivery. A provider that is down delays messages and nothing else.

### Changes to earlier features

| Part | Change |
|---|---|
| core | `events.py`: report that something happened |
| attendance, exams, admissions, leave answers | Report it. `public.py` answers whether it is still so at sending time |
| students | `public.py` lists the guardians of sections and students with their contacts and language |
| portal | `public.py` says which guardians have access to which child |
| fees | `public.py` lists what falls due and what is overdue |
| academics | `public.py` says who teaches a student |
| adapters | Email takes a written subject and text; new `messaging/` with a base and an invented provider |
| access, audit | Six permissions and their roles; new actions |

## Project Structure

```text
specs/010-communication/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/{openapi.yaml,permissions.md}
└── tasks.md               # created next by /speckit-tasks
backend/
├── migrations/versions/   # 0032_communication.py, 0033_communication_permissions.py
├── src/erp/core/events.py
├── src/erp/adapters/messaging/
└── src/erp/modules/communication/
    ├── models.py, schemas.py
    ├── reach.py           # who may send to whom, and who may read
    ├── circulars.py       # write, approve, send, withdraw
    ├── audience.py        # who receives
    ├── delivery.py        # jobs, preferences, quiet hours, limits
    ├── automatic.py       # events and rules
    ├── threads.py         # conversations
    └── routes_*.py
frontend/src/features/communication/
e2e/tests/communication.spec.ts
```

**Structure Decision**: Extend the existing projects. `reach.py` and `delivery.py` are each the only place for their
risk: who reads something, and what leaves the system.

### Screens

| For | Screens |
|---|---|
| Families | School news with answers; messages with teachers; what I receive |
| Any staff member | My notices; what I receive |
| Teachers | Write to a section; messages with guardians |
| Office and leaders | Circulars, approval, alert; who was reached; conversations with a reason |
| Setup | Ways and quiet hours; automatic notices |

## Testing approach

| Risk | Test |
|---|---|
| The wrong family reads | Every operation by another guardian, teacher, campus and organization (SC-003) |
| Sent twice or lost | A provider that fails, is slow, or stops in the middle; the same event twice (SC-005) |
| A false alert | Without permission, without confirmation (SC-004) |
| Private facts outside | Every automatic email and message checked for amounts, marks and other names |
| Wrong at sending time | A mark corrected, a child moved, access withdrawn, before the job runs |
| A circular changed after sending | Through the program and by direct statements on the database |
| Earlier features break | All tests of features 001 to 009 still pass |
| Speed and accessibility | 2,000 guardians; axe and phone journeys |

## Delivery order

| Step | Result | Stories |
|---|---|---|
| 1 | Tables, permissions, settings, circulars to portal with approval | 1 |
| 2 | Delivery by email, preferences, records | 1, 5 |
| 3 | Emergency alerts | 2 |
| 4 | Automatic notices | 3 |
| 5 | Conversations | 4 |
| 6 | SMS and WhatsApp adapters with the invented provider, limits | 5 |
| 7 | Accessibility, speed, reviews, demonstration data | All |

## Main risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| A wrong notice reaches a whole school | Medium | High | Count before sending, second person, withdrawal |
| An address on a guardian record is wrong | High | Medium | No private facts in automatic mail; failures listed |
| School mail is treated as unwanted mail | Medium | Medium | Production needs a sender domain set up correctly; not part of this release |
| Parents without email miss an alert | High | High | Listed with phone numbers for the office; a real SMS provider is the next step |

## Release gates

Those of the earlier features still apply, and before real contacts:

1. A lawyer confirms the basis for messages and what guardians are told.
2. A production mail service with its sender domain is set up and tested.
3. An independent security review.

## Complexity Tracking

No constitution violations to justify.
