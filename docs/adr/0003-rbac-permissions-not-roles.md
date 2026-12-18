# ADR 0003: Permission-based RBAC

## Status

Accepted

## Context

Endpoints must enforce authorization consistently. Hardcoding role names (`if role == "admin"`) in handlers does not scale to custom roles and resource-scoped grants.

## Decision

Use **permission strings** as the unit of authorization (e.g. `task:assign`, `billing:manage`). Roles are bundles of permissions assigned at organization or resource level.

Endpoints declare required permission(s). `AuthorizationService` resolves effective permissions for `(user_id, organization_id, resource?)`.

Seed roles (Super Admin, Org Owner, Org Admin, Manager, Member, Viewer) map to predefined permission sets in migrations.

## Consequences

### Positive

- Extensible to custom org roles without changing endpoint checks.
- Clear audit vocabulary (`action` aligns with permissions).

### Negative

- Permission catalog must be curated and versioned.
- Caching effective permissions requires invalidation on role changes.

## References

- [API_DOCUMENTATION.md](../../API_DOCUMENTATION.md)
- [DATABASE_DESIGN.md](../../DATABASE_DESIGN.md)