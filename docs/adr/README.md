# Architecture Decision Records (ADR)

We document significant technical decisions as short ADRs in this folder.

| ID | Title | Status |
| --- | --- | --- |
| [0001](0001-modular-monolith.md) | Modular monolith over microservices | Accepted |
| [0002](0002-tenant-context-header.md) | Tenant context via `X-Organization-Id` | Accepted |
| [0003](0003-rbac-permissions-not-roles.md) | Permission-based RBAC | Accepted |
| [0004](0004-session-and-refresh-token-storage.md) | Session and refresh token storage | Accepted |
| [0005](0005-transactional-outbox.md) | Transactional outbox for async side effects | Accepted |
| [0006](0006-stripe-billing-adapter.md) | Stripe as first billing adapter | Accepted |
| [0007](0007-optional-postgres-rls.md) | Optional PostgreSQL RLS | Accepted |
| [0008](0008-celery-redis-workers.md) | Celery with Redis broker | Accepted |

Format: context, decision, consequences. New ADRs increment the numeric prefix.