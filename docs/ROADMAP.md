# Implementation roadmap

Phased delivery for Nexora backend. **Phase 1 (complete):** architecture and documentation.  
**Phase 2 (complete):** foundation code — see checklist below.  
**Phase 3+ (in progress):** full enterprise modules per [IMPLEMENTATION_AUDIT.md](IMPLEMENTATION_AUDIT.md).

## Enterprise modules (1–19)

| Module | Focus | Status |
| --- | --- | --- |
| 1 | Core infra (cache, rate limit, DI) | In progress |
| 2 | Authentication & sessions | Planned |
| 3 | User management | Planned |
| 4 | Organizations & tenant isolation | Planned |
| 5 | RBAC | Planned |
| 6–9 | Teams, projects, workflows, tasks | Planned |
| 10–13 | Attachments, notifications+SSE, billing, audit | Planned |
| 14–19 | Celery, caching, security, observability, deploy | Planned |

Implement strictly in order; each module requires passing tests before the next.

## Phase 2 — Foundation

**Goal:** Runnable API shell with database, Redis, Docker, health checks, and test harness.

**Status:** Implemented (`app/`, Alembic, Docker, CI, tests). Run `make install-dev`, `docker compose up -d postgres redis`, `alembic upgrade head`, `make run`.

| Deliverable | Exit criteria |
| --- | --- |
| `pyproject.toml` with pinned dependencies | `uv sync` succeeds |
| `app/main.py`, lifespan, settings | App starts with Uvicorn |
| Logging + exception handlers | JSON logs; problem+json errors |
| SQLAlchemy engine + session + UoW | Integration test: session lifecycle |
| Alembic bootstrap | `alembic upgrade head` on empty DB |
| Redis client | Health ready checks Redis |
| Docker Compose | api, postgres, redis, mailpit |
| CI skeleton | Lint + unit tests on PR |

**Requirement mapping:** MAINT-*, REL-03 (infra), OBS-01 (logging scaffold).

## Phase 3 — Core business modules

Implement in order; each slice includes migration, use cases, API, tests, doc update.

1. **Auth + users + sessions** — AUTH-*, USER-*
2. **Organizations + invitations + tenant middleware** — ORG-*, TENANT-*
3. **RBAC seed + AuthorizationService** — AUTHZ-*
4. **Teams**
5. **Workflows**
6. **Projects**
7. **Tasks**
8. **Comments + attachments** (MinIO in compose)
9. **Notifications + email outbox**
10. **Audit logging**
11. **Billing (Stripe)** — BILL-*
12. **Analytics read APIs**
13. **Admin APIs**

**Exit criteria per module:** API tests green; security tests extended; OpenAPI updated.

## Phase 4 — Production engineering

| Area | Work |
| --- | --- |
| Outbox relay | Celery beat poller + handlers |
| Caching | Permission/org cache with invalidation |
| Rate limiting | Redis middleware |
| Observability | OTEL, Prometheus metrics, Sentry |
| Security hardening | Headers, optional RLS, strict session mode |
| CI/CD full | Integration tests, security scan, Docker build |
| Grafana dashboards | Pool, latency, queues |

**Exit criteria:** Load test baseline recorded; CI required checks pass on main.

## Phase 5 — Final review

Checklist (from product requirements §19):

- [ ] Architecture review vs [ARCHITECTURE.md](../ARCHITECTURE.md)
- [ ] SOLID / pattern review
- [ ] Security review vs [SECURITY.md](../SECURITY.md)
- [ ] Database review vs [DATABASE_DESIGN.md](../DATABASE_DESIGN.md)
- [ ] Performance vs [PERFORMANCE.md](../PERFORMANCE.md) SLOs
- [ ] Test coverage vs [TESTING.md](../TESTING.md) targets
- [ ] Documentation completeness

Remediation issues filed and fixed before portfolio sign-off.

## Risk register

| Risk | Mitigation |
| --- | --- |
| Scope creep in Phase 3 | Strict module order; defer custom roles |
| Celery async complexity | Document async runner; keep tasks idempotent |
| Stripe webhook drift | Versioned handler; fixture tests |
| Pool exhaustion under load | PERFORMANCE.md sizing; metrics alerts |

## After Phase 5

Potential future work: org SSO SAML, data residency, workflow UI, mobile push, additional payment adapters.