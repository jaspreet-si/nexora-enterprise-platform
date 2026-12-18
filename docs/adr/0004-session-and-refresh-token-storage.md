# ADR 0004: Session and refresh token storage

## Status

Accepted

## Context

We need revocable sessions, multi-device support, and refresh token rotation with reuse detection. Storing plaintext refresh tokens in the database is unacceptable.

## Decision

- **`user_sessions`** table holds session metadata (source of truth for revocation and listing devices).
- **Refresh tokens** are opaque random strings; persist **SHA-256 hash** only (`token_hash`), with `family_id` for rotation chains.
- **Access tokens** are JWTs with short TTL; claims include `sub` and `sid` (session id).
- Passwords stored as **Argon2id** hashes only.

Optional Redis cache `session:{sid}:valid` with short TTL; invalidate on revoke.

Delivery: HTTP-only `Secure` cookie for web refresh; JSON body allowed for mobile with documented XSS risk.

## Consequences

### Positive

- DB leak does not expose usable refresh tokens.
- Reuse detection via `replaced_by_id` and family revocation.

### Negative

- SHA-256 prevents offline verify of token format — lookup by hash index only (acceptable for high-entropy tokens).
- Session validation on every request adds DB/Redis load — tunable via `STRICT_SESSION_CHECK`.

## References

- [authentication-sessions.md](../architecture/authentication-sessions.md)