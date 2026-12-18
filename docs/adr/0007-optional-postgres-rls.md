# ADR 0007: Optional PostgreSQL row-level security

## Status

Accepted (optional Phase 4 hardening)

## Context

Tenant isolation is enforced in application repositories by filtering `organization_id`. A bug in one query could leak cross-tenant data. PostgreSQL RLS adds database-enforced policies as defense in depth.

## Decision

**Phase 2–3:** Application-layer isolation only (middleware + repository filters + tests).

**Phase 4 (optional):** Enable RLS on tenant tables with policy:

```sql
USING (organization_id = current_setting('app.current_organization_id', true)::uuid)
```

`SqlAlchemyUnitOfWork` sets `SET LOCAL app.current_organization_id` at transaction start when `TenantContext` is present.

Super-admin and migration jobs use a separate DB role bypassing RLS or `SET LOCAL` to null with extreme care.

## Consequences

### Positive

- Reduces blast radius of ORM/query bugs.

### Negative

- Operational complexity; tests must set session variable.
- Not a substitute for application authorization (RLS does not know permissions).

## References

- [DATABASE_DESIGN.md](../../DATABASE_DESIGN.md)
- [SECURITY.md](../../SECURITY.md)