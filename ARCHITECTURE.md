# Nexora architecture

Enterprise multi-tenant workflow and management platform — **modular monolith** on Python 3.13, FastAPI, PostgreSQL, Redis, and Celery.

## Documents in this repository

| Topic | Location |
| --- | --- |
| Requirements | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Architecture overview (diagrams) | [docs/architecture/overview.md](docs/architecture/overview.md) |
| Module boundaries | [docs/architecture/module-boundaries.md](docs/architecture/module-boundaries.md) |
| Authentication & sessions | [docs/architecture/authentication-sessions.md](docs/architecture/authentication-sessions.md) |
| Database engine, pool, session | [docs/architecture/database-lifecycle.md](docs/architecture/database-lifecycle.md) |
| ER design & tables | [DATABASE_DESIGN.md](DATABASE_DESIGN.md) |
| API contract | [API_DOCUMENTATION.md](API_DOCUMENTATION.md) |
| Security & threat model | [SECURITY.md](SECURITY.md) |
| Testing | [TESTING.md](TESTING.md) |
| Deployment | [DEPLOYMENT.md](DEPLOYMENT.md) |
| Roadmap | [docs/ROADMAP.md](docs/ROADMAP.md) |
| ADRs | [docs/adr/](docs/adr/) |

## Architectural goals

1. **Correctness and security** for multi-tenant SaaS (isolation, RBAC, audit).
2. **Maintainability** via clear module and layer boundaries.
3. **Operability** via structured logs, metrics, traces, and health checks.
4. **Evolvability** without premature microservices ([ADR 0001](docs/adr/0001-modular-monolith.md)).

## High-level system context

```mermaid
flowchart LR
  subgraph clients [Clients]
    SPA[Web_SPA]
    Mobile[Mobile_apps]
  end
  subgraph nexora [Nexora_Backend]
    API[FastAPI_API]
    W[Celery_workers]
  end
  subgraph data [Data_and_services]
    PG[(PostgreSQL)]
    R[(Redis)]
    S3[(S3)]
    Stripe[Stripe]
    IdP[OAuth_IdPs]
    SES[Email_SES]
  end
  SPA --> API
  Mobile --> API
  API --> PG
  API --> R
  API --> S3
  API --> Stripe
  API --> IdP
  W --> PG
  W --> R
  W --> SES
  Stripe -->|webhooks| API
```

## Modular monolith structure

Planned repository layout (implementation begins Phase 2):

```
app/
  api/v1/              # HTTP routers (thin)
  core/                # Config, logging, security, lifespan
  domain/              # Shared value objects
  application/         # Cross-cutting app services if needed
  infrastructure/      # DB, Redis, Celery, email, storage
  modules/             # Business modules (auth, orgs, tasks, …)
  middleware/
  dependencies/
  main.py
```

Each business module follows **Clean Architecture** internally. See [module boundaries](docs/architecture/module-boundaries.md).

## Layer responsibilities

| Layer | Contains | Must not contain |
| --- | --- | --- |
| Presentation (`api`) | Routing, request/response schemas, status codes | SQL, business rules |
| Application | Use cases, orchestration, transactions, authorization calls | FastAPI request objects in domain |
| Domain | Entities, invariants, domain services | Infrastructure imports |
| Infrastructure | ORM models, repositories, adapters | HTTP concerns |

## Request lifecycle

Sequence diagram source: [docs/diagrams/request-lifecycle.mmd](docs/diagrams/request-lifecycle.mmd).

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Auth
    participant Tenant
    participant UC as UseCase
    participant DB as PostgreSQL
    Client->>API: Request + Bearer + X-Organization-Id
    API->>Auth: Validate JWT and session
    API->>Tenant: Verify membership
    API->>UC: Execute with TenantContext
    UC->>DB: Transaction + tenant-scoped SQL
    UC-->>Client: JSON response
