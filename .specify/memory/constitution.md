<!--
Sync Impact Report
- Version change: unversioned template → 1.0.0
- Modified principles: none (initial adoption)
- Added principles:
  I. Tenant Isolation; II. Configuration Over Hardcoding; III. Security and Children's Privacy;
  IV. Governed AI; V. Financial and Academic Record Integrity; VI. Modular Monolith First;
  VII. Evidence Over Assumption; VIII. Specification Before Code; IX. Risk-Based Testing
- Added sections: Technology and Operational Constraints; Development Workflow and Quality Gates
- Removed sections: none
- Source: "SCHOOL ERP SAAS PLATFORM.docx", chiefly sections 3, 4, 6-8, 11, 14-18 and 22-26
- Deferred: none (ratified by the project owner on 2026-12-29)
-->

# School ERP SaaS Platform Constitution

MUST, SHOULD and MAY are used as normative terms. A MUST admits no exception without an amendment.
A departure from a SHOULD requires a written justification in the feature's plan.

## Core Principles

### I. Tenant Isolation (NON-NEGOTIABLE)

- Every tenant-owned record, file, cache entry, background job, log event and vector embedding MUST
  carry its tenant context.
- Isolation MUST be enforced on the server at both the application and database layers. A
  client-supplied tenant identifier MUST NOT be trusted without verification.
- Search and AI retrieval MUST apply tenant, school, campus, role and document permissions before
  results are returned to a user or a model.
- Every feature that touches tenant data MUST include tests that attempt cross-tenant access and
  verify that it is denied.

**Rationale**: One leak between schools exposes children's data and ends trust in the platform.

### II. Configuration Over Hardcoding

- Board, curriculum, grading, promotion and fee rules MUST be configuration, not code branches.
- Board rules MUST be versioned and effective-dated. A rule change MUST NOT alter the results or
  documents already issued under an earlier version.
- User-facing text MUST come from translation resources. Text storage and transport MUST use UTF-8.
- Payment, AI, messaging and hardware vendors MUST be accessed through adapters.
- Modules MUST be capable of being enabled or disabled per tenant.

**Rationale**: Boards, states, languages and schools differ, and their rules change every year.

### III. Security and Children's Privacy (NON-NEGOTIABLE)

- Access MUST be denied by default and granted by least privilege. Every API operation MUST declare
  the permission it requires.
- Authentication MUST NOT imply authorization. Signing in with Google grants no role by itself.
- Personal data MUST have a recorded classification, purpose and retention rule before collection.
- Medical, biometric, facial and CCTV data MUST have restricted access and MUST NOT be collected
  before legal review.
- Data MUST be encrypted in transit and at rest. Secrets MUST NOT appear in source code or logs.
- Uploaded files MUST be validated and scanned for malware before use.
- Access to sensitive records and all privileged actions MUST be audit logged.

**Rationale**: Most data subjects are minors, and harm from exposure cannot be undone.

### IV. Governed AI

- Business modules MUST call AI only through the central AI Gateway.
- Permissions MUST be enforced by application code. Prompts and model output are never an
  authorization mechanism.
- AI MUST NOT change marks, student records, financial records, admissions or permissions without
  approval from an authorized person.
- Agents MUST use narrow, permission-checked, audited tools. Unrestricted database access is
  prohibited.
- Restricted data MUST NOT be routed to a provider that is not approved for it, including during
  fallback.
- Retrieved documents, uploads and model output MUST be treated as untrusted input.
- AI translation of legal or academic documents MUST be approved by a person before issue.
- Core school operations MUST remain usable when AI services are unavailable.

**Rationale**: AI output is fallible and can be manipulated, while school records have lasting
consequences.

### V. Financial and Academic Record Integrity

- A payment MUST be confirmed only by server-side verification with the provider, never by a
  frontend response.
- Payment webhooks MUST be signature-verified, and payment processing MUST be idempotent.
- Posted financial entries MUST NOT be edited or deleted. Corrections MUST be new, linked entries.
- Raw card details MUST NOT be stored.
- Changes to published marks and issued certificates MUST record the actor, time, reason, old value
  and new value.

