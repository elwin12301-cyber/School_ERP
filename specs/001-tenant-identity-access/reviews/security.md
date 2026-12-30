# Security Review: Tenant Foundation, Login and Roles

**Date**: 2026-12-30 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem remains open in the code. This is a self-review against the
themes of OWASP ASVS and the OWASP API Security Top 10 (2023), not a line-by-line ASVS assessment.
It does not replace the independent review that the constitution requires before release.

## OWASP API Security Top 10

| Risk | Protection | Evidence |
|---|---|---|
| 1. Object access | PostgreSQL row security is forced on every customer table. School and campus scope is checked in code. Hidden and missing items get the same answer | `tests/isolation/`: every operation is tried across customers and schools |
| 2. Authentication | Argon2id passwords; known-password check; MFA; blocking after 5 failures; tokens stored only as hashes; single-use links | `test_guessing_limits`, `test_sign_in_mfa`, `test_password_reset`, `test_google_attacks` |
| 3. Object properties | Unknown fields are refused. Responses follow the published contract | `test_contract`, `test_request_tampering` |
| 4. Resource use | 2 MB request limit; page limits; 3 reset emails per person in 15 minutes; requests wait for a database connection | A 3 MB request got 413; `test_busy_server`; load test |
| 5. Function access | An operation without a declared permission stops the application from starting | `SecureRoute`, `test_all_operations` |
| 6. Sensitive business flows | Only platform staff create customers. No public registration | `test_onboarding` |
| 7. Server-side requests | Users cannot supply an address for the server to call | Code review: only Google and the password check are called |
| 8. Configuration | Security headers set; API documentation off in production; containers run without root; unsafe production settings stop startup | Checked on the running system; `test_startup` |
| 9. API inventory | One contract file, compared with the running API | `test_contract` |
| 10. Use of other APIs | Google tokens are checked for signature, issuer, audience, time and nonce. Google calls have a 10-second limit | `test_google_attacks`, against a simulated Google |

## Other checks

| Subject | Result |
|---|---|
| Sessions | Random token in an HttpOnly, SameSite cookie bound to one address; replaced at each sign-in step; checked in the database on every request |
| Forged requests from other sites | Changes need the exact origin and JSON; other origins and content types are refused |
| Forged client address | `X-Forwarded-For` sent by the client is ignored |
| Authenticator secrets | Encrypted; keys can be rotated |
| Database accounts | Application accounts own no tables and cannot bypass row security |
| Logs | No passwords, tokens or secrets found in the logs of the test run |
| Uploads | Logos are scanned by ClamAV and re-encoded |
| Secrets in source | gitleaks found none. It allows the public example key and the test password by name |
| Dependencies | No known problems except the accepted one below |

## Fixed during this review

| Problem | Risk | Fix |
|---|---|---|
| The mail server's certificate was not checked | Someone between the servers could read reset and invitation links | Certificate and host name are checked |
| Production accepted a mail server without encryption | The same | Startup is refused without `ERP_SMTP_TLS=true` |
| Attempts to act on a colleague outside one's view were refused but not recorded | Misuse could go unnoticed | Recorded in the organization administrator's history |
| A settings error could print passwords and keys | Secrets in logs | Values are hidden |
| Many requests at once could lock up the server | Loss of service | Requests wait for a connection |
| The worker stopped for good if the database was not ready | Security emails not sent | It waits and tries again |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | No production deployment exists. HTTPS, backups and disk encryption are therefore untested. The local proxy has HTTPS off | Blocks release | Plan the deployment |
| 2 | Encryption between the application and PostgreSQL is not enforced by the settings | Blocks release if the database is on another server | Require TLS in the deployment |
| 3 | An independent security review and penetration test have not been done | Blocks release | Arrange before real data is used |
| 4 | Google sign-in was not tested with real Google | Medium | Test with a real OAuth client |
| 5 | CVE-2026-137940 in Pillow has no fixed release. It needs ImageMath and a TIFF file, and logos use neither | Low | Update when a fix is released; the exception is in `scripts/check.ps1` |
| 6 | Some container images are not pinned to a version | Low | Pin before production |
| 7 | Someone who knows a username can block its password sign-in for 15 minutes | Low, accepted in the specification | The person can use the reset link |
| 8 | The temporary Google cookie lacks the `__Host-` prefix, and styles allow `unsafe-inline` | Low | Tighten with the deployment |
| 9 | The API's `Server` header names its software | Low | Turn off in the deployment |
| 10 | Two libraries warn that they will stop supporting `httpx` | Maintenance | Move to `httpx2` when updating them |
| 11 | Privacy law (DPDP Act) and data retention have not had a legal review | Blocks release | Ask a qualified adviser |