```

## Multi-tenancy

- **Tenant key:** `organization_id` (UUID).
- **Client signal:** `X-Organization-Id` header on tenant-scoped routes ([ADR 0002](docs/adr/0002-tenant-context-header.md)).
- **Enforcement:** Middleware + repository query filters + authorization; never trust header alone.
- **Caching:** Keys prefixed `nexora:org:{organization_id}:...`.
- **Jobs:** Payload includes `organization_id`; handlers re-verify actor permissions if applicable.

Optional PostgreSQL RLS: [ADR 0007](docs/adr/0007-optional-postgres-rls.md).

## Authentication and sessions

- Short-lived **JWT access tokens** (claims: `sub`, `sid`, `type`).
- Opaque **refresh tokens**, stored hashed, rotation + reuse detection.
- **Server-side sessions** in PostgreSQL (`user_sessions`).

Full flows: [authentication-sessions.md](docs/architecture/authentication-sessions.md).

## Authorization (RBAC)

Permission-based checks ([ADR 0003](docs/adr/0003-rbac-permissions-not-roles.md)):

- Roles bundle permissions; endpoints declare required permission(s).
- `AuthorizationService` resolves effective permissions for `(user, organization, resource?)`.
- Super Admin role is system-scoped and excluded from normal tenant APIs except `/admin/*`.

## Data and transactions

- **Unit of Work** wraps use cases: single transaction, commit on success, rollback on error.
- **Transactional outbox** for email, notifications, Stripe reconciliation ([ADR 0005](docs/adr/0005-transactional-outbox.md)).
- **Why outbox:** DB commit and Redis/Celery publish are two systems — no atomic distributed transaction without a pattern; outbox guarantees at-least-once delivery after commit.

## Background processing

Celery + Redis ([ADR 0008](docs/adr/0008-celery-redis-workers.md)). Diagram: [background-jobs.mmd](docs/diagrams/background-jobs.mmd).

Workers create their own `AsyncSession` per task; request sessions are never passed to Celery.

## Caching strategy (summary)

| Resource | Strategy | TTL | Invalidation |
| --- | --- | --- | --- |
| Organization settings | Cache-aside | 5–15 min | On PATCH org |
| Effective permissions | Cache-aside | 1–5 min | On role/membership change |
| User profile (public fields) | Cache-aside | 5 min | On profile update |
| Rate limits | Redis counters | Window-based | N/A |
| Verification tokens | Redis or DB | Minutes | Single use |

Redis failure: prefer failing open for cache reads (load from DB) but fail closed for rate limits if configured strictly in production.

## Observability

- **Logging:** JSON, `request_id`, `correlation_id`, `organization_id` (UUID only), no secrets.
- **Tracing:** OpenTelemetry (HTTP, SQLAlchemy, Redis, Celery).
- **Metrics:** Prometheus — request duration, 4xx/5xx, pool checkout, Celery queue length.
- **Errors:** Sentry with scrubbing.

## SOLID principles (application)

| Principle | How Nexora applies it |
| --- | --- |
| **S**ingle responsibility | One use case class per application action; small domain services |
| **O**pen/closed | Extend via new strategies/adapters (OAuth provider, payment port) without changing use cases |
| **L**iskov substitution | Repository and port fakes in tests swap without behavior surprises |
| **I**nterface segregation | Narrow ports (`EmailSender`, `ObjectStorage`, `PaymentGateway`) |
| **D**ependency inversion | Use cases depend on abstractions; FastAPI `Depends` composes concrete implementations |

## Design patterns (where and why)

| Pattern | Problem solved | Location (planned) | Avoid overuse |
| --- | --- | --- | --- |
| **Repository** | Hide SQL/persistence from use cases | `modules/*/infrastructure/repositories` | One per aggregate root, not per table |
| **Unit of Work** | Transaction boundary + outbox atomicity | `infrastructure/database/uow.py` | Not every read needs a UoW |
| **Strategy** | Pluggable OAuth/password policy | `infrastructure/auth/providers` | Don't strategy-ify one-liners |
| **Adapter** | Stripe, S3, SES | `infrastructure/billing`, `storage`, `email` | Keep adapters thin |
| **Factory** | Test data (Factory Boy), complex aggregates | `tests/factories` | |
| **Observer / events** | Decouple modules post-commit | Domain events + outbox handlers | No huge event buses in v1 |
| **Decorator** | Retries on adapters, caching wrappers | Infrastructure only | Never decorate domain |
| **Builder** | Complex webhook payloads, audit entries | Audit/billing modules | |
| **Dependency injection** | Wire implementations | `app/dependencies`, constructor injection | |
| **Singleton (process-scoped)** | One engine per worker | `lifespan` + module-level factory | **Not** for sessions |

## Database connection model (summary)

Each Uvicorn worker process:

1. Creates one async **Engine** at startup.
2. Pool manages **Connections** checked out per transaction.
3. Each HTTP request gets one **AsyncSession** via DI, closed after response.

Full lifecycle: [database-lifecycle.md](docs/architecture/database-lifecycle.md).

**Sizing:** `workers × (pool_size + max_overflow) ≤ PostgreSQL max_connections − headroom`.

## API design conventions

- Base path `/api/v1`.
- Errors: RFC 7807-style `application/problem+json`.
- Pagination, filtering, idempotency: [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

## Security architecture (summary)

Threat model: [SECURITY.md](SECURITY.md). Key points: Argon2id passwords, hashed refresh tokens, IDOR prevention via tenant + resource checks, Stripe webhook signatures, upload constraints.

## Implementation phases

| Phase | Focus |
| --- | --- |
| **1 (current)** | Architecture and documentation only |
| **2** | Foundation: config, DB, Redis, Docker, health |
| **3** | Business modules incrementally |
| **4** | Outbox, observability, CI/CD, hardening |
| **5** | Reviews and remediation |

Details: [docs/ROADMAP.md](docs/ROADMAP.md).

## Phase 1 limitations

No application code, migrations, or runnable services exist yet. Documentation is the source of truth until Phase 2 implements the foundation.