**Rationale**: Fees, marks and certificates are disputed and audited years after the event.

### VI. Modular Monolith First

- The backend MUST begin as a modular monolith. Modules MUST interact through published interfaces,
  not by reading each other's tables.
- Extracting a service or adopting Kubernetes MUST be justified by measured need.
- Modules MUST expose capabilities through versioned, documented APIs.
- Each release MUST deliver a usable increment. The MVP takes priority over platform breadth.

**Rationale**: Early distribution adds cost and failure modes before scale requires it.

### VII. Evidence Over Assumption

- Board requirements, legal obligations, provider capabilities, hardware compatibility and prices
  MUST cite a source and the date checked, or be marked as unverified.
- Assumptions, decisions and open questions MUST be recorded in the relevant feature documents.
- Statutory obligations, contractual requirements and recommended practices MUST be distinguished.
- Legal compliance MUST NOT be claimed because a feature exists. It requires legal validation.
- Estimates MUST be labelled as estimates and state their workload assumptions.

**Rationale**: Invented rules or capabilities produce plausible software that schools cannot use.

### VIII. Specification Before Code

- Application code MUST NOT be written before the feature's specification and plan are approved by
  the project owner.
- Requirements MUST have unique IDs, a priority, dependencies, business rules, security implications
  and acceptance criteria.
- Every task and acceptance test MUST be traceable to a requirement.
- Major technology decisions MUST record the alternatives, trade-offs and reason for the choice.

**Rationale**: A separate team must be able to build and maintain the product without relying on
undocumented knowledge.

### IX. Risk-Based Testing

- Every acceptance criterion MUST have a test, automated wherever practical.
- Tenant isolation, permissions, payments, fee calculation, grading and promotion MUST have automated
  tests, including failure cases.
- Database migrations and external API contracts MUST be tested before release.
- AI features MUST pass a defined evaluation set, including prompt-injection and data-leakage cases,
  before release and after any model or prompt change.

**Rationale**: Testing effort belongs first where a defect harms students, money or trust.

## Technology and Operational Constraints

- **Candidate stack**: React/Next.js with TypeScript, Python/FastAPI, PostgreSQL with pgvector, Redis,
  object storage, Docker and Terraform. This is a starting point from the project brief. The first
  implementation plan MUST evaluate and confirm it under Principle VIII.
- **Security references**: OWASP ASVS, OWASP API Security Top 10 and OWASP Top 10 for LLM Applications.
- **Regulatory scope**: Applicability of the Digital Personal Data Protection Act 2023, the IT Act,
  CERT-In directions, RBI requirements and board regulations MUST be assessed under Principle VII.
- **Interfaces**: Parent experiences MUST be mobile-first. User interfaces MUST be responsive,
  accessible and capable of right-to-left layout.
- **Production readiness**: Production deployment MUST NOT proceed without security review, monitoring,
  tested backup restoration and a rollback plan.
- **Environments**: Real student data MUST NOT be used in development or testing.

## Development Workflow and Quality Gates

1. **Specify**: Each feature covers one independently deliverable capability, not the whole ERP.
2. **Clarify**: Questions affecting scope, privacy, money or academic rules MUST be resolved before
   planning.
3. **Plan**: The plan MUST include a check against every principle in this constitution. Violations
   MUST be removed or resolved by amendment.
4. **Tasks**: Tasks MUST reference requirement IDs and include the tests required by Principle IX.
5. **Implement**: Work begins only after the approval required by Principle VIII.
6. **Review**: Changes MUST pass automated tests, dependency and secret scanning, and review against
   this constitution before merge.

## Governance

- This constitution takes precedence over other project practices and over the source brief where they
  conflict.
- Amendments MUST be documented with their reason and impact, and approved by the project owner.
  Amendments affecting existing features MUST include a migration plan.
- Versions follow semantic versioning: MAJOR for removing or redefining a principle, MINOR for adding
  or materially expanding guidance, and PATCH for clarifications.
- Compliance MUST be checked at planning and at review. The constitution MUST be reviewed at the end
  of each roadmap phase.

**Version**: 1.0.0 | **Ratified**: 2026-12-29 | **Last Amended**: 2026-12-29
