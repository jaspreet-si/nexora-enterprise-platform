# ADR 0002: Tenant context via X-Organization-Id

## Status

Accepted

## Context

Users may belong to multiple organizations. Each API request for tenant-owned data must run in exactly one organization context. Alternatives:

1. **Path prefix** `/orgs/{id}/projects` — explicit but verbose for global clients.
2. **JWT claim** — stale when user switches org without re-login; complicates short-lived tokens.
3. **Header** — flexible for SPAs that switch workspace without new tokens.

## Decision

Use HTTP header **`X-Organization-Id`** (UUID) on all tenant-scoped routes. Optionally accept **`X-Organization-Slug`** resolved server-side to UUID after the same membership checks.

`TenantContext` is built only after verifying an active `organization_memberships` row for the authenticated user.

Organization is not embedded in the access JWT.

## Consequences

### Positive

- Simple multi-org UX in clients.
- Clear middleware seam for logging, audit, and optional RLS session variables.

### Negative

- Clients must send header correctly; missing header returns 4xx.
- IDOR risk if membership check is skipped anywhere — mitigated by central middleware and security tests.

## References

- [docs/architecture/module-boundaries.md](../architecture/module-boundaries.md)
- [SECURITY.md](../../SECURITY.md)