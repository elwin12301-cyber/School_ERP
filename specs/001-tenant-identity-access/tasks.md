# Tasks: Tenant Foundation, Login and Roles

**Input**: Design documents from `/specs/001-tenant-identity-access/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Required by Principle IX of the constitution. In each story, write the tests first and confirm
that they fail before implementing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel once earlier tasks it relies on are done; it edits different files
- **[US1]** to **[US8]**: the user story served
- Names in brackets at the end are the requirements, scenarios or research decisions covered
- Names such as `signIn` are operation IDs in [openapi.yaml](contracts/openapi.yaml). Each operation must
  match its contract, including `x-permission`, and record the audit events listed in FR-033

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: A local environment that starts, with checks that run.

- [X] T001 Create the backend project with Python 3.14, the dependencies in plan.md, a lock file, Ruff, mypy and pytest settings in backend/pyproject.toml [R3]
- [X] T002 [P] Create the frontend project with React, TypeScript, Vite, the dependencies in plan.md, a lock file, ESLint and Vitest in frontend/package.json and frontend/vite.config.ts [R4]
- [X] T003 [P] Create the Playwright project with axe, desktop and phone profiles in e2e/package.json and e2e/playwright.config.ts [SC-008]
- [X] T004 [P] Create ignore rules for secrets, builds, uploads and dependencies in .gitignore, and documented development settings without real secrets in .env.example [Principle III]
- [X] T005 [P] Create container builds in backend/Dockerfile and frontend/Dockerfile, running as non-root users [Plan]
- [X] T006 [P] Create the PostgreSQL first-start script for the erp_owner, erp_app and erp_platform roles, without BYPASSRLS, in infra/postgres/init.sh [R2]
- [X] T007 [P] Create the proxy configuration serving the web application and /api/v1 on every *.localhost address, replacing client-supplied forwarding headers, in infra/proxy/Caddyfile [R7]
- [X] T008 Create services for proxy, API, worker, PostgreSQL 18, ClamAV and mail catcher, with health checks, in compose.yaml [Plan]
- [X] T009 Create one command that runs linting, types, tests, dependency audit and secret scanning in scripts/check.ps1 [Principle III, IX]

**Checkpoint**: `docker compose up` reports every service healthy.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Customer separation, permissions, audit recording and sessions used by every story.

**CRITICAL**: No user story work starts before this phase is complete.

### Tests

- [X] T010 [P] Write database catalogue tests: every table with organization_id forces RLS, has a policy and uses organization-aware foreign keys; erp_app and erp_platform own nothing and lack BYPASSRLS, in backend/tests/isolation/test_database_rules.py [FR-007, FR-008]
- [X] T011 [P] Write tests that a pooled connection never keeps an organization after success, error or rollback, and that no organization means no rows, in backend/tests/isolation/test_tenant_context.py [FR-007, FR-009]
- [X] T012 [P] Write tests for scope inheritance, inactive levels, granting limits, authority over a whole account and simultaneous removal of the last administrator in backend/tests/unit/test_access_policy.py and backend/tests/integration/test_last_administrator.py [FR-026, FR-029, FR-030, FR-031]
- [X] T013 [P] Write tests that audit events cannot be changed or deleted by erp_app or erp_platform, omit secrets, and survive a refused request, in backend/tests/integration/test_audit_recording.py [FR-033, FR-034, FR-035]
- [X] T014 [P] Write a contract test that every route matches openapi.yaml and declares its permission in backend/tests/contract/test_contract.py; list unbuilt operations explicitly so the list must shrink to empty [FR-026]

### Implementation

- [X] T015 [P] Implement validated settings, failing at startup if a secret is missing, in backend/src/erp/core/settings.py [Principle III]
- [X] T016 [P] Implement the common error format, request IDs and structured logs that include the organization and omit secrets in backend/src/erp/core/errors.py and backend/src/erp/core/logging.py [FR-007, FR-034]
- [X] T017 Implement database engines for erp_app and erp_platform and transaction-only organization context in backend/src/erp/core/database.py and backend/src/erp/core/tenancy.py [FR-007, FR-009]
- [X] T018 Create Alembic setup and helpers that apply forced RLS and organization-aware foreign keys to a table in backend/migrations/env.py and backend/migrations/helpers.py [R2]
- [X] T019 [P] Define organization, school and campus tables in backend/src/erp/modules/organizations/models.py [FR-001, FR-004]
- [X] T020 [P] Define user and session tables in backend/src/erp/modules/identity/models.py [FR-012, FR-022]
- [X] T021 [P] Define permission, role, role-permission and assignment tables in backend/src/erp/modules/access/models.py [FR-027, FR-028, FR-029]
- [X] T022 [P] Define the audit event table in backend/src/erp/modules/audit/models.py [FR-034]
- [X] T023 [P] Define the job table in backend/src/erp/core/jobs.py [R10]
- [X] T024 Create the first migration with these tables, constraints, grants, the audit protection trigger, the platform organization row and three narrow lookup functions (slug, session, next job) in backend/migrations/versions/0001_foundation.py [FR-001, FR-007, FR-035]
- [X] T025 [P] Define all permissions and standard roles from contracts/permissions.md in backend/src/erp/modules/access/catalogue.py and load them in backend/migrations/versions/0002_permissions.py [FR-027]
- [X] T026 [P] Implement audit recording in the current transaction, and separately for refusals, with an allow-list of fields per action in backend/src/erp/modules/audit/public.py [FR-033, FR-034]
- [X] T027 [P] Implement status and hierarchy lookups in backend/src/erp/modules/organizations/public.py [FR-001, FR-006]
- [X] T028 Implement effective permissions, scope checks, granting limits, whole-account authority and the last-administrator lock in backend/src/erp/modules/access/policy.py and backend/src/erp/modules/access/public.py [FR-026, FR-029, FR-030, FR-031, FR-032]
- [X] T029 Implement session creation, token hashing, stages, token replacement, time limits and ending all sessions of a user or organization in backend/src/erp/modules/identity/sessions.py [FR-022, FR-025]
- [X] T030 Implement request checks in the plan.md order: session, web address match, status, stage, permission; plus exact Origin checks and secure headers, in backend/src/erp/core/request_context.py [FR-008, FR-009, FR-010, FR-026]
- [X] T031 Implement the worker with organization context for each job, retries and idempotency keys in backend/src/erp/core/jobs.py and backend/src/erp/worker.py [FR-007]
- [X] T032 [P] Implement the email adapter and translated templates that always show the organization's web address in backend/src/erp/adapters/email.py and backend/locales/en/emails.json [FR-036]
- [X] T033 Assemble the API, health check and unknown-field refusal in backend/src/erp/main.py [FR-009]
- [X] T034 [P] Add import rules that stop modules using each other's internals in backend/.importlinter [Principle VI]
- [X] T035 [P] Create test factories for two customers with several schools, campuses and users in backend/tests/conftest.py and backend/tests/factories.py [SC-003]
- [X] T036 Create the application shell, routes, generated API client, error handling, English text files, light/dark themes and right-to-left support in frontend/src/app/App.tsx, frontend/src/api/client.ts, frontend/src/i18n.ts and frontend/src/locales/en/common.json [FR-036, FR-037]
- [X] T037 [P] Create accessible form, button, dialog, table, notice and empty-state components in frontend/src/components/index.ts and its sibling files [FR-037]

**Checkpoint**: Foundational tests pass. Customer data cannot be read without an organization context.

## Phase 3: User Story 1 - Onboard a school (Priority: P1) 🎯 MVP

**Goal**: A platform administrator creates a customer, whose first administrator activates an account and
signs in.

**Independent Test**: Run quickstart Scenario 1 from an empty database.

This phase includes basic password sign-in and MFA because the first administrator needs both.

### Tests for User Story 1

- [X] T038 [P] [US1] Write onboarding tests: success, duplicate and simultaneous slugs, reserved names, idempotent retry, non-platform refusal, and a forced failure at every step, in backend/tests/integration/test_onboarding.py [1.1, 1.3, 1.6, FR-002, FR-003]
- [X] T039 [P] [US1] Write invitation tests: expired, used, revoked, replaced and undelivered in backend/tests/integration/test_invitations.py [1.2, 1.4, FR-011]
- [X] T040 [P] [US1] Write sign-in and MFA tests: restricted stages, mandatory setup, reused codes and token replacement in backend/tests/integration/test_sign_in_mfa.py [1.2, 6.1, FR-013, FR-021]
- [X] T041 [P] [US1] Write tests for organization settings, schools, campuses and logo uploads, including infected, oversized, disguised and SVG files, in backend/tests/integration/test_organization_setup.py [1.5, FR-005]
- [X] T042 [P] [US1] Write the onboarding browser journey in e2e/tests/onboarding.spec.ts [1.1, 1.2, SC-001]

### Implementation for User Story 1

- [X] T043 [US1] Add password, TOTP, recovery-code and user-token tables to backend/src/erp/modules/identity/models.py and backend/migrations/versions/0003_credentials.py [FR-011, FR-013, FR-021]
- [X] T044 [P] [US1] Implement the password check with Pwned Passwords and a bundled fallback list in backend/src/erp/adapters/password_check.py and backend/src/erp/adapters/common_passwords.txt [FR-014]
- [X] T045 [P] [US1] Implement file storage and ClamAV adapters that refuse uploads when scanning is unavailable in backend/src/erp/adapters/storage.py and backend/src/erp/adapters/malware.py [FR-005]
- [X] T046 [US1] Implement Argon2id hashing, password rules and rehashing on sign-in in backend/src/erp/modules/identity/passwords.py [FR-014]
- [X] T047 [US1] Implement TOTP setup and checking, encrypted secrets, single-use time steps and recovery codes in backend/src/erp/modules/identity/mfa.py [FR-021]
- [X] T048 [US1] Implement invitation sending from the worker, acceptance, resending and revocation in backend/src/erp/modules/identity/invitations.py [FR-011]
- [X] T049 [US1] Implement password sign-in with identical failure messages and equal work for unknown users in backend/src/erp/modules/identity/sign_in.py [FR-013, FR-017]
- [X] T050 [US1] Implement getSignInContext, signIn, verifyMfa, signOut, acceptInvitation, startMfa, confirmMfa and getMe in backend/src/erp/modules/identity/routes_login.py [FR-011, FR-013, FR-021]
- [X] T051 [US1] Publish user creation, invitation and session-ending functions for other modules in backend/src/erp/modules/identity/public.py [FR-002, FR-011]
- [X] T052 [US1] Implement organization settings, schools, campuses and logo processing in backend/src/erp/modules/organizations/service.py [FR-005]
- [X] T053 [US1] Implement getOrganization, updateOrganization, uploadLogo, getLogo, listSchools, createSchool, updateSchool, createCampus and updateCampus in backend/src/erp/modules/organizations/routes.py [FR-005]
- [X] T054 [US1] Implement single-transaction onboarding through module interfaces in backend/src/erp/modules/platform_admin/onboarding.py [FR-002, FR-003, FR-004]
- [X] T055 [US1] Implement listOrganizations, onboardOrganization, getPlatformOrganization and resendAdministratorInvitation on the platform address only in backend/src/erp/modules/platform_admin/routes.py [FR-003, FR-010]
- [X] T056 [US1] Implement commands to migrate and to create, deactivate and reset platform administrators, with operator name and reason audited, in backend/src/erp/cli.py; test them in backend/tests/integration/test_cli.py [FR-021, FR-033]
- [X] T057 [P] [US1] Create sign-in, MFA setup, recovery-code and invitation screens in frontend/src/features/sign-in/ [1.2, FR-037]
- [X] T058 [P] [US1] Create organization settings, school and campus screens in frontend/src/features/schools/ [1.5, FR-005]
- [X] T059 [P] [US1] Create customer list, detail and onboarding screens in frontend/src/features/platform/ [1.1, 1.3, FR-002]

**Checkpoint**: Quickstart Scenario 1 works.

## Phase 4: User Story 2 - Keep every organization's data separate (Priority: P1)

**Goal**: Prove that no operation crosses customers, and record attempts.

**Independent Test**: Run quickstart Scenario 2 and the isolation test folder.

### Tests for User Story 2

- [X] T060 [US2] Write a sweep that runs every built operation as customer A with B's identifiers and compares the response with a missing item; fail if an operation has no case, in backend/tests/isolation/test_all_operations.py [2.1, 2.2, FR-008, SC-003]
- [X] T061 [P] [US2] Write tests for B's address, altered organization fields, copied cookies and wrong Origin, including their audit events, in backend/tests/isolation/test_request_tampering.py [2.3, FR-009, FR-033]
- [X] T062 [P] [US2] Write tests that jobs, stored files and logs keep their customer in backend/tests/isolation/test_background_and_files.py [2.4, FR-007]
- [X] T063 [P] [US2] Write tests that one email address in two customers stays fully separate in backend/tests/isolation/test_shared_email.py [2.5, FR-012]
- [X] T064 [P] [US2] Write tests that platform administrators and the erp_platform role cannot read school data beyond FR-010 in backend/tests/isolation/test_platform_access.py [FR-010]

### Implementation for User Story 2

- [X] T065 [US2] Implement audited refusal of address mismatches and supplied organization identifiers in backend/src/erp/core/request_context.py [2.3, FR-009, FR-033]
- [X] T066 [US2] Correct every gap found by the sweep, adding a regression case for each to backend/tests/isolation/test_all_operations.py [FR-008]
- [X] T067 [P] [US2] Create one "not found" screen, used for missing and forbidden items alike, in frontend/src/features/errors/NotFound.tsx [2.1, FR-008]

**Checkpoint**: The isolation report covers every operation built so far.

## Phase 5: User Story 3 - Sign in with a password (Priority: P1)

**Goal**: Safe everyday sign-in, with recovery for staff with and without email.

**Independent Test**: Run steps 1 and 2 of quickstart Scenario 4.

### Tests for User Story 3

- [X] T068 [P] [US3] Write guessing-limit tests for known and unknown users, many accounts from one address, and many users behind one school address in backend/tests/integration/test_guessing_limits.py [3.2, 3.3, FR-015, FR-017]
- [X] T069 [P] [US3] Write reset tests: single use, expiry, ended sessions, MFA still required, no-email reset and refusal to reset a more privileged user in backend/tests/integration/test_password_reset.py [3.4, 3.5, 3.6, FR-016, FR-030]
- [X] T070 [P] [US3] Write tests for identity confirmation, password change and email verification in backend/tests/integration/test_account_changes.py [FR-024]
- [X] T071 [P] [US3] Write the sign-in and recovery browser journey in e2e/tests/password.spec.ts [3.1, 3.4, SC-007]

### Implementation for User Story 3

- [X] T072 [US3] Add the attempts table to backend/src/erp/modules/identity/models.py and backend/migrations/versions/0004_sign_in_attempts.py [FR-015]
- [X] T073 [US3] Implement account blocking, address slowing and the blocked-account email in backend/src/erp/modules/identity/guessing_limits.py and call it from backend/src/erp/modules/identity/sign_in.py [FR-015]
- [X] T074 [US3] Implement self-service reset, administrator reset and 72-hour temporary passwords in backend/src/erp/modules/identity/password_reset.py [FR-016]
- [X] T075 [US3] Implement identity confirmation, password change and verified email change in backend/src/erp/modules/identity/account.py [FR-024]
- [X] T076 [US3] Implement requestPasswordReset, resetPassword, verifyEmail, reauthenticate, changePassword, updateMe and resetUserAccess in backend/src/erp/modules/identity/routes_account.py [FR-016, FR-017, FR-024]
- [X] T077 [P] [US3] Create forgot, reset, forced-change and blocked-account screens in frontend/src/features/sign-in/recovery/ [3.3, 3.4, 3.5]
- [X] T078 [P] [US3] Create account details and password screens in frontend/src/features/account/ [FR-024]

**Checkpoint**: Staff can recover access without revealing which accounts exist.

## Phase 6: User Story 4 - Assign roles by school and campus (Priority: P1)

**Goal**: Administrators manage staff and limit their access by school and campus.

**Independent Test**: Run quickstart Scenario 3.

### Tests for User Story 4

- [X] T079 [P] [US4] Write tests that run every scoped operation from the wrong school and campus in backend/tests/isolation/test_school_and_campus_scope.py [4.1, 4.2, FR-026, SC-003]
- [X] T080 [P] [US4] Write tests for assignment limits, self-assignment, custom roles, immediate removal, users without roles and the last administrator in backend/tests/integration/test_roles.py [4.3, 4.4, 4.5, 4.6, FR-028, FR-030, FR-031, FR-032]
- [X] T081 [P] [US4] Write tests for user creation with and without email, editing, deactivation, reactivation and authority over users in several schools in backend/tests/integration/test_users.py [FR-011, FR-025, FR-030]
- [X] T082 [P] [US4] Write the staff and roles browser journey in e2e/tests/roles.spec.ts [4.1, 4.3]

### Implementation for User Story 4

- [X] T083 [US4] Implement user search, creation, editing, deactivation and reactivation in backend/src/erp/modules/identity/users.py [FR-011, FR-025]
- [X] T084 [US4] Implement listUsers, createUser, getUser, updateUser, resendInvitation, revokeInvitation, deactivateUser and reactivateUser in backend/src/erp/modules/identity/routes_users.py [FR-011, FR-025]
- [X] T085 [US4] Implement custom roles and assignments in backend/src/erp/modules/access/service.py [FR-028, FR-029, FR-030]
- [X] T086 [US4] Implement listPermissions, listRoles, createRole, updateRole, assignRole and removeAssignment in backend/src/erp/modules/access/routes.py [FR-027, FR-028, FR-029]
- [X] T087 [P] [US4] Create staff list, invitation, detail and assignment screens in frontend/src/features/users/ [4.1, 4.3]
- [X] T088 [P] [US4] Create role list and editor screens in frontend/src/features/roles/ [FR-028]
- [X] T089 [US4] Show only permitted navigation and actions, while the server still enforces them, in frontend/src/app/permissions.ts and frontend/src/app/Navigation.tsx [3.1, 4.6]

**Checkpoint**: All P1 stories work. This is the first usable version, for invented data only.

## Phase 7: User Story 5 - Sign in with Google (Priority: P2)

**Goal**: Staff can link and use Google without Google granting any access.

**Independent Test**: Run quickstart Scenario 5.

### Tests for User Story 5

- [X] T090 [P] [US5] Write tests with a simulated Google service for unlinked users, matching emails, domain limits, disabled Google, MFA, unlinking and changed emails in backend/tests/integration/test_google.py [5.1, 5.2, 5.3, 5.4, 5.5, FR-018, FR-019, FR-020]
- [X] T091 [P] [US5] Write tests for altered state, nonce or signature, another browser, another customer's address, and reused or expired handoff codes in backend/tests/integration/test_google_attacks.py [FR-018]

### Implementation for User Story 5

- [X] T092 [US5] Add Google link and flow tables to backend/src/erp/modules/identity/models.py and backend/migrations/versions/0005_google.py [FR-018]
- [X] T093 [US5] Implement Google authorization with PKCE and full ID token checks through Authlib in backend/src/erp/adapters/google.py [R7]
- [X] T094 [US5] Implement sign-in, linking, confirmation, invitation acceptance, unlinking and the browser-bound handoff in backend/src/erp/modules/identity/google.py [FR-018, FR-019, FR-020]
- [X] T095 [US5] Implement startGoogle, googleCallback, completeGoogle and unlinkGoogle in backend/src/erp/modules/identity/routes_google.py [FR-018, FR-019]
- [X] T096 [P] [US5] Add Google actions to the sign-in and invitation screens in frontend/src/features/sign-in/GoogleButton.tsx and linking to frontend/src/features/account/GoogleLink.tsx [5.1, 5.5]
- [X] T097 [P] [US5] Add Google on/off and approved-domain settings to frontend/src/features/schools/GoogleSettings.tsx [5.4, FR-020]

**Checkpoint**: Google works for linked staff. Password sign-in works when Google does not.

## Phase 8: User Story 6 - Protect accounts with MFA and session control (Priority: P2)

**Goal**: Users control their second factor and signed-in devices.

**Independent Test**: Run step 3 of quickstart Scenario 4 and use a recovery code once.

### Tests for User Story 6

- [X] T098 [P] [US6] Write tests for session listing, ending, time limits, stricter organization limits and new-device notices in backend/tests/integration/test_sessions.py [6.2, 6.4, FR-022, FR-023]
- [X] T099 [P] [US6] Write tests for optional MFA, recovery codes, refusal to disable mandatory MFA, and administrator and sole-administrator resets in backend/tests/integration/test_mfa_management.py [6.1, 6.3, FR-021, FR-024]

### Implementation for User Story 6

- [X] T100 [US6] Add the known-device table to backend/src/erp/modules/identity/models.py and backend/migrations/versions/0006_known_devices.py [6.4]
- [X] T101 [US6] Implement device recognition and new-device emails in backend/src/erp/modules/identity/devices.py [6.4]
- [X] T102 [US6] Implement replaceRecoveryCodes, disableMfa, listSessions, endAllSessions, endSession, listSignIns and resetUserMfa in backend/src/erp/modules/identity/routes_security.py [FR-021, FR-023, FR-024]
- [X] T103 [US6] Implement resetSoleAdministratorMfa, refusing when another active organization administrator exists, in backend/src/erp/modules/platform_admin/routes.py [FR-021, FR-031]
- [X] T104 [P] [US6] Create MFA, active-session and recent sign-in screens in frontend/src/features/account/security/ [6.2, 6.3, FR-023]

**Checkpoint**: A user can remove an unknown device, and a lost second factor can be recovered.

## Phase 9: User Story 7 - Suspend and reactivate a customer (Priority: P2)

**Goal**: Platform staff can stop and restore access without losing data.

**Independent Test**: Run quickstart Scenario 6.

### Tests for User Story 7

- [X] T105 [P] [US7] Write tests for organization and single-school suspension, unchanged data, customers trying to lift a suspension, and audit events in both histories in backend/tests/integration/test_suspension.py [7.1, 7.2, 7.3, FR-006]

### Implementation for User Story 7

- [X] T106 [US7] Implement suspension and reactivation, ending sessions in the same transaction, in backend/src/erp/modules/platform_admin/suspension.py [FR-006]
- [X] T107 [US7] Implement suspendOrganization, reactivateOrganization, suspendSchool and reactivateSchool in backend/src/erp/modules/platform_admin/routes.py [FR-006]
- [X] T108 [P] [US7] Add suspension controls to frontend/src/features/platform/Suspension.tsx and the customer notice to frontend/src/features/errors/Suspended.tsx [7.1, 7.2]

**Checkpoint**: Access stops on the next request after suspension.

## Phase 10: User Story 8 - Review security activity (Priority: P2)

**Goal**: Authorized administrators can find who did what, and when.

**Independent Test**: Perform one action of each kind in FR-033 and find each event.

### Tests for User Story 8

- [X] T109 [P] [US8] Write tests that every FR-033 action produces the expected event in backend/tests/integration/test_audit_coverage.py [8.1, FR-033, FR-034, SC-006]
- [X] T110 [P] [US8] Write tests for search filters, paging, school limits and separate platform history in backend/tests/integration/test_audit_search.py [8.1, 8.2, 8.3, FR-035]

### Implementation for User Story 8

- [X] T111 [US8] Implement scoped, paged search in backend/src/erp/modules/audit/service.py [FR-035]
- [X] T112 [US8] Implement listAuditEvents and listPlatformAuditEvents in backend/src/erp/modules/audit/routes.py [FR-035]
- [X] T113 [P] [US8] Create the audit search screen with readable, translated action names in frontend/src/features/audit/ [8.1, FR-035, FR-036]

**Checkpoint**: All stories work.

## Phase 11: Polish & Cross-Cutting Concerns

**Purpose**: Prove the complete feature against the spec.

- [X] T114 Confirm that the unbuilt-operation list is empty and that the isolation sweep covers all 60 operations in backend/tests/contract/test_contract.py and backend/tests/isolation/test_all_operations.py [FR-008, SC-003]
- [X] T115 [P] Implement scheduled removal of expired tokens, flows and attempts, with configurable retention for sessions, in backend/src/erp/modules/identity/cleanup.py; test it in backend/tests/integration/test_cleanup.py [Data Classification]
- [X] T116 [P] Add accessibility, keyboard, phone-size, long-text and right-to-left checks for every screen in e2e/tests/accessibility.spec.ts [FR-036, FR-037, SC-008]
- [X] T117 [P] Create and run the 1,000-session, 100-customer sign-in test in backend/tests/load/locustfile.py [SC-004]
- [X] T118 [P] Add tests that removed roles, deactivated users and suspended customers lose access within 1 minute in backend/tests/integration/test_access_removal.py [FR-032, SC-005]
- [X] T119 Record a manual accessibility review and corrections in specs/001-tenant-identity-access/reviews/accessibility.md [SC-008]
- [X] T120 Review the feature against OWASP ASVS and API Security Top 10 and record findings in specs/001-tenant-identity-access/reviews/security.md; this does not replace the independent review [Principle III]
- [X] T121 Write setup, daily commands and troubleshooting in README.md [Plan]
- [X] T122 Run every scenario in quickstart.md on a clean environment and record results in specs/001-tenant-identity-access/reviews/validation.md [All stories]

## Dependencies & Execution Order

```mermaid
flowchart LR
  S[Setup] --> F[Foundational] --> U1[US1 Onboard]
  U1 --> U2[US2 Separation]
  U1 --> U3[US3 Password]
  U1 --> U4[US4 Roles]
  U3 --> U5[US5 Google]
  U3 --> U6[US6 MFA and sessions]
  U4 --> U6
  U1 --> U7[US7 Suspension]
  U1 --> U8[US8 Audit search]
  U2 & U4 & U5 & U6 & U7 & U8 --> P[Polish]
