# Performance

Service level objectives, capacity planning, and optimization guidelines for Nexora.

## SLOs (initial targets)

| Metric | Target | Scope |
| --- | --- | --- |
| Availability | 99.9% monthly | API excluding maintenance |
| Read latency p95 | &lt; 300 ms | Excluding file upload/download |
| Write latency p95 | &lt; 800 ms | Excluding file upload |
| Error rate | &lt; 0.1% 5xx | Rolling 24h |

Measure at ALB and via application metrics (exclude client network).

## Hot paths

1. `GET /tasks` with filters (cursor pagination)
2. `GET /projects`
3. Permission check on every tenant request
4. `POST /auth/refresh`

## Database performance

### Query guidelines

- Lead indexes with `organization_id` on tenant tables.
- Keyset pagination for high-volume lists (`created_at`, `id`).
- Use `selectinload` for bounded relations (assignee, state); avoid unbounded eager loads.
- `EXPLAIN ANALYZE` for queries &gt; 50ms in staging.

### Connection pool

See [database-lifecycle.md](docs/architecture/database-lifecycle.md).

**Saturation signal:** `db_pool_checked_out / (pool_size + max_overflow) > 0.8` for 5 minutes → scale workers down or pool up / RDS up.

### Read replicas (future)

Analytics and heavy reports route to replica via separate engine (read-only session factory).

## Caching

| Data | TTL | Risk |
| --- | --- | --- |
| Effective permissions | 1–5 min | Stale authz — invalidate on role change |
| Organization settings | 10 min | Low |
| Plan limits | 15 min | Invalidate on webhook |

Prefer cache-aside; never cache user-specific lists cross-request without tenant key.

## Redis

- Use connection pool (`max_connections` per worker).
- Pipeline rate limit increments where possible.
- Monitor memory and evictions.

## API layer

- Pagination caps: `limit` max 100.
- Compression at ALB (gzip).
- Avoid N+1 in serializers — assemble DTOs in use cases with preloaded data.

## Background jobs

- Outbox poller batch size configurable (default 100).
- Task time limits: soft 300s, hard 360s for reports.
- Dedicated queue for email vs heavy reports.

## Load testing

Tools: **Locust** or **k6** in `tests/performance/`.

Scenarios:

1. **Auth burst** — login + refresh
2. **Task board** — list + filter 50 concurrent users per org
3. **Mixed write** — create task + comment

Record:

- RPS at SLO boundary
- Pool checkout p95
- Postgres active connections
- Celery queue length

Re-run after major schema or permission changes.

## Grafana dashboard concepts

Dashboards (JSON in `infrastructure/monitoring/` Phase 4):

1. **API golden signals** — RPS, latency histogram, 4xx/5xx
2. **Database** — pool usage, query duration, RDS CPU
3. **Redis** — commands/sec, latency, memory
4. **Celery** — queue depth, task failures, runtime
5. **Tenant-agnostic aggregates** — never per-tenant PII in shared dashboards

## Scaling levers

| Bottleneck | Action |
| --- | --- |
| CPU on API | More ECS tasks |
| DB connections | Reduce pool per worker or add RDS capacity |
| Slow queries | Indexes, query rewrite, read replica |
| Redis memory | TTL review, separate cluster for cache vs broker |
| Celery backlog | More workers, prioritize queues |

## Anti-patterns

- Unbounded `offset` pagination on large tables
- Caching full task lists per org
- Synchronous email in HTTP handlers
- Creating new DB engine per request