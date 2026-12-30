# Data Model: Tenant Foundation, Login and Roles

**Date**: 2026-12-29 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

## Conventions

- Primary keys are UUIDs. Times are stored in UTC.
- **Customer tables** have a required `organization_id` and enforced row-level security (RLS).
- References between customer tables use `(organization_id, id)`, so they cannot cross customers.
- Records are deactivated, not deleted. Expired tokens and old sessions are removed by a scheduled job.
- `created_at` and `updated_at` exist on every table where rows can change and are not repeated below.

```mermaid
erDiagram
  ORGANIZATION ||--o{ SCHOOL : has
  SCHOOL ||--o{ CAMPUS : has
  ORGANIZATION ||--o{ USER : has
  ORGANIZATION ||--o{ ROLE : defines
  ROLE ||--o{ ROLE_PERMISSION : contains
  PERMISSION ||--o{ ROLE_PERMISSION : "granted by"
  USER ||--o{ ROLE_ASSIGNMENT : receives
  ROLE ||--o{ ROLE_ASSIGNMENT : "assigned as"
  USER ||--o{ USER_TOKEN : "invited or reset by"
  USER ||--o| PASSWORD_CREDENTIAL : has
  USER ||--o| GOOGLE_LINK : has
  USER ||--o| TOTP_CREDENTIAL : has
  USER ||--o{ RECOVERY_CODE : has
  USER ||--o{ SESSION : opens
  ORGANIZATION ||--o{ AUDIT_EVENT : records
```

The diagram shows ownership: an organization owns its schools, users and roles. A role assignment joins
one user to one role at one scope.

## Organizations module

### organizations

| Field | Rules |
|---|---|
| id | Primary key. RLS compares this field |
| kind | `customer` or `platform`. Exactly one `platform` row exists |
| slug | Unique across the platform; 3-40 characters; lowercase letters, digits and inner hyphens; reserved names such as `admin`, `auth`, `api` and `www` refused; cannot change in this release |
| name | Required, up to 200 characters |
| status | `active` or `suspended`; the platform row cannot be suspended |
| status_reason | Required when suspended |
| logo_file_key | Optional |
| default_language, time_zone | Default `en` and `Asia/Kolkata` |
| google_enabled | Default true |
| google_domains | Empty list means any domain |
| idle_minutes, max_session_minutes | At most 60 and 720 |

Representing the platform as a special organization lets platform staff use the same login, MFA, session
and audit code. Permissions starting `platform.` can be held only in that row.

### schools

`id`, `organization_id`, `name`, `status` (`active`, `suspended`, `inactive`), `status_reason`. The name is
unique within the organization. Only the platform sets or clears `suspended`.

### campuses

`id`, `organization_id`, `school_id`, `name`, `location`, `status` (`active`, `inactive`). The name is unique
within the school. The last active campus of an active school cannot be deactivated.

## Access module

### permissions

Global reference data: `code` (key), `description`, `is_admin`, `highest_scope`, `organization_only`
(can be used only with an organization-wide role). Managed by code releases. See [permissions](contracts/permissions.md).

### roles

`id`, `organization_id`, `name` (unique within the organization), `description`, `standard_key` (empty for
custom roles), `status`. Standard roles are copied into each organization and cannot be edited there.

### role_permissions

`organization_id`, `role_id`, `permission_code`. All three form the key.

### role_assignments

| Field | Rules |
|---|---|
| id, organization_id, user_id, role_id | Required |
| scope_type | `organization`, `school` or `campus` |
| school_id | Required for school and campus scopes |
| campus_id | Required for campus scope, and must belong to `school_id` |
| assigned_by | User who made the assignment |

The same role cannot be assigned twice to one user at the same scope. Removing an assignment deletes the
row; the audit event keeps the history.

## Identity module

### users

| Field | Rules |
|---|---|
| id, organization_id | Required |
| full_name | Required, up to 200 characters |
| username | Required; unique within the organization ignoring case; cannot contain `@` |
| email | Optional; unique within the organization ignoring case |
| email_verified_at | Set when an emailed invitation or verification link is used |
| status | `invited`, `active` or `inactive` |
| language | Optional; defaults to the organization's |

### Credentials

| Table | Fields besides `organization_id` and `user_id` | Rules |
|---|---|---|
| password_credentials | hash, must_change, expires_at | One per user. Temporary passwords expire after 72 hours |
| google_links | google_sub, email_at_link | One per user; `google_sub` is unique within the organization |
| totp_credentials | encrypted_secret, pending_secret, confirmed_at, last_used_step | One per user; a used time step is refused. `pending_secret` holds a replacement until its first code is confirmed, so the old one keeps working. Encryption keys are replaced by listing the new key first |
| recovery_codes | code_hash, used_at | Ten per set; a new set replaces the old one |

