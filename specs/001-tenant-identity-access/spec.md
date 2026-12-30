# Feature Specification: Tenant Foundation, Login and Roles

**Feature Branch**: `001-tenant-identity-access` (not created; the project is not yet a git repository)

**Created**: 2026-12-29

**Status**: Approved by the project owner on 2026-12-29

**Input**: User description: "Tenant foundation: multi-tenant organization hierarchy (platform owner, school group, school, campus), school onboarding and provisioning, tenant suspension/reactivation, login by password and Google with secure account linking, MFA, sessions, password reset, and role-based permissions scoped to school and campus, with audit logging and strict tenant isolation. Source: sections 4 and 10 of 'SCHOOL ERP SAAS PLATFORM.docx'."

## Terms

- **Organization**: the customer, and the tenant boundary. It is a school group or a single school's
  owner. A standalone school is an organization with one school.
- **School** and **campus**: levels inside an organization. Every school has at least one campus.
- **Scope**: the part of the hierarchy where a role applies: organization, school or campus.
- **Administrator**: a user whose role permits managing users, roles or settings within a scope.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Onboard a school (Priority: P1)

A platform administrator sets up a new customer organization with its first school and campus, then
invites that customer's first administrator, who activates the account and signs in.

**Why this priority**: Nothing else in the ERP can be used until a customer and its first
administrator exist.

**Independent Test**: Onboard one organization from an empty platform and confirm that its
administrator can sign in and see only that organization.

**Acceptance Scenarios**:

1. **Given** valid organization details, **When** a platform administrator completes onboarding,
   **Then** the organization, first school, first campus and standard roles exist and an invitation
   is sent.
2. **Given** a valid invitation, **When** the invitee sets a password and enrols in multi-factor
   authentication (MFA), **Then** they can access their organization as its administrator.
3. **Given** a web address name already in use, **When** onboarding is submitted, **Then** it is
   refused with a clear reason and nothing is partially created.
4. **Given** an expired, used or revoked invitation, **When** it is opened, **Then** no account is
   activated and the user is told to request another.
5. **Given** an onboarded organization, **When** its administrator adds a school or campus, **Then**
   it is available for role assignment immediately.
6. **Given** anyone who is not a platform administrator, **When** they attempt to create an
   organization, **Then** it is refused.

---

### User Story 2 - Keep every organization's data separate (Priority: P1)

A user at one organization can never see, search, change or infer the existence of another
organization's data.

**Why this priority**: A leak between customers would expose children's data. Separation cannot be
safely added later.

**Independent Test**: Create two organizations with similar data and attempt every available
operation from one against the other.

**Acceptance Scenarios**:

1. **Given** users in organizations A and B, **When** A's user requests a B record by its exact
   identifier, **Then** the response is the same as for a record that does not exist.
2. **Given** similar records in A and B, **When** A's user lists, searches or exports, **Then** only
   A's records are included.
3. **Given** a signed-in user of A, **When** they alter the organization identifier in a request or
   use B's web address, **Then** they gain no access to B and the attempt is audit logged.
4. **Given** work started by A that runs in the background, **When** it executes, **Then** it can
   affect only A's data.
5. **Given** one person with accounts in A and B using the same email address, **When** they sign in,
   reset a password or are deactivated in A, **Then** their account in B is unaffected and A shows no
   sign that it exists.

---

### User Story 3 - Sign in with a password (Priority: P1)

A staff member signs in with a username or email address and a password, and can recover access if
they forget the password.

**Why this priority**: It is the login method available to every staff member, including those
without a Google account.

**Independent Test**: Activate a user, then sign in, sign out, reset the password and sign in again.

**Acceptance Scenarios**:

1. **Given** an active user, **When** they enter correct credentials and any required MFA code,
   **Then** they reach a home page showing only what their roles permit.
2. **Given** an unknown username or a wrong password, **When** sign-in is attempted, **Then** the
   same message appears in both cases.
3. **Given** 5 failed attempts in 15 minutes, **When** another attempt is made, **Then** sign-in is
   blocked for 15 minutes and the user is notified if they have a verified email address.
4. **Given** a user with a verified email address, **When** they request a reset, **Then** they
   receive a single-use link valid for 30 minutes.
