# System architecture overview

Nexora is deployed as a **modular monolith**: one codebase, one primary API process model, clearly separated business modules and architectural layers. This document summarizes runtime behavior; the canonical architecture reference is [ARCHITECTURE.md](../../ARCHITECTURE.md).

## Logical architecture

```mermaid
flowchart TB
  subgraph presentation [Presentation]
    API[FastAPI_v1_routers]
    MW[Middleware_rate_limit_cors_request_id]
  end
  subgraph application [Application]
    UC[Use_cases]
    SVC[Application_services]
    AUTHZ[AuthorizationService]
  end
  subgraph domain [Domain]
    ENT[Entities_value_objects]
    PORTS[Repository_event_ports]
  end
  subgraph infrastructure [Infrastructure]
    DB[(PostgreSQL_asyncpg)]
    REDIS[(Redis)]
    CELERY[Celery_workers]
    S3[S3_storage_adapter]
    STRIPE[Stripe_adapter]
    OTEL[OTEL_Prometheus_Sentry]
  end
  Client --> MW --> API --> UC
  UC --> SVC --> PORTS
  PORTS --> DB
  PORTS --> REDIS
  UC --> AUTHZ
  CELERY --> DB
  CELERY --> REDIS
```

## Runtime processes

| Process | Responsibility | Shared state |
| --- | --- | --- |
| API (Uvicorn workers) | HTTP, auth, tenant, use cases | Per-worker engine pool, Redis pool |
| Celery worker | Outbox relay, email, notifications, billing side effects | Own DB sessions per task |
| Celery beat | Schedules: outbox poll, session purge, rollups | Redis broker only |
| OTEL collector | Receives traces/metrics | Stateless |

## Request path

See [request-lifecycle.mmd](../diagrams/request-lifecycle.mmd).

1. Middleware assigns `X-Request-ID` (and accepts `X-Correlation-ID`).
2. JWT validated; session may be checked against PostgreSQL (optional Redis cache).
3. For tenant routes, `X-Organization-Id` is validated via `organization_memberships`.
4. `AuthorizationService` checks permissions (cached with short TTL, invalidated on role change).
5. Use case runs inside `UnitOfWork` transaction; outbox rows inserted in same transaction.
6. Response serialized from Pydantic schemas (never ORM models).

## Data ownership

PostgreSQL is the system of record. Redis holds ephemeral data: rate limits, optional permission cache, verification token lookups. S3 holds attachment bytes. Stripe holds payment instruments; Nexora stores Stripe IDs and subscription state mirrored from webhooks.

## Multi-tenancy

Tenant isolation is enforced in application and repository layers. See [tenant-isolation.mmd](../diagrams/tenant-isolation.mmd) and [ADR 0002](../adr/0002-tenant-context-header.md). Optional PostgreSQL RLS is planned as defense-in-depth ([ADR 0007](../adr/0007-optional-postgres-rls.md)).

## Async and events

Critical side effects use the **transactional outbox** ([ADR 0005](../adr/0005-transactional-outbox.md)). In-process domain events may trigger handlers within the same request after commit (careful with scope); durable work always goes through outbox → Celery.

## Related documents

- [Module boundaries](module-boundaries.md)
- [Authentication and sessions](authentication-sessions.md)
- [Database lifecycle](database-lifecycle.md)
- [DATABASE_DESIGN.md](../../DATABASE_DESIGN.md)
- [DEPLOYMENT.md](../../DEPLOYMENT.md)