### user_tokens

`id`, `organization_id`, `user_id`, `purpose` (`invitation`, `password_reset`, `email_verification`),
`token_hash` (unique), `email` (the address it was sent to), `expires_at`, `used_at`, `revoked_at`. Invitations last 7 days, resets
30 minutes and email verification 24 hours. A new token revokes earlier unused ones with that purpose.

### google_flows

Short-lived state for a Google journey: `id`, `organization_id`, `user_id` (when linking), `purpose`
(`sign_in`, `link`, `reauthenticate`, `accept_invitation`), `state_hash`, `browser_hash`, `encrypted_verifier`, `nonce`,
`handoff_hash`, `verified_claims`, `session_id` (when linking), `invitation_hash`, `returned_at`,
`expires_at`, `used_at`.

### sessions

`id`, `organization_id`, `user_id`, `token_hash` (unique), `method`, `stage` (`mfa_required`, `setup_required`, `full`),
`created_at`, `last_seen_at`, `reauthenticated_at`, `expires_at`, `ended_at`, `end_reason`, `ip_address`,
`device_label`. A session short of `full` can reach only MFA, forced password change and sign-out. Its
token is replaced when the stage changes. `last_seen_at` is written at most once a minute.

### known_devices

`organization_id`, `user_id`, `device_hash`, `first_seen_at`, `last_seen_at`. Used for new-device notices.

### sign_in_attempts

`id`, `organization_id`, `identifier_hash`, `user_id` (when known), `device_label`, `ip_address`, `succeeded`,
`created_at`. Records unknown usernames
too. Indexed by identifier and time, and by IP address and time.

## Audit module

### audit_events

`id`, `organization_id`, `occurred_at`, `actor_type` (`user`, `platform`, `system`, `anonymous`),
`actor_user_id`, `actor_label`, `action`, `target_type`, `target_id`, `school_id`, `campus_id`, `result`
(`success`, `denied`, `failed`), `old_values`, `new_values`, `ip_address`, `request_id`.

- The application role can add and read events only. A trigger also refuses changes and deletions.
- A successful change and its event are saved in one transaction. A denied attempt is saved separately,
  so refusing the request does not discard it.
- Secret fields are removed by an allow-list of recordable fields for each action.
- When an event concerns someone's account, `new_values.person` holds their name at that time.
- Indexed by organization with time, actor, action and target.

## Shared

### jobs

`id`, `organization_id`, `kind`, `payload`, `status`, `attempts`, `run_after`, `locked_at`, `last_error`, `idempotency_key`
(unique within the organization). The payload holds identifiers, never tokens or passwords.
Repeated requests with an `Idempotency-Key` are recognized through rows with the kind `request`.

## State transitions

| Entity | Transition | Trigger and effect |
|---|---|---|
| Organization | active → suspended | Platform administrator; ends all sessions |
| Organization | suspended → active | Platform administrator; users sign in again |
| School | active → suspended or inactive | Assignments there stop working; data is kept |
| User | invited → active | Invitation accepted or temporary password changed |
| User | active → inactive | Administrator; ends all sessions |
| User | inactive → active | Administrator; existing roles apply again |
| Invited user | invited → inactive | Invitation revoked |

## Rules that need care

1. **Effective permissions** are the union of roles assigned at the campus, its school and its
   organization. Assignments count only if the user, role and every level above are active.
2. **Granting**: an actor can assign a role only if they hold `role.assign` and every permission in that
   role at the same or a wider scope. Users can never change their own assignments. Because custom
   roles can be assigned anywhere, only organization-level administrators can create or edit them, and
   only with permissions they hold.
3. **Whole-account actions** (edit, deactivate, reset access, reset MFA) affect every school where the
   user works. The actor's authority must therefore cover all the target's assignments and permissions.
   This stops a school administrator from taking over an organization administrator's account.
4. **Last administrator**: removing or deactivating an organization administrator first locks the
   organization row, so two simultaneous removals cannot leave none.
5. **MFA** is mandatory when any effective role contains a permission marked `is_admin`. This also
   covers custom roles.

## Database roles and isolation

| Role | Used by | Access |
|---|---|---|
| erp_owner | Migrations only | Owns tables |
| erp_app | API and worker | Customer tables through RLS; cannot create or suspend organizations |
| erp_platform | Platform administration endpoints only | Create and change organizations; for a chosen organization, the few identity tables needed for onboarding, administrator contacts and sole-administrator MFA reset; no grant on any future school-data table |

Three lookups must happen before the organization is known. Each is a narrow database function that
returns only identifiers and status: organization by slug, session by token hash, and the next job.

The session, not the web address, decides the organization. If the two differ, the request is refused and
an audit event is recorded in the session's organization.