5. **Given** a user with no email address, **When** an authorized administrator resets their access,
   **Then** a temporary credential is issued that must be changed at next sign-in.
6. **Given** a completed password reset, **When** it takes effect, **Then** all the user's existing
   sessions end and MFA is still required.

---

### User Story 4 - Assign roles by school and campus (Priority: P1)

An administrator invites staff and gives each person roles that apply only to chosen schools or
campuses.

**Why this priority**: Every later module depends on knowing who may do what, and where.

**Independent Test**: Give one user different roles at two campuses and confirm that permitted
actions differ by campus.

**Acceptance Scenarios**:

1. **Given** a user with a role only at Campus 1, **When** they attempt the same action at Campus 2,
   **Then** it is denied.
2. **Given** a user with a role at school level, **When** a campus is added to that school, **Then**
   the role applies there too.
3. **Given** a school administrator, **When** they try to grant a permission they lack or a role
   outside their scope, **Then** it is refused and audit logged.
4. **Given** a signed-in user, **When** a role is removed, **Then** the related access ends within
   1 minute without the user signing out.
5. **Given** an organization with one organization administrator, **When** anyone tries to remove or
   deactivate that administrator, **Then** it is refused.
6. **Given** a user with no roles, **When** they sign in, **Then** they see no school data.

---

### User Story 5 - Sign in with Google (Priority: P2)

A staff member links a Google account to their existing account and then signs in with Google.

**Why this priority**: It reduces password problems, but staff can work without it.

**Independent Test**: Link a Google account, sign in with it, unlink it, and confirm it no longer
gives access.

**Acceptance Scenarios**:

1. **Given** a signed-in user who has just confirmed their identity, **When** they link a verified
   Google account, **Then** they can sign in with it and keep the same roles.
2. **Given** a Google account that is neither linked nor invited, **When** it is used to sign in,
   **Then** no account, role or access is created.
3. **Given** a Google email address matching an existing account that is not linked, **When** Google
   sign-in is attempted, **Then** the accounts are not merged until the user proves control of the
   existing account.
4. **Given** an organization that permits only certain Google domains, **When** an account from
   another domain is used, **Then** access to that organization is denied.
5. **Given** a user with no password, **When** they try to unlink their only Google account, **Then**
   they must first set a password.

---

### User Story 6 - Protect accounts with MFA and session control (Priority: P2)

Users add a second verification step, review where they are signed in, and end sessions they do not
recognize.

**Why this priority**: Administrator accounts reach many children's records. Mandatory MFA for
administrators must be ready before real data is used.

**Independent Test**: Enrol in MFA, sign in on two devices, then end one session from the other.

**Acceptance Scenarios**:

1. **Given** an administrator without MFA, **When** they sign in, **Then** they must enrol before
   doing anything else.
2. **Given** a user signed in on two devices, **When** they choose to sign out everywhere, **Then**
   both sessions end within 1 minute.
3. **Given** a user who lost their second factor, **When** they use an unused recovery code, **Then**
   they can sign in and that code cannot be reused.
4. **Given** a sign-in from a device not seen before, **When** it succeeds, **Then** the user is
   notified if they have a verified email address.

---

### User Story 7 - Suspend and reactivate a customer (Priority: P2)

A platform administrator suspends an organization or one of its schools, and later restores it
without data loss.

**Why this priority**: It is needed to respond to security incidents and end of service, but not to
start the first school.

**Independent Test**: Suspend an organization with active users, confirm access stops, reactivate it
and compare its data.

**Acceptance Scenarios**:

1. **Given** an active organization, **When** it is suspended with a reason, **Then** its sessions
   lose access within 1 minute and new sign-ins show a suspension notice.
2. **Given** an organization with two schools, **When** one is suspended, **Then** the other is
   unaffected.
3. **Given** a suspended organization, **When** it is reactivated, **Then** its data, users and roles
   are as they were and users must sign in again.

---

### User Story 8 - Review security activity (Priority: P2)

An authorized administrator finds out who signed in, who changed access, and when.

**Why this priority**: Recording must start on day one. Convenient searching can follow.

**Independent Test**: Perform a known set of actions and find each one in the audit history.

**Acceptance Scenarios**:

1. **Given** a role change, **When** the history is searched by user and date, **Then** it shows the
   actor, time, affected user, scope, and old and new values.
2. **Given** a school administrator, **When** they view the history, **Then** they see only events
   within their scope.
3. **Given** any user, including a platform administrator, **When** they attempt to edit or delete an
   event, **Then** the product provides no means to do so.

### Edge Cases

- Two people submit the same web address name at once: exactly one succeeds.
- Onboarding fails partway: nothing usable remains, and it can be retried safely.
- Invitation email is not delivered: the administrator sees that it is pending and can resend it,
  which invalidates the earlier invitation.
- A user's roles at different scopes overlap: permissions add together, but only within each scope.
- An administrator loses both their second factor and recovery codes: another authorized
  administrator resets MFA after verifying identity outside the system. For a sole administrator,
  a platform administrator does so.
- One Google account is linked to a person's accounts in two organizations: the organization's web
  address decides which account is signed in, and neither gives access to the other.
- A user forgets their organization's web address: it appears in their invitation and in every account
  email. The product does not offer a public lookup.
- Google sign-in is unavailable: password sign-in continues to work.
- A Google account's email address changes: the link still refers to the same Google account.
- A campus or school with active role assignments is deactivated: access through it ends, and its
  history is kept.
- A school is suspended while its organization is active: organization administrators can see its
  status but cannot use its data.

## Requirements *(mandatory)*

### Functional Requirements

#### Organizations and onboarding

- **FR-001**: System MUST represent customers as organization, school and campus, and MUST require
  every school to belong to one organization and every campus to one school.
- **FR-002**: System MUST onboard an organization with its first school, campus, standard roles and
  administrator invitation as one operation that either completes fully or leaves nothing usable.
- **FR-003**: Only platform administrators MUST be able to create organizations. The product MUST NOT
  offer public registration.
- **FR-004**: System MUST give each organization a unique web address under the platform's domain.
- **FR-005**: Authorized administrators MUST be able to add, edit and deactivate schools and campuses,
  and set the organization's display name, logo, default language and time zone.
- **FR-006**: Platform administrators MUST be able to suspend and reactivate an organization or school,
  giving a reason. Suspension MUST preserve data.

#### Isolation

- **FR-007**: System MUST associate every customer-owned record, file, background task, temporary copy
  and log event with its organization.
- **FR-008**: System MUST deny access across organizations for every operation, without revealing
  whether the requested item exists.
- **FR-009**: System MUST determine a user's organization from their signed-in account, never solely
  from information supplied by the user's device.
- **FR-010**: Platform administrators MUST NOT see customer-owned school data by virtue of their role.
  They may see only organization details, status, administrator contacts and platform audit events.

#### Accounts and login

- **FR-011**: System MUST create staff accounts only by invitation or by an authorized administrator.
  Invitations MUST be single-use, revocable and expire after 7 days.
- **FR-012**: Each user account MUST belong to exactly one organization, or to the platform itself for
  platform administrators. A person who works for two organizations MUST have a separate account in
  each, with its own password, MFA, Google link, sessions and roles. Usernames and email addresses
  MUST be unique within an organization, and MAY be reused in another.
- **FR-013**: Users MUST be able to sign in at their organization's web address with a password and
  either a username or a verified email address. Platform administrators MUST use a separate address.
- **FR-014**: System MUST require passwords of at least 12 characters, allow at least 64, and reject
  commonly used or known-compromised passwords.
- **FR-015**: System MUST limit password guessing as in Story 3, and MUST also limit repeated attempts
  from one source across many accounts.
- **FR-016**: Users with a verified email address MUST be able to reset their own password. Authorized
  administrators MUST be able to reset access for users within their scope who have none.
- **FR-017**: Sign-in and reset messages MUST NOT reveal whether an account exists.
- **FR-018**: Users MUST be able to link, sign in with and unlink a Google account. Linking MUST
  require recent proof of control of both accounts.
- **FR-019**: Google sign-in MUST NOT create accounts, grant roles or bypass a mandatory MFA
  requirement.
- **FR-020**: Organizations MUST be able to turn Google sign-in off or limit it to approved domains.
- **FR-021**: System MUST require MFA for platform, organization and school administrators and offer it
  to everyone else. It MUST support authenticator apps and single-use recovery codes.
- **FR-022**: Sessions MUST end after 60 minutes of inactivity or 12 hours in total. Organizations MUST
  be able to set shorter limits.
- **FR-023**: Users MUST be able to view their active sessions and recent sign-ins, end one session, or
  sign out everywhere.
- **FR-024**: System MUST ask users to confirm their identity again before changing passwords, MFA or
  Google links, unless they did so in the last 10 minutes.
- **FR-025**: Authorized administrators MUST be able to deactivate and reactivate users in their scope.
  Deactivation MUST end access within 1 minute and keep the user's history.

#### Roles and permissions

- **FR-026**: System MUST deny every action unless a role assigned at that campus, or at its school or
  organization, permits it.
- **FR-027**: System MUST provide standard roles for organization administrator, school administrator,
  principal, teacher, accountant, transport staff, librarian and other staff. Later features add
  their own permissions to these roles.
- **FR-028**: Organization administrators MUST be able to create custom roles from available
  permissions, including by copying a standard role.
- **FR-029**: Users MUST be able to hold several roles at different scopes.
- **FR-030**: Administrators MUST NOT grant permissions they do not hold, assign roles outside their
  scope, or increase their own access.
- **FR-031**: Every organization MUST always have at least one active organization administrator.
- **FR-032**: Role and permission changes MUST take effect within 1 minute.

#### Audit and presentation

- **FR-033**: System MUST record sign-ins, failed sign-ins, denied cross-organization attempts,
  password, MFA and Google link changes, invitations, user, role, school and campus changes,
  suspensions and administrator resets.
- **FR-034**: Audit events MUST include the actor, time, organization, scope, action, affected item,
  result and, for changes, old and new values. They MUST NOT contain passwords, codes or other secrets.
- **FR-035**: Audit events MUST NOT be editable or deletable through the product. Authorized
  administrators MUST be able to search events within their scope by user, action and date.
- **FR-036**: All text shown to users, including emails, MUST be translatable. English MUST be complete
  for this release.
- **FR-037**: Screens MUST work on phones and desktops and meet WCAG 2.2 level AA.

### Requirement Attributes

"Tests" refers to user story and acceptance scenario numbers. EC means the listed edge cases.

| Requirements | Priority | Depends on | Tests | Main security implication |
|---|---|---|---|---|
| FR-001, FR-002 | P1 | None | 1.1, 1.3, 1.5, EC | Partial setup could leave data without an owner |
| FR-003 | P1 | FR-002 | 1.1, 1.6 | Fake or abusive registrations |
| FR-004 | P1 | FR-001 | 1.3, 2.3, EC | Impersonation through lookalike names |
| FR-005 | P1 | FR-001, FR-026 | 1.5, EC | Unauthorized structural changes |
| FR-006 | P2 | FR-001 | 7.1-7.3, EC | Continued access after suspension |
| FR-007 to FR-009 | P1 | FR-001 | 2.1-2.4 | Exposure of children's data across customers |
| FR-010 | P1 | FR-026 | SC-003 test set | Insider access to school data |
| FR-011 | P1 | FR-002 | 1.2, 1.4, EC | Stolen or reused invitations |
| FR-012 | P1 | FR-009 | 2.5, EC | Access carried between employers |
| FR-013 to FR-015 | P1 | FR-011 | 3.1-3.3 | Password guessing and reuse |
| FR-016, FR-017 | P1 | FR-013 | 3.2, 3.4-3.6 | Account takeover and account discovery |
| FR-018 to FR-020 | P2 | FR-013 | 5.1-5.5, EC | Takeover through automatic linking |
| FR-021 | P1 for administrators, P2 for others | FR-013 | 1.2, 6.1, 6.3, EC | Administrator account takeover |
| FR-022 to FR-024 | P2 | FR-013 | 3.6, 5.1, 6.2, 6.4 | Stolen or unattended sessions |
| FR-025 | P1 | FR-026 | 4.5 | Former staff keeping access |
| FR-026 to FR-029 | P1 | FR-001 | 4.1, 4.2, 4.6, EC | Excess access |
| FR-030 to FR-032 | P1 | FR-026 | 4.3-4.5 | Privilege escalation or lockout |
| FR-033, FR-034 | P1 | FR-007 | 2.3, 4.3, 8.1 | Undetected misuse |
| FR-035 | P2 | FR-033 | 8.1-8.3 | Concealed activity |
| FR-036, FR-037 | P2 | None | SC-008 | None specific |