```

The arrows show what must be finished first. Stories without an arrow between them can proceed together.

| Phase | Tasks | Can start after |
|---|---|---|
| Setup | T001-T009 | Now |
| Foundational | T010-T037 | Setup |
| US1 | T038-T059 | Foundational |
| US2 | T060-T067 | US1; its sweep grows with every later operation |
| US3 | T068-T078 | US1 |
| US4 | T079-T089 | US1 |
| US5 | T090-T097 | US3, for identity confirmation |
| US6 | T098-T104 | US3 and US4 |
| US7 | T105-T108 | US1 |
| US8 | T109-T113 | US1; its coverage test finishes after the other stories |
| Polish | T114-T122 | All stories |

### Within Each User Story

Tests, then tables and migrations, then logic, then API operations, then screens. Run migrations in
number order. Tasks that edit the same file, such as `identity/models.py` or `platform_admin/routes.py`,
must not run at the same time, even in different stories.

### Parallel Opportunities

- In Setup, the frontend, browser tests, containers, database roles and proxy can proceed together.
- In every story, the marked test files can be written together, and screens can be built together once
  the API operations exist.
- After US1, separate people can take US2, US3, US4, US7 and US8, subject to the shared-file rule.

## Parallel Example: User Story 1

```text
Together: test_onboarding.py, test_invitations.py, test_sign_in_mfa.py,
          test_organization_setup.py, onboarding.spec.ts
Then together: password_check.py; storage.py with malware.py
After the API is ready, together: sign-in, schools and platform screens
```

## Implementation Strategy

1. **Demonstration (US1)**: finish T001-T059, then run quickstart Scenario 1 and stop to review.
2. **First usable version (all P1 stories)**: finish T060-T089. Use invented data only.
3. **Complete feature**: finish US5 to US8 in any order the dependencies allow, then Polish.

Commit after each task or small group of related tasks once the project uses git. Mark a task complete
only when its tests pass.

## Outside this task list

These release gates from [plan.md](plan.md) need a decision or another person: cloud, domain and email
provider; infrastructure code; independent security review; rehearsed backup and single-customer
restoration; monitoring and rollback; legal review of retention; and a trial with school staff for
SC-001, SC-002 and SC-007.
