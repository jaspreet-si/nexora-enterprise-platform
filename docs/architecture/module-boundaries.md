# Module boundaries

Nexora organizes code by **business module** first, then **clean architecture layer** within each module. Shared technical capabilities live in the `app/core`, `app/infrastructure`, `app/middleware`, and `app/dependencies` packages.

## Module catalog

| Module | Package (planned) | Owns | Depends on |
| --- | --- | --- | --- |
| Auth | `app/modules/auth` | Login, tokens, OAuth, MFA, sessions | Users (identity), Organizations (none for global auth) |
| Users | `app/modules/users` | Profiles, preferences | Auth |
| Organizations | `app/modules/organizations` | Orgs, memberships, invitations | Users, Authz |
| Authorization | `app/modules/authorization` | RBAC, permission resolution | Organizations |
| Teams | `app/modules/teams` | Teams, memberships | Organizations, Authz |
| Projects | `app/modules/projects` | Projects, visibility | Teams, Workflows, Authz |
| Tasks | `app/modules/tasks` | Tasks, labels, assignees | Projects, Workflows |
| Workflows | `app/modules/workflows` | States, transitions | Organizations |
| Collaboration | `app/modules/collaboration` | Comments, attachments | Tasks, Projects, Storage |
| Notifications | `app/modules/notifications` | In-app + email fan-out | Users, Outbox |
| Billing | `app/modules/billing` | Plans, Stripe, limits | Organizations |
| Audit | `app/modules/audit` | Append-only audit pipeline | All modules (via port) |
| Analytics | `app/modules/analytics` | Read models, rollups | Tasks, Projects |
| Admin | `app/modules/admin` | Super-admin operations | All (read), Audit |

## Layer rules (per module)

```
app/modules/<module>/
  api/           # FastAPI routers → call use cases only
  application/   # Use cases, services, ports (interfaces)
  domain/        # Entities, value objects, domain exceptions
  infrastructure/ # SQLAlchemy models, repository implementations
```

### Dependency direction

```mermaid
flowchart BT
  api[api]
  application[application]
  domain[domain]
  infra[infrastructure]
  api --> application
  application --> domain
  infra --> domain
  application --> infra
```

- **domain** imports nothing from FastAPI, SQLAlchemy, Celery, or Stripe SDK.
- **application** defines ports (`UserRepository`, `OrganizationRepository`); infrastructure implements them.
- **api** maps HTTP ↔ Pydantic API schemas ↔ use case commands/queries.

### Shared kernel (cross-cutting)

| Path | Responsibility |
| --- | --- |
| `app/core/config.py` | Pydantic Settings, environment validation |
| `app/core/security.py` | Password hashing, JWT encode/decode helpers |
| `app/core/exceptions.py` | Base app exceptions → problem+json mapping |
| `app/core/logging.py` | structlog/json configuration |
| `app/core/lifespan.py` | Engine/Redis startup and shutdown |
| `app/domain/value_objects/` | Email, Slug, OrganizationId, PermissionKey |
| `app/infrastructure/database/` | Engine, session factory, UnitOfWork |
| `app/infrastructure/redis/` | Client, cache helpers |
| `app/infrastructure/celery/` | App instance, task base class |
| `app/middleware/` | Request ID, tenant, security headers |
| `app/dependencies/` | `get_db`, `get_current_user`, `get_tenant_context` |

## API surface layout

HTTP routers are grouped under `app/api/v1/` by resource, delegating to the owning module’s use cases:

- `app/api/v1/auth/` → `modules/auth`
- `app/api/v1/organizations/` → `modules/organizations`
- etc.

Version prefix: `/api/v1`. OpenAPI tags mirror modules.

## Inter-module integration patterns

### Preferred: ports and events

When module A needs module B’s data on a **write path**, A calls B’s **application service** through an interface defined in A’s `application/ports/` (dependency inversion), or A publishes a domain event consumed by B’s handler (registered at startup).

Example: `Organizations` creates default roles by calling `AuthorizationService.seed_org_roles(org_id)` through an injected port.

### Outbox for side effects

Email, Stripe reconciliation, and push notifications never run inline in HTTP handlers. Use cases insert `outbox_messages`; Celery relay dispatches to module handlers.

### Read paths and analytics

Analytics module may use explicit SQL/read models that join tenant-scoped tables. Queries remain filterable by `organization_id` and do not bypass authorization for mutating APIs.

## Anti-patterns (forbidden)

- Importing another module’s `infrastructure/models` directly from a different module’s domain.
- Returning SQLAlchemy models from API routes.
- Business rules in FastAPI dependencies (dependencies only wire context).
- Global mutable `AsyncSession`.
- Trusting `X-Organization-Id` without membership verification in a single middleware/service.

## Tenant context contract

All tenant-scoped use cases receive a `TenantContext` value object:

- `organization_id: UUID`
- `membership_id: UUID`
- `user_id: UUID`

Constructed only by `TenantMiddleware` / `get_tenant_context` after DB verification.

## Testing boundaries

- **Unit tests** per module domain and application (no DB).
- **Integration tests** per module repositories (testcontainers Postgres).
- **API tests** per router group under `tests/api/v1/`.
- **Security tests** cross-cutting tenant isolation in `tests/security/`.

See [TESTING.md](../../TESTING.md).