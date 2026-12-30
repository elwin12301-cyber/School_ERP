# Permission Contract

Every API operation declares one of these permissions, or `public`, `session` (any fully signed-in user)
or `partial` (sign-in in progress). A missing declaration fails the build.

| Permission | Allows | Highest scope | Administrative |
|---|---|---|---|
| `organization.view` | View organization settings | Organization | No |
| `organization.update` | Change organization settings and logo | Organization | Yes |
| `school.view` | View schools and campuses in scope | Organization | No |
| `school.manage` | Add, edit and deactivate schools | Organization | Yes |
| `campus.manage` | Add, edit and deactivate campuses | Organization | Yes |
| `user.view` | View users with a role in scope | Organization | No |
| `user.invite` | Invite or create users | Organization | Yes |
| `user.manage` | Edit, deactivate and reactivate users | Organization | Yes |
| `user.reset_access` | Reset passwords and MFA | Organization | Yes |
| `role.view` | View roles | Organization | No |
| `role.manage` | Create and edit custom roles; organization scope only | Organization | Yes |
| `role.assign` | Assign and remove roles | Organization | Yes |
| `audit.view` | Search audit events in scope | Organization | Yes |
| `platform.organizations` | Create, view, suspend and reactivate organizations and schools | Platform | Yes |
| `platform.reset_access` | Reset MFA for an organization's sole administrator | Platform | Yes |
| `platform.audit` | Search platform audit events | Platform | Yes |

## Standard roles

| Role | Permissions in this release | Usual scope |
|---|---|---|
| Organization administrator | All except `platform.*` | Organization |
| School administrator | `school.view`, `campus.manage`, `user.view`, `user.invite`, `user.manage`, `user.reset_access`, `role.view`, `role.assign`, `audit.view` | School |
| Principal | `school.view`, `user.view` | School |
| Teacher, accountant, transport staff, librarian, other staff | `school.view` | School or campus |
| Platform administrator | All `platform.*` | Platform |

Adding a school requires `school.manage` at organization scope. Later features add permissions to these
roles through a reviewed release.

### Managing platform administrators

Platform administrators cannot add, deactivate or reset each other in the web application in this
release. An operator with server access uses the `erp` command line to create, deactivate or reset the
MFA of a platform administrator. Each command records an audit event with actor type `system` and the
operator's stated name and reason. The last active platform administrator cannot be deactivated.

## Refusals

| Situation | Response |
|---|---|
| Not signed in, or session ended | 401 |
| Item belongs to another organization, or is outside what the user may view | 404, identical to a missing item |
| User may view the item but not perform the action | 403 |
| Organization suspended | 403 with code `organization_suspended` |
