# Validation Guide: Tenant Foundation, Login and Roles

**Status**: Implemented. Latest results: [validation review](reviews/validation.md).

## Prerequisites

- Docker Desktop running, with Linux containers
- uv and Node.js 26 with npm
- For Scenario 5 only: a Google OAuth client with the redirect address
  `http://localhost:8080/api/v1/auth/google/callback`

`*.localhost` addresses open on this computer in current versions of Chrome, Edge and Firefox.

## Start

Run from the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose exec api erp migrate
docker compose exec api erp create-platform-admin --username you --name "Your Name" --operator "Your Name" --reason "First setup"
```

| Address | Purpose |
|---|---|
| `http://admin.localhost:8080` | Platform administration |
| `http://{slug}.localhost:8080` | A customer's application |
| `http://localhost:8025` | Captured emails |

## Automated checks

```powershell
./scripts/check.ps1        # style, types, all backend and web tests, dependency audit, secret scan
npm --prefix e2e test      # browser journeys on desktop and phone
./scripts/load-test.ps1    # 1,000 people signed in; about 6 minutes
docker compose exec api pytest tests/isolation -s   # prints the isolation report
```

Expected: all pass. The isolation report lists every operation in the
[API contract](contracts/openapi.yaml), with none skipped.

## Scenarios

### 1. Onboard a school (Stories 1 and 3)

1. Sign in as platform administrator and set up MFA.
2. Onboard "Example Trust" with address `example-trust`.
3. Open the captured invitation, set a password and set up MFA.

Expected: the administrator sees only Example Trust. Opening the invitation again is refused.

### 2. Separate customers (Story 2)

1. Onboard "Second Trust".
2. While signed in to Example Trust, open `second-trust.localhost:8080`.
3. Copy the ID of a Second Trust user and request it from Example Trust.

Expected: step 2 shows a sign-in page. Step 3 gives the same "not found" response as an invented ID.

### 3. Limit roles by campus (Story 4)

1. Add a second campus. Invite a school administrator and a teacher.
2. As the school administrator, try to assign the organization administrator role.
3. As the school administrator, try to reset the organization administrator's access.

Expected: steps 2 and 3 are refused and appear in the organization administrator's audit history.
Step 3 answers "not found", because a school administrator cannot see people above them.

### 4. Recover and control access (Stories 3 and 6)

1. Enter a wrong password 5 times, then the correct one.
2. After 15 minutes, use the reset link from the captured email.
3. Sign in from two browsers and choose to sign out everywhere.

Expected: step 1 stays blocked. The reset works once and still asks for MFA. Both browsers lose access.

### 5. Google sign-in (Story 5)

1. Try Google sign-in before linking.
2. Link Google from account settings and try again.

Expected: step 1 creates nothing and gives no access. Step 2 signs in with the same roles and MFA rule.

### 6. Suspend and restore (Story 7)

1. Suspend Example Trust while its administrator is signed in.
2. Reactivate it.

Expected: access stops on the next request. After reactivation, sign-in works and nothing has changed.