### Key Entities *(include if feature involves data)*

- **Organization**: the customer; has a name, web address, status, settings and schools.
- **School**: belongs to one organization; has a name, status and campuses.
- **Campus**: belongs to one school; has a name, location and status.
- **User**: an account belonging to one organization, or to the platform; has a name, username, optional
  email address and status.
- **Role**: a named set of permissions, either standard or created by an organization.
- **Permission**: the right to perform one kind of action.
- **Role assignment**: gives a user a role at one organization, school or campus.
- **Invitation**: a time-limited offer to join, with proposed roles and status.
- **Sign-in method**: a password, linked Google account, authenticator or recovery code.
- **Session**: one signed-in device, with start time, last activity and status.
- **Audit event**: a permanent record of a security-relevant action.

### Data Classification

| Data | Classification | Purpose | Proposed retention |
|---|---|---|---|
| Organization, school and campus details | Internal | Provide the service | Life of the customer contract |
| Staff name, username, email address | Personal | Identify users and contact them | Life of the account, then per customer policy |
| Passwords, MFA secrets, recovery codes | Secret | Verify identity | Until replaced or the account is removed |
| Sessions and sign-in history, including IP address and device | Personal | Security | 1 year |
| Audit events | Confidential, may include personal data | Accountability | 7 years |

Retention periods are proposals. They are **unverified** and need legal review before production use.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A platform administrator can onboard a school in under 10 minutes.
- **SC-002**: 90% of invited staff activate their account and sign in on the first attempt without help.
- **SC-003**: 100% of attempts in the access test set, covering every available operation across
  organizations, out of scope, and by platform administrators against school data, are denied.
- **SC-004**: 95% of password sign-ins complete within 2 seconds of submission, excluding MFA entry,
  with 1,000 users signed in at once across 100 organizations.
- **SC-005**: Removed roles, deactivated users and suspended organizations lose access within 1 minute
  in 100% of tests.
- **SC-006**: 100% of actions listed in FR-033 appear in the audit history within 1 minute.
- **SC-007**: 90% of users who forget their password and have a verified email address regain access in
  under 5 minutes.
- **SC-008**: All primary journeys can be completed on a phone and by keyboard alone, with no WCAG 2.2
  level AA failures found in review.

## Assumptions

- The tenant boundary is the organization. Schools in one group are separated by permissions, so group
  administrators can work across them.
- This release provides accounts for staff only. Student and parent accounts follow in later features,
  after review of children's data and parental consent obligations.
- Email delivery and Google sign-in are external services that must be arranged before launch.
- SMS codes are excluded because they need a messaging provider and add cost. Staff without email use
  administrator-assisted reset.
- The capacity in SC-004 is a planning estimate, not a measured forecast.
- Numeric limits for passwords, lockout, sessions and invitations are proposed defaults.
- Real school data will not be loaded until mandatory administrator MFA and audit recording work.

### Out of Scope

These items appear in sections 4 and 10 of the brief but are deferred:

| Item | Reason or destination |
|---|---|
| Subscription plans, billing and automatic suspension for non-payment | SaaS billing feature |
| Customer data export and permanent deletion | Separate feature, required before a customer contract ends |
| Custom school domains and full branding | After the MVP |
| Support staff access to school data | Separate feature with customer approval and time limits |
| Academic-year permissions | Academic setup feature |
| Field-level restrictions | Features that introduce sensitive fields, starting with student records |
| Temporary delegation, attribute-based rules and custom role inheritance | After the MVP, if schools need them |
| Phone usernames, SMS codes and password expiry | After the MVP, if schools need them |
| Advanced suspicious sign-in detection | After the MVP; new-device notices are included |

## Decisions

| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|
| 2026-12-29 | Platform staff create every organization (FR-003) | Applications with approval; instant self-registration | Simplest and safest for the first schools |
| 2026-12-29 | Separate account for each organization (FR-012) | One login covering several organizations | Strongest separation; each customer controls its own accounts |

## Open Questions

1. What retention periods apply to sign-in and audit records? This needs legal review before production
   and does not block planning.
