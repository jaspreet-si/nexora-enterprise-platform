# Security

Nexora security posture for a multi-tenant enterprise SaaS API. Related: [authentication-sessions.md](docs/architecture/authentication-sessions.md), [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) (SEC-*), [TESTING.md](TESTING.md).

## Security objectives

1. **Tenant isolation** — no cross-organization data access.
2. **Strong authentication** — credential and session protections.
3. **Authorization everywhere** — permission checks on every mutating and sensitive read operation.
4. **Auditability** — security-relevant events recorded append-only.
5. **Defense in depth** — validation, headers, rate limits, optional RLS.

## Threat model

### 1. Assets

| Asset | Sensitivity | Storage |
| --- | --- | --- |
| User credentials (passwords) | Critical | Argon2id hash only in PostgreSQL |
| Refresh tokens | Critical | SHA-256 hash in PostgreSQL; opaque in client |
| Access JWTs | High | Client memory; short TTL |
| OAuth tokens from IdPs | High | Minimal metadata; no long-lived refresh in DB |
| Organization business data | High | PostgreSQL (tenant-scoped) |
| Attachments | High | S3 with presigned URLs |
| Billing state | High | PostgreSQL + Stripe |
| Audit logs | High | PostgreSQL append-only |
| MFA secrets | Critical | Encrypted at application layer |

### 2. Threat actors

| Actor | Capability | Goal |
| --- | --- | --- |
| Anonymous internet attacker | Public API, webhooks | Exploit authz bugs, brute force, injection |
| Authenticated tenant user | Valid token + org header | Escalate privileges, IDOR other orgs/projects |
| Malicious insider (org admin) | Broad org permissions | Exfiltrate data, remove members, billing abuse |
| Compromised worker credentials | DB/Redis/S3 access | Full data breach |
| Stripe attacker | Forged webhooks | Fake subscription state |

### 3. Attack surfaces

- REST API (`/api/v1/*`)
- Health/metrics endpoints (information disclosure risk if misconfigured)
- Stripe webhook endpoint (`/api/v1/billing/webhooks/stripe`)
- OAuth callbacks
- File upload (presigned URL + metadata registration)
- Celery broker (must not be public)
- Admin API (`/api/v1/admin/*`)

### 4. Potential vulnerabilities

| ID | Vulnerability | OWASP API alignment |
| --- | --- | --- |
| V-01 | Broken object level authorization (IDOR) | API1:2023 |
| V-02 | Broken authentication (weak sessions) | API2:2023 |
| V-03 | Broken function level authorization | API5:2023 |
| V-04 | Unrestricted resource consumption | API4:2023 |
| V-05 | SQL injection via raw SQL | API8:2023 |
| V-06 | Mass assignment on PATCH | API3:2023 |
| V-07 | Security misconfiguration (CORS, debug) | API8:2023 |
| V-08 | SSRF via user-supplied URLs | API7:2023 |
| V-09 | Cross-tenant cache poisoning | Custom |
| V-10 | Refresh token reuse not detected | Custom |

### 5. Mitigations

| Vulnerability | Mitigation |
| --- | --- |
| IDOR / cross-tenant | Verify `X-Organization-Id` membership; scope repositories by `organization_id`; permission service on resource |
| Broken auth | Argon2id, rotation, reuse detection, lockout, optional MFA |
| Function-level authz | Permission keys on endpoints; centralized `AuthorizationService` |
| Resource consumption | Rate limits, pagination caps, upload size limits, Celery timeouts |
| SQL injection | SQLAlchemy parameterized queries; no string-concat SQL |
| Mass assignment | Explicit Pydantic request models; exclude internal fields |
| Misconfiguration | Secure defaults, `DEBUG=false` in prod, explicit CORS origins, security headers middleware |
| SSRF | Do not fetch arbitrary user URLs; allowlist webhook processing; no open redirect |
| Cache leakage | Tenant-prefixed Redis keys; no shared cache entries across orgs |
| Stripe forgery | Verify `Stripe-Signature` with webhook secret; idempotent `billing_events` |

### 6. Residual risks

| Risk | Status | Plan |
| --- | --- | --- |
| PostgreSQL RLS not enabled initially | Accepted | Phase 4 optional RLS ([ADR 0007](docs/adr/0007-optional-postgres-rls.md)) |
| MFA optional | Accepted | Encourage for admins; policy per org later |
| Access JWT valid until expiry after logout | Low | Session validation on each request if `STRICT_SESSION_CHECK=true` |
| Dependency CVEs | Ongoing | pip-audit in CI, Dependabot |
| Insider with org owner role | Accepted | Audit logs; no cryptographic prevention |

## Authentication controls

- **Argon2id** for passwords (memory-hard parameters tuned per environment).
- **JWT** access tokens; clock skew ≤ 30s.
- **Refresh tokens** hashed; rotation + family revocation on reuse.
- **OAuth2** with PKCE and state validation.
- **TOTP MFA** optional; backup codes (Phase 3+).
- **Account lockout** after configurable failed attempts.

## Authorization controls

- Permission-based RBAC ([ADR 0003](docs/adr/0003-rbac-permissions-not-roles.md)).
- Super Admin isolated to `/admin/*` with separate audit verbosity.
- Resource-level bindings for project/team scoped roles.

## API and transport

- TLS termination at load balancer; HSTS in production.
- **CORS:** explicit origin allowlist; no `*` with credentials.
- **Headers:** `X-Content-Type-Options`, `X-Frame-Options`, CSP as applicable for API-only.
- **Cookies:** `Secure`, `HttpOnly`, `SameSite` for refresh tokens.

## Input validation and output encoding

- Pydantic v2 validation on all inputs.
- JSON responses; no HTML rendering (XSS primarily client concern).
- Sanitize file names; UUIDs for attachment ids; content-type allowlist.

## File uploads

- Presigned PUT to S3; max size enforced at signing and registration.
- Async malware scan before `scan_status=clean` (block download until clean).
- No path traversal in `storage_key` generation (server-side key only).

## Secrets management

- No secrets in git; `.env` local only.
- Production: AWS Secrets Manager for DB URL, JWT keys, Stripe, OAuth, encryption keys.
- Logs and Sentry scrub tokens, passwords, webhook payloads.

## Rate limiting

Redis sliding window or token bucket:

| Endpoint group | Limit (indicative) |
| --- | --- |
| `/auth/login`, `/auth/register` | 10/min per IP + email |
| `/auth/password/forgot` | 5/min per IP |
| API default (authenticated) | 300/min per user |
| Webhooks | Stripe IP allowlist optional + signature |

Return `429` with `Retry-After`.

## Audit and logging

Security events (minimum):

- Login success/failure, logout, refresh reuse
- Password change/reset
- MFA enable/disable
- Role and membership changes
- Billing subscription changes
- Admin actions

Audit logs are **append-only** from application code paths.

## Security checklist (implementation)

- [x] Argon2id password hashing and JWT access tokens
- [x] Refresh token rotation with reuse detection tests
- [x] Rate limiting middleware (Redis-backed)
- [x] Security headers middleware
- [x] Tenant header/path middleware (`X-Organization-Id`, org path routes)
- [x] Organization membership verification on scoped routes
- [x] RBAC permission checks via `AuthorizationService` / `require_permission`
- [x] Append-only `audit_logs` and `AuditService` hooks on key mutations
- [x] Stripe webhook signature verification stub
- [x] S3 presigned upload URLs (server-generated storage keys)
- [x] CI: ruff, mypy, pytest, bandit

## Tenant isolation test catalog

Cross-linked from [TESTING.md](TESTING.md). Minimum scenarios:

1. User A in Org 1 cannot read/update Org 2 project with Org 1 token + Org 2 header.
2. User A cannot omit header and access tenant routes.
3. User A cannot guess UUID of task in another org.
4. Cache key from Org 1 does not return Org 2 data when header switched.
5. Celery task with wrong `organization_id` does not mutate data.
6. Stripe webhook cannot set subscription without valid signature.

## Incident response (outline)

1. Revoke compromised sessions (global flag or user logout-all).
2. Rotate JWT signing keys and Stripe webhook secret.
3. Review audit logs for actor and scope.
4. Notify customers per policy if data exposure confirmed.

## Compliance readiness

- Audit trail supports future SOC 2 / ISO controls but certification is out of scope.
- Data export/deletion hooks documented for GDPR-style requests (Phase 5+).

## Reporting vulnerabilities

See [CONTRIBUTING.md](CONTRIBUTING.md) security disclosure section.