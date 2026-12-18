# Nexora — Functional and Non-Functional Requirements

Phase 1 requirements baseline. Implementation traces to modules listed in [ARCHITECTURE.md](../ARCHITECTURE.md) and APIs in [API_DOCUMENTATION.md](../API_DOCUMENTATION.md).

## 1. Product scope

Nexora is a multi-tenant enterprise SaaS platform for organizations to manage teams, projects, tasks, workflows, collaboration, billing, and compliance-oriented audit trails.

**In scope (backend):** REST API, authentication, RBAC, tenant isolation, background jobs, observability hooks, Stripe billing integration.

**Out of scope (Phase 1–3 unless noted):** Web/mobile frontends, regional data residency, full SOC 2 certification, BPMN designer UI.

## 2. Stakeholders and actors

| Actor | Description |
| --- | --- |
| Platform super admin | Cursor-internal or Nexora operator; cross-tenant admin APIs |
| Organization owner | Full control within one organization |
| Organization admin | User/team/project administration |
| Manager | Team/project leadership within granted permissions |
| Member | Day-to-day work on assigned resources |
| Viewer | Read-only within organization |
| System workers | Celery processes, webhooks (Stripe), scheduled jobs |

## 3. Functional requirements

### 3.1 Authentication and session management (AUTH)

| ID | Requirement | Priority |
| --- | --- | --- |
| AUTH-01 | Users can register with email and password | Must |
| AUTH-02 | Email verification before full access (configurable grace period) | Must |
| AUTH-03 | Login returns short-lived JWT access token and rotatable refresh token | Must |
| AUTH-04 | Refresh token rotation with reuse detection revokes token family | Must |
| AUTH-05 | Server-side session records per device (metadata, revocation) | Must |
| AUTH-06 | Logout current session and logout all sessions | Must |
| AUTH-07 | Password reset via time-limited single-use token | Must |
| AUTH-08 | Change password requires current password or fresh session | Must |
| AUTH-09 | OAuth2 login (Google, Microsoft first); link/unlink accounts | Should |
| AUTH-10 | Optional TOTP MFA enrollment and step-up | Should |
| AUTH-11 | Account lockout and login rate limiting after failed attempts | Must |
| AUTH-12 | Never log passwords or raw refresh tokens | Must |

### 3.2 User management (USER)

| ID | Requirement | Priority |
| --- | --- | --- |
| USER-01 | View and update own profile (display name, avatar URL, preferences) | Must |
| USER-02 | List active sessions and revoke individual sessions | Must |
| USER-03 | Deactivate account (soft) with org membership implications documented | Should |
| USER-04 | User may belong to multiple organizations | Must |

### 3.3 Organization management (ORG)

| ID | Requirement | Priority |
| --- | --- | --- |
| ORG-01 | Authenticated user can create an organization | Must |
| ORG-02 | Unique organization slug for display and optional header alias | Must |
| ORG-03 | Invite users by email with role assignment | Must |
| ORG-04 | Accept/decline invitation via secure token | Must |
| ORG-05 | List/search members; remove member; transfer ownership | Must |
| ORG-06 | Organization settings stored as validated JSON document | Should |

### 3.4 Multi-tenancy (TENANT)

| ID | Requirement | Priority |
| --- | --- | --- |
| TENANT-01 | Tenant-scoped APIs require `X-Organization-Id` (UUID) | Must |
| TENANT-02 | Optional `X-Organization-Slug` resolves to same org after membership check | Should |
| TENANT-03 | All tenant data queries filter by verified organization | Must |
| TENANT-04 | Cache keys include organization namespace | Must |
| TENANT-05 | Background jobs carry tenant id; workers enforce scope | Must |
| TENANT-06 | Audit entries include organization context when applicable | Must |

### 3.5 RBAC (AUTHZ)

| ID | Requirement | Priority |
| --- | --- | --- |
| AUTHZ-01 | Permission strings are stable API for authorization checks | Must |
| AUTHZ-02 | Seed roles: Super Admin, Org Owner, Org Admin, Manager, Member, Viewer | Must |
| AUTHZ-03 | Endpoints enforce permissions server-side | Must |
| AUTHZ-04 | Resource-level grants for projects/teams where needed | Should |
| AUTHZ-05 | Custom roles per organization (future-friendly schema) | Could |

Initial permission catalog (excerpt):

- `organization:read`, `organization:update`, `organization:manage_members`
- `team:*`, `project:*`, `task:*`, `workflow:*`, `billing:manage`, `audit:read`, `admin:*` (system)

### 3.6 Teams (TEAM)

| ID | Requirement | Priority |
| --- | --- | --- |
| TEAM-01 | CRUD teams within organization | Must |
| TEAM-02 | Add/remove team members | Must |
| TEAM-03 | Teams link to projects | Must |

### 3.7 Projects (PROJECT)

| ID | Requirement | Priority |
| --- | --- | --- |
| PROJ-01 | CRUD projects with visibility (private, team, organization) | Must |
| PROJ-02 | Archive project without hard delete by default | Must |
| PROJ-03 | Assign default workflow | Must |

### 3.8 Tasks (TASK)

| ID | Requirement | Priority |
| --- | --- | --- |
| TASK-01 | CRUD tasks within project | Must |
| TASK-02 | Assignee, priority, due date, labels | Must |
| TASK-03 | Task status driven by workflow transitions | Must |
| TASK-04 | Activity/history record on material changes | Should |

### 3.9 Workflows (WF)

| ID | Requirement | Priority |
| --- | --- | --- |
| WF-01 | Define states and allowed transitions per workflow | Must |
| WF-02 | Guard transition by permission and business rules | Must |
| WF-03 | Organization-level workflow templates | Should |

### 3.10 Comments and attachments (COLLAB)

| ID | Requirement | Priority |
| --- | --- | --- |
| COLLAB-01 | Threaded comments on tasks (and projects) | Must |
| COLLAB-02 | Upload attachments via presigned URL to object storage | Must |
| COLLAB-03 | Enforce size/type limits; async malware scan hook | Should |

### 3.11 Notifications (NOTIF)

| ID | Requirement | Priority |
| --- | --- | --- |
| NOTIF-01 | In-app notifications with read state | Must |
| NOTIF-02 | Email notifications for configurable events | Must |
| NOTIF-03 | User notification preferences per channel | Should |

### 3.12 Subscription and billing (BILL)

| ID | Requirement | Priority |
| --- | --- | --- |
| BILL-01 | Subscription plans with feature limits (JSON) | Must |
| BILL-02 | Stripe Checkout for subscribe/upgrade | Must |
| BILL-03 | Stripe Customer Portal for self-service | Must |
| BILL-04 | Webhook handler with signature verification and idempotency | Must |
| BILL-05 | Enforce plan limits in application services | Must |

### 3.13 Audit logs (AUDIT)

| ID | Requirement | Priority |
| --- | --- | --- |
| AUDIT-01 | Append-only audit log for security and business events | Must |
| AUDIT-02 | Capture actor, action, resource, organization, metadata | Must |
| AUDIT-03 | No update/delete from normal application code paths | Must |

### 3.14 Analytics and reporting (ANALYTICS)

| ID | Requirement | Priority |
| --- | --- | --- |
| ANALYTICS-01 | Organization dashboard metrics (open tasks, throughput) | Should |
| ANALYTICS-02 | Aggregates computed async (rollups/materialized views) | Should |

### 3.15 Background processing (JOB)

| ID | Requirement | Priority |
| --- | --- | --- |
| JOB-01 | Celery workers for email, notifications, outbox relay | Must |
| JOB-02 | Retries with backoff; dead-letter or manual replay path | Must |
| JOB-03 | Transactional outbox for critical events | Must |
| JOB-04 | Scheduled cleanup (sessions, tokens, idempotency keys) | Must |

### 3.16 Administrative management (ADMIN)

| ID | Requirement | Priority |
| --- | --- | --- |
| ADMIN-01 | Super-admin APIs for org/user inspection (read-heavy) | Should |
| ADMIN-02 | All admin actions audited | Must |

## 4. Non-functional requirements

### 4.1 Performance and scalability (PERF)

| ID | Requirement | Target |
| --- | --- | --- |
| PERF-01 | API read latency p95 | &lt; 300 ms excluding uploads |
| PERF-02 | API write latency p95 | &lt; 800 ms excluding uploads |
| PERF-03 | Horizontal scaling of stateless API and workers | Required |
| PERF-04 | DB connection pooling per worker; no per-request engines | Required |
| PERF-05 | Avoid N+1 queries on list endpoints | Required |

Details: [PERFORMANCE.md](../PERFORMANCE.md).

### 4.2 Availability and reliability (REL)

| ID | Requirement | Target |
| --- | --- | --- |
| REL-01 | API monthly availability | 99.9% (excluding planned maintenance) |
| REL-02 | Graceful degradation when Redis unavailable (cache/rate limit) | Documented behavior |
| REL-03 | Idempotent writes where clients retry | Required for invites, checkout, task create |

### 4.3 Security (SEC)

| ID | Requirement |
| --- | --- |
| SEC-01 | OWASP API Security Top 10 mitigations |
| SEC-02 | Tenant isolation tests in CI |
| SEC-03 | Argon2id password hashing |
| SEC-04 | JWT access tokens; hashed refresh tokens |
| SEC-05 | Rate limiting on auth and sensitive endpoints |
| SEC-06 | Secrets never in repository; use Secrets Manager in prod |

Details: [SECURITY.md](../SECURITY.md).

### 4.4 Observability (OBS)

| ID | Requirement |
| --- | --- |
| OBS-01 | Structured JSON logging with request/correlation IDs |
| OBS-02 | OpenTelemetry traces for HTTP, DB, Redis, Celery |
| OBS-03 | Prometheus metrics (latency, errors, pool, queues) |
| OBS-04 | Sentry for unhandled exceptions (no PII in breadcrumbs) |

### 4.5 Maintainability (MAINT)

| ID | Requirement |
| --- | --- |
| MAINT-01 | Modular monolith with clean architecture layers |
| MAINT-02 | Type hints, Ruff, Mypy, pre-commit |
| MAINT-03 | Alembic migrations for all schema changes |
| MAINT-04 | ≥ 80% coverage on domain + application layers |

### 4.6 Compliance readiness (COMP)

| ID | Requirement |
| --- | --- |
| COMP-01 | Audit trail for sensitive actions |
| COMP-02 | Data export/deletion hooks documented for future GDPR workflows |
| COMP-03 | Retention policies for logs and audit (configurable) |

## 5. Constraints

- Python 3.13+, FastAPI, SQLAlchemy 2 async, PostgreSQL, Redis, Celery.
- AWS reference architecture (ECS, RDS, ElastiCache, S3) without mandating a specific IaC tool in Phase 1.
- Tenant context via HTTP header ([ADR 0002](adr/0002-tenant-context-header.md)).
- Stripe as first payment adapter ([ADR 0006](adr/0006-stripe-billing-adapter.md)).

## 6. Assumptions

- Clients are SPA/mobile consuming JSON API; CORS configured per environment.
- Email delivery via SMTP (dev: Mailpit) or SES (production).
- Clock skew handled with reasonable JWT leeway (≤ 30s).
- Organization is the tenant boundary; no sub-tenant hierarchy in v1.

## 7. Requirements traceability

Each Phase 3 module PR should reference requirement IDs in tests (e.g. `AUTH-04` in refresh rotation security tests). The [ROADMAP](ROADMAP.md) maps phases to requirement groups.