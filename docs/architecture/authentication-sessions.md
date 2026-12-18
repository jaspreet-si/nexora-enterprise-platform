# Authentication and session architecture

Nexora uses **JWT access tokens** for stateless API authentication and **opaque refresh tokens** with **server-side session records** for revocation, rotation, and multi-device management.

Storage details: [ADR 0004](../adr/0004-session-and-refresh-token-storage.md).

## Design goals

- Short-lived access tokens limit exposure window.
- Refresh tokens can be revoked and rotated; reuse indicates theft.
- Sessions are auditable (device, last activity).
- Passwords hashed with **Argon2id**; refresh tokens stored as **SHA-256 hashes** (fast lookup, token is high entropy).
- Organization context is **not** embedded in JWT; tenant comes from `X-Organization-Id` after authentication.

## Token types

### Access token (JWT)

| Claim | Description |
| --- | --- |
| `sub` | User UUID |
| `sid` | Session UUID |
| `type` | `access` |
| `iat`, `exp` | Issued/expiry (≈ 15 minutes) |
| `jti` | Unique token id (optional, for denylist if needed) |

Signed with HS256 (dev) or RS256 (prod with key rotation). Secret/key from environment / Secrets Manager.

**Validation steps:**

1. Verify signature and expiry.
2. Optional: confirm `user_sessions` row exists, not revoked, not expired.
3. Load user `is_active`, email verified if required.

### Refresh token (opaque)

- 32+ bytes from `secrets.token_urlsafe`.
- Returned in **HTTP-only, Secure, SameSite=Lax** cookie (web) and/or JSON body (mobile clients).
- Only **SHA-256 hash** stored in `refresh_tokens.token_hash`.
- Belongs to a **family_id** (UUID) for rotation chain.
- Longer TTL (e.g. 30 days) with sliding expiration optional on refresh.

## Session model

`user_sessions` is the authority for:

- Which devices are logged in
- Logout-all and admin revocation
- Correlation with refresh token families

State diagram: [session-lifecycle.mmd](../diagrams/session-lifecycle.mmd).

## Flows

### Registration

```mermaid
sequenceDiagram
    participant C as Client
    participant API
    participant DB
    participant Outbox
    C->>API: POST /auth/register
    API->>DB: Insert user password_hash
    API->>DB: Insert email_verification token hash
    API->>Outbox: EmailVerificationRequested
    API-->>C: 201 pending verification
```

- Password strength rules enforced in domain service.
- Rate limit by IP + email.

### Email verification

`POST /auth/verify-email` with token → mark `email_verified_at`, consume token.

Optional: auto-login by issuing session (product decision; document in API).

### Login

Diagram: [auth-login.mmd](../diagrams/auth-login.mmd).

1. Rate limit (Redis).
2. Load user; if `locked_until > now()` → 423 Locked.
3. Verify Argon2id password; on failure increment `failed_login_count`, lock if threshold exceeded.
4. If MFA enabled → return `mfa_required` challenge token (short-lived) instead of full session.
5. Create `user_sessions` row.
6. Create refresh token row with new `family_id`.
7. Return access JWT + refresh (cookie/body).
8. Audit via outbox: `user.login`.

### MFA (TOTP) — optional

1. Enrollment: generate secret, return otpauth URI; verify code before enabling `mfa_enabled`.
2. Login step-up: after password success, `POST /auth/mfa/verify` with TOTP → then issue session.

Secrets stored encrypted (`mfa_secret_encrypted`) with key from KMS/Secrets Manager.

### Refresh

Diagram: [auth-refresh.mmd](../diagrams/auth-refresh.mmd).

1. Parse refresh token from cookie or body.
2. Hash and lookup `refresh_tokens`.
3. If not found or revoked → 401.
4. **Reuse detection:** if token revoked but `replaced_by_id` set → revoke all tokens in `family_id` and session → 401 (force re-login).
5. Revoke current refresh row; insert new refresh with same `family_id`; set `replaced_by_id`.
6. Issue new access JWT; optionally rotate refresh cookie.

### Logout

**Current device:** `POST /auth/logout` — revoke session + all refresh tokens for `sid`.

**All devices:** `POST /auth/logout-all` — revoke all sessions for user.

Access tokens remain valid until expiry unless session check is enforced on every request (recommended for sensitive deployments).

### Password reset

1. `POST /auth/password/forgot` — always 202 (no email enumeration).
2. Outbox sends email with single-use token.
3. `POST /auth/password/reset` — validate token hash, set new password, revoke all sessions.

### Password change

Authenticated `POST /auth/password/change` — requires current password; revoke other sessions optionally.

### OAuth2 (Google, Microsoft)

1. `GET /auth/oauth/{provider}/authorize` — redirect with **state** and **PKCE** (`code_challenge`).
2. Store state + verifier in Redis (short TTL).
3. `GET /auth/oauth/{provider}/callback` — validate state, exchange code, fetch profile.
4. Link to existing user by email (verified) or create user + credential row.
5. Issue session same as password login.

Providers implemented as **Strategy** behind `OAuthProviderPort`.

## Server-side session tracking fields

| Field | Purpose |
| --- | --- |
| `ip_hash` | Audit without storing raw IP in plain text |
| `user_agent` | Device identification |
| `last_activity_at` | Updated on refresh or periodic API use |
| `expires_at` | Absolute session cap |

`GET /users/me/sessions` lists active sessions; user can revoke by session id.

## Redis usage (optional acceleration)

- Key: `nexora:session:{sid}:valid` → `1` with TTL = min(access TTL, 5m).
- **Invalidate** on logout/revoke.
- On cache miss, fall back to PostgreSQL.

Authorization data must not be cached long without invalidation on role change.

## Security controls

| Threat | Mitigation |
| --- | --- |
| Brute force | Rate limit, lockout, Argon2id cost |
| Refresh theft | Rotation + reuse detection |
| XSS stealing refresh | HttpOnly cookie; CSP headers |
| CSRF on cookie refresh | SameSite + optional double-submit for cookie mode |
| Session fixation | New session id on login |
| Token in logs | Redact in logging middleware |

## OAuth vs password account linking

- If OAuth email matches verified user → link credential.
- If email unverified local account exists → require verification before link.
- Document conflict resolution in API errors.

## API summary

See [API_DOCUMENTATION.md](../../API_DOCUMENTATION.md) auth section.

## Testing requirements

- Refresh rotation and reuse ([TESTING.md](../../TESTING.md) security suite)
- Lockout after N failures
- Cross-user session revoke forbidden (IDOR)
- OAuth state/PKCE validation